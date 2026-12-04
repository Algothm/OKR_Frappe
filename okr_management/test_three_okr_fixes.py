from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import frappe

from okr_management.okr_management.doctype.okr_check_in import okr_check_in
from okr_management.okr_management.page.okr_workspace import okr_workspace


class TestThreeOKRFixes(TestCase):
    def test_logo_handler_clears_stale_child_and_routes_safe_home(self):
        source = (Path(__file__).parent / "public" / "js" / "okr_management.js").read_text()
        self.assertIn('".navbar-home"', source)
        self.assertIn("clear_okr_home_selection", source)
        self.assertIn('module !== "OKR Management"', source)
        self.assertIn("can_open_okr_route", source)
        self.assertIn("_page:okr-workspace", source)
        self.assertIn("if (allowed === false)", source)
        self.assertIn("window.location.assign(safe_home())", source)
        self.assertIn("return;", source)
        self.assertIn("return original_route.apply(this, args);", source)
        self.assertNotIn("if (false", source)
        self.assertIn("event.button !== 0", source)
        self.assertIn("event.ctrlKey", source)
        self.assertIn("event.metaKey", source)
        self.assertIn("allowed === false", source)
        self.assertIn("route_permission_cache", source)
        self.assertIn("route_permission_ttl", source)

    def test_route_guard_preserves_non_okr_and_authorized_navigation(self):
        source = (Path(__file__).parent / "public" / "js" / "okr_management.js").read_text()
        guard_start = source.index("(() => {", source.index("// Keep the Desk logo"))
        guard_end = source.index("\nfrappe.listview_settings", guard_start)
        guard = source[guard_start:guard_end]
        script = r'''
const assert = require("assert");
let path = "/app/sales-invoice";
let permission = false;
let originalCalls = 0;
let xcalls = 0;
let assigned = null;
const localStorage = { getItem: () => null, removeItem: () => {}, setItem: () => {} };
global.window = { location: { pathname: path, assign: (value) => { assigned = value; } }, localStorage };
global.document = {};
global.$ = () => ({ on: () => {} });
global.frappe = {
  user: { name: "test@example.com" },
  boot: { user: { default_workspace: { name: "Desk" } } },
  workspaces: { desk: { title: "Desk", module: "Core", public: true } },
  get_route: () => ["okr-workspace"],
  router: {
    slug: (value) => String(value).toLowerCase().replace(/\s+/g, "-"),
    get_sub_path: () => path,
    route: async () => { originalCalls += 1; },
  },
  xcall: async () => { xcalls += 1; return permission; },
};
''' + guard + r'''
(async () => {
  await frappe.router.route();
  assert.strictEqual(xcalls, 0);
  assert.strictEqual(originalCalls, 1);
  path = "/app/sales-invoice/SINV-0001";
  originalCalls = 0;
  await frappe.router.route();
  assert.strictEqual(xcalls, 0);
  assert.strictEqual(originalCalls, 1);
  path = "/app/objective";
  permission = false;
  xcalls = 0;
  originalCalls = 0;
  assigned = null;
  await frappe.router.route();
  assert.strictEqual(xcalls, 1);
  assert.strictEqual(originalCalls, 0);
  assert.strictEqual(assigned, "/app/desk");
  path = "/app/key-result";
  permission = true;
  xcalls = 0;
  originalCalls = 0;
  assigned = null;
  await frappe.router.route();
  assert.strictEqual(xcalls, 1);
  assert.strictEqual(originalCalls, 1);
  assert.strictEqual(assigned, null);
})().catch((error) => { console.error(error); process.exit(1); });
'''
        result = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_needs_attention_distinguishes_verified_completion_from_pending_work(self):
        source = (Path(__file__).parent / "okr_management" / "page" / "okr_workspace" / "okr_workspace.js").read_text()
        server_source = (Path(__file__).parent / "okr_management" / "page" / "okr_workspace" / "okr_workspace.py").read_text()
        self.assertIn('obj.completion_verified === true', source)
        self.assertIn("Suggested next step", source)
        self.assertIn("Nothing needs your attention", source)
        self.assertIn("Objective Complete", source)
        self.assertIn("not exists", server_source)
        self.assertIn("newer.creation > ci.creation", server_source)

    def test_suggestion_uses_compact_key_result_action(self):
        source = (Path(__file__).parent / "okr_management" / "page" / "okr_workspace" / "okr_workspace.js").read_text()
        self.assertIn('class="okr-record-attachment"', source)
        self.assertIn('data-open-kr=', source)
        self.assertIn('title="${__("Open Key Result")}"', source)
        self.assertIn('aria-label="${__("Open Key Result")}"', source)
        self.assertNotIn("okr-suggestion-link", source)
        self.assertIn('data-checkin-kr="${escape(kr.name)}"', source)

    def test_checkin_link_query_uses_creation_scope(self):
        expected = [["ACTION-1", "Action"]]
        with (
            patch.object(okr_check_in, "get_hierarchy_visibility_scope", return_value={
                "read_all": False,
                "checkin_action_items": {"ACTION-1"},
            }),
            patch.object(frappe.db, "sql", return_value=expected) as sql,
        ):
            result = okr_check_in.get_assigned_action_items(
                "OKR Action Item", "Action", "name", 0, 20, {}
            )
        self.assertEqual(result, expected)
        query, params = sql.call_args.args
        self.assertIn("ai.name in %(permitted)s", query)
        self.assertIn("plan.status = 'Active'", query)
        self.assertEqual(params["permitted"], ("ACTION-1",))

    def test_pending_work_suppresses_all_clear_even_at_rounded_100(self):
        objective = frappe._dict(name="OBJ-1", status="Active", progress=100)
        kr = SimpleNamespace(
            name="KR-1", objective="OBJ-1", status="Active", target_progress=100,
            metric_type="Number", metric_direction="Increase", baseline_value=0,
            target_value=100, current_value=100, action_item_count=2,
        )
        actions = [
            SimpleNamespace(
                name="ACTION-VISIBLE", parent_key_result="KR-1", status="Done",
                progress=100, metric_type="Number", metric_direction="Increase", baseline_value=0,
                target_value=100, current_value=100,
            ),
            # This is the pending action outside the rendered/visible slice.
            SimpleNamespace(
                name="ACTION-HIDDEN", parent_key_result="KR-1", status="In Progress",
                progress=99.995, metric_type="Number", metric_direction="Increase", baseline_value=0,
                target_value=100, current_value=99.995,
            ),
        ]
        with (
            patch.object(okr_workspace, "get_key_results", return_value=[kr]),
            patch.object(okr_workspace, "get_action_items", return_value=actions),
            patch.object(frappe, "get_all", return_value=[]),
            patch.object(frappe.db, "sql", return_value=[]),
        ):
            okr_workspace.verify_objective_completion([objective])
        self.assertFalse(getattr(objective, "completion_verified", False))

    def test_full_completion_with_zero_flags_shows_verified_state(self):
        objective = frappe._dict(name="OBJ-2", status="Active", progress=100)
        kr = SimpleNamespace(
            name="KR-2", objective="OBJ-2", status="Active", target_progress=100,
            metric_type="Number", metric_direction="Increase", baseline_value=0,
            target_value=100, current_value=100, action_item_count=1,
        )
        action = SimpleNamespace(
            name="ACTION-DONE", parent_key_result="KR-2", status="Done",
            progress=100, metric_type="Number", metric_direction="Increase", baseline_value=0,
            target_value=100, current_value=100,
        )
        with (
            patch.object(okr_workspace, "get_key_results", return_value=[kr]),
            patch.object(okr_workspace, "get_action_items", return_value=[action]),
            patch.object(frappe, "get_all", return_value=[]),
            patch.object(frappe.db, "sql", return_value=[]),
        ):
            okr_workspace.verify_objective_completion([objective])
        self.assertTrue(objective.completion_verified)

    def test_key_result_completion_uses_hidden_action_items(self):
        kr = SimpleNamespace(
            name="KR-HIDDEN", status="Active", target_progress=100, action_item_count=3,
            metric_type="Number", metric_direction="Increase", baseline_value=0,
            target_value=100, current_value=100,
        )
        actions = [
            SimpleNamespace(name=f"ACTION-{index}", status="Done", progress=100,
                metric_type="Number", metric_direction="Increase", target_value=100,
                baseline_value=0, current_value=100)
            for index in range(3)
        ]
        visible_actions = actions[:1]
        self.assertEqual(len(visible_actions), 1)
        # The completion helper receives the full server-side list, not the
        # viewer-filtered response rows.
        self.assertTrue(okr_workspace.is_key_result_complete(kr, actions))
        actions[2].status = "In Progress"
        actions[2].progress = 99
        self.assertFalse(okr_workspace.is_key_result_complete(kr, actions))

    def test_blocked_and_at_risk_key_results_are_not_verified(self):
        for status in ("Blocked", "At Risk"):
            kr = SimpleNamespace(
                name=f"KR-{status}", status=status, target_progress=100, action_item_count=1,
                metric_type="Number", metric_direction="Increase", baseline_value=0,
                target_value=100, current_value=100,
            )
            action = SimpleNamespace(
                name=f"ACTION-{status}", status="Done", progress=100,
                metric_type="Number", metric_direction="Increase", baseline_value=0,
                target_value=100, current_value=100,
            )
            self.assertFalse(okr_workspace.is_key_result_complete(kr, [action]))
