from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("node"), "node is required to execute JS regression tests")
class TestConnectionNavigation(unittest.TestCase):
	def _run_node(self, script: str) -> dict:
		completed = subprocess.run(
			["node", "-e", script],
			cwd=APP_ROOT,
			capture_output=True,
			text=True,
			check=False,
		)
		if completed.returncode != 0:
			self.fail(
				f"Node script failed (rc={completed.returncode}):\n"
				f"STDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
			)
		return json.loads(completed.stdout)

	def _harness_prefix(self) -> str:
		return r"""
const fs = require("fs");
const vm = require("vm");

function createHarness(initialSettings = {}, initialStorage = {}) {
	const store = new Map(Object.entries(initialStorage));
	const events = [];
	const savedPayloads = [];
	const removedInMemory = [];
	const formHandlers = {};
	const docHandlers = {};
	let currentRoute = [];

	const listViews = {};
	const makeListView = (dt, stdValues = {}, advTuples = {}) => {
		listViews[`List/${dt}/List`] = {
			page: {
				fields_dict: Object.fromEntries(
					Object.entries(stdValues).map(([k, v]) => [k, { get_value: () => v }])
				),
			},
			filter_area: {
				filter_list: {
					get_filter: (f) =>
						advTuples[f] ? { get_value: () => advTuples[f] } : null,
				},
				remove: (f) => removedInMemory.push({ dt, field: f }),
			},
		};
	};

	const serverSettings = JSON.parse(JSON.stringify(initialSettings));
	const frappe = {
		session: { user: "user@example.com" },
		route_flags: {},
		pages: { "key-result": {}, objective: {} },
		listview_settings: {},
		views: { list_view: listViews },
		get_route: () => currentRoute,
		set_route: (...args) => {
			currentRoute = args;
			events.push(`set_route:${args.join("/")}`);
		},
		ui: {
			form: {
				on: (dt, handlers) => {
					formHandlers[dt] = formHandlers[dt] || [];
					formHandlers[dt].push(handlers);
				},
			},
		},
		model: {
			user_settings: {
				get: async (dt) => {
					events.push(`user_settings.get:${dt}`);
					return serverSettings[dt] ? JSON.parse(JSON.stringify(serverSettings[dt])) : {};
				},
				save: async (dt, key, payload) => {
					events.push(`user_settings.save:${dt}`);
					savedPayloads.push({ dt, key, payload });
					frappe.model.user_settings[dt] = { [key]: payload };
					serverSettings[dt] = { [key]: payload };
					return frappe.model.user_settings[dt];
				},
			},
			with_doctype: async (dt) => {
				events.push(`with_doctype:${dt}`);
				if (serverSettings[dt]) {
					frappe.model.user_settings[dt] = JSON.parse(JSON.stringify(serverSettings[dt]));
				}
			},
		},
	};

	const localStorage = {
		getItem: (k) => (store.has(k) ? store.get(k) : null),
		setItem: (k, v) => store.set(k, v),
		removeItem: (k) => store.delete(k),
	};

	const $ = (arg) => ({
		on: (eventName, ...rest) => {
			const fn = rest[rest.length - 1];
			docHandlers[eventName] = docHandlers[eventName] || [];
			docHandlers[eventName].push(fn);
		},
	});

	const ctx = {
		frappe,
		localStorage,
		window: { localStorage },
		document: {},
		$,
		JSON,
		Array,
		Object,
		Promise,
		setTimeout: () => {},
		cint: (v) => parseInt(v, 10) || 0,
	};

	vm.runInNewContext(fs.readFileSync("public/js/okr_management.js", "utf8"), ctx);
	vm.runInNewContext(fs.readFileSync("okr_management/page/key_result/key_result.js", "utf8"), ctx);
	vm.runInNewContext(fs.readFileSync("okr_management/page/objective/objective.js", "utf8"), ctx);

	return {
		ctx,
		frappe,
		store,
		events,
		savedPayloads,
		removedInMemory,
		formHandlers,
		makeListView,
		setRoute: (r) => {
			currentRoute = r;
		},
	};
}
"""

	def test_all_four_connection_pairs_track_filter_and_delegate(self):
		script = self._harness_prefix() + r"""
const pairs = [
	["OKR Plan", "OKR-PLAN-1", "OKR Objective", "parent_plan"],
	["OKR Objective", "OKR-OBJ-1", "OKR Key Result", "objective"],
	["OKR Key Result", "OKR-KR-1", "OKR Action Item", "parent_key_result"],
	["OKR Action Item", "OKR-ACT-1", "OKR Check In", "action_item"],
];
const h = createHarness();
const results = pairs.map(([src, srcName, target, fieldname]) => {
	const delegated = [];
	const frm = {
		doctype: src,
		is_new: () => false,
		doc: { name: srcName },
		dashboard: {
			open_document_list: ($link, showOpen) => {
				delegated.push({ doctype: $link.attr("data-doctype"), showOpen: Boolean(showOpen) });
				return "delegated";
			},
		},
	};
	h.formHandlers[src].forEach((handler) => handler.refresh && handler.refresh(frm));
	const rv = frm.dashboard.open_document_list(
		{ attr: (k) => (k === "data-doctype" ? target : "") },
		false
	);
	return {
		src,
		target,
		rv,
		delegated,
		tracked: JSON.parse(h.store.get(`okr_connection_filter:user@example.com:${target}`) || "null"),
	};
});
console.log(JSON.stringify({ results }));
"""
		data = self._run_node(script)
		for row, expected_field, expected_val in zip(
			data["results"],
			("parent_plan", "objective", "parent_key_result", "action_item"),
			("OKR-PLAN-1", "OKR-OBJ-1", "OKR-KR-1", "OKR-ACT-1"),
		):
			with self.subTest(source=row["src"], target=row["target"]):
				self.assertEqual(row["rv"], "delegated")
				self.assertEqual(row["delegated"], [{"doctype": row["target"], "showOpen": False}])
				self.assertEqual(row["tracked"], {"fieldname": expected_field, "value": expected_val})

	def test_fresh_session_and_cross_page_navigation_clear_only_connection_filter(self):
		script = self._harness_prefix() + r"""
(async () => {
	const h = createHarness(
		{
			"OKR Action Item": {
				List: {
					filters: [
						["OKR Action Item", "parent_key_result", "=", "OKR-KR-9"],
						["OKR Action Item", "status", "=", "Open"],
					],
				},
			},
			"OKR Key Result": {
				List: {
					filters: [
						["OKR Key Result", "objective", "=", "OKR-OBJ-9"],
						["OKR Key Result", "status", "=", "Active"],
					],
				},
			},
		},
		{
			"okr_connection_filter:user@example.com:OKR Action Item": JSON.stringify({
				fieldname: "parent_key_result",
				value: "OKR-KR-9",
			}),
			"okr_connection_filter:user@example.com:OKR Key Result": JSON.stringify({
				fieldname: "objective",
				value: "OKR-OBJ-9",
			}),
		}
	);
	h.makeListView(
		"OKR Action Item",
		{},
		{ parent_key_result: ["OKR Action Item", "parent_key_result", "=", "OKR-KR-9", false] }
	);
	h.makeListView("OKR Key Result", { objective: "OKR-OBJ-9" });

	// Simulate fresh session landing straight on Action Item list.
	h.setRoute(["List", "OKR Action Item", "List"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	await new Promise((r) => setImmediate(r));

	// Simulate clicking Key Result alias in sidebar.
	h.frappe.pages["key-result"].on_page_show();
	await new Promise((r) => setImmediate(r));

	console.log(
		JSON.stringify({
			events: h.events,
			savedPayloads: h.savedPayloads,
			removedInMemory: h.removedInMemory,
			remainingKeys: Array.from(h.store.keys()).filter((k) =>
				k.startsWith("okr_connection_filter:")
			),
			replaceRoute: Boolean(h.frappe.route_flags.replace_route),
		})
	);
})();
"""
		data = self._run_node(script)
		self.assertTrue(data["replaceRoute"])
		self.assertEqual(data["remainingKeys"], [])
		self.assertEqual(
			data["savedPayloads"],
			[
				{
					"dt": "OKR Action Item",
					"key": "List",
					"payload": {"filters": [["OKR Action Item", "status", "=", "Open"]]},
				},
				{
					"dt": "OKR Key Result",
					"key": "List",
					"payload": {"filters": [["OKR Key Result", "status", "=", "Active"]]},
				},
			],
		)
		self.assertEqual(
			data["removedInMemory"],
			[
				{"dt": "OKR Action Item", "field": "parent_key_result"},
				{"dt": "OKR Key Result", "field": "objective"},
			],
		)

	def test_drill_down_and_back_keeps_filter_but_leaving_clears_it(self):
		script = self._harness_prefix() + r"""
(async () => {
	const h = createHarness({
		"OKR Action Item": {
			List: { filters: [["OKR Action Item", "parent_key_result", "=", "OKR-KR-7"]] },
		},
	});
	const frm = {
		doctype: "OKR Key Result",
		is_new: () => false,
		doc: { name: "OKR-KR-7" },
		dashboard: { open_document_list: () => "ok" },
	};
	h.ctx.window.okr_management.connection_filters.attach_connection_tracker(frm);
	frm.dashboard.open_document_list({ attr: () => "OKR Action Item" }, false);

	// 1) Initial redirect from Connections keeps filter.
	h.setRoute(["List", "OKR Action Item", "List"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	await new Promise((r) => setImmediate(r));
	const afterConn = h.savedPayloads.length;

	// 2) Opening a child Form and hitting Back keeps filter.
	h.setRoute(["Form", "OKR Action Item", "OKR-ACT-1"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	h.setRoute(["List", "OKR Action Item", "List"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	await new Promise((r) => setImmediate(r));
	const afterBack = h.savedPayloads.length;

	// 3) Navigating to another page clears tracked connection filter.
	h.setRoute(["List", "OKR Objective", "List"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	await new Promise((r) => setImmediate(r));
	const afterLeave = h.savedPayloads.length;

	console.log(JSON.stringify({ afterConn, afterBack, afterLeave, savedPayloads: h.savedPayloads }));
})();
"""
		data = self._run_node(script)
		self.assertEqual(data["afterConn"], 0)
		self.assertEqual(data["afterBack"], 0)
		self.assertEqual(data["afterLeave"], 1)
		self.assertEqual(
			data["savedPayloads"][0]["payload"],
			{"filters": []},
		)

	def test_manual_filters_are_preserved(self):
		script = self._harness_prefix() + r"""
(async () => {
	const h = createHarness(
		{
			"OKR Action Item": {
				List: { filters: [["OKR Action Item", "parent_key_result", "=", "OKR-KR-MANUAL"]] },
			},
			"OKR Key Result": {
				List: { filters: [["OKR Key Result", "objective", "=", "OKR-OBJ-CHANGED"]] },
			},
		},
		{
			"okr_connection_filter:user@example.com:OKR Key Result": JSON.stringify({
				fieldname: "objective",
				value: "OKR-OBJ-ORIGINAL",
			}),
		}
	);
	h.makeListView("OKR Action Item", { parent_key_result: "OKR-KR-MANUAL" });
	h.makeListView("OKR Key Result", { objective: "OKR-OBJ-CHANGED" });

	h.setRoute(["List", "OKR Action Item", "List"]);
	h.ctx.window.okr_management.connection_filters.handle_route_change();
	h.frappe.pages["key-result"].on_page_show();
	await new Promise((r) => setImmediate(r));

	console.log(
		JSON.stringify({
			savedPayloads: h.savedPayloads,
			removedInMemory: h.removedInMemory,
			remainingKeys: Array.from(h.store.keys()).filter((k) =>
				k.startsWith("okr_connection_filter:")
			),
		})
	);
})();
"""
		data = self._run_node(script)
		self.assertEqual(data["savedPayloads"], [])
		self.assertEqual(data["removedInMemory"], [])
		self.assertEqual(data["remainingKeys"], [])

	def test_no_direct_add_or_remove_menu_item_regressions(self):
		objective_js = (
			APP_ROOT / "okr_management/doctype/okr_objective/okr_objective.js"
		).read_text(encoding="utf-8")
		kr_js = (
			APP_ROOT / "okr_management/doctype/okr_key_result/okr_key_result.js"
		).read_text(encoding="utf-8")
		action_js = (
			APP_ROOT / "okr_management/doctype/okr_action_item/okr_action_item.js"
		).read_text(encoding="utf-8")

		self.assertNotIn("remove_menu_item", objective_js)
		self.assertNotIn("configure_key_result_connection", objective_js)
		self.assertNotIn("setup_action_item_connection_route", kr_js)
		self.assertNotIn("configure_check_in_connection", action_js)
