from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import frappe

from okr_management.okr_management.doctype.okr_check_in import okr_check_in
from okr_management.okr_management.page.okr_workspace import okr_workspace
from okr_management.utils import okr_completion


class TestThreeOKRFixes(TestCase):
    def test_current_value_override_copies_frappe_dict(self):
        row = frappe._dict(name="ACTION-1", current_value=10, target_value=20)
        measured = okr_completion.metric_with_current_value(row, 20)
        self.assertEqual(row.current_value, 10)
        self.assertEqual(measured.current_value, 20)

    def test_workspace_uses_copied_visible_rows_and_hides_pending_details(self):
        objective = frappe._dict(
            name="OBJ-VISIBLE", parent_plan="PLAN-1", status="Active", progress=0,
            owner_user="owner@example.com", owner="owner@example.com",
        )
        kr = frappe._dict(
            name="KR-VISIBLE", objective=objective.name, parent_plan="PLAN-1", status="Active",
            target_progress=100, metric_type="Number", metric_direction="Increase",
            baseline_value=0, target_value=100, current_value=100, action_item_count=2,
            lock_measurement_fields_for_action_item_assignees=0,
        )
        visible = frappe._dict(
            name="ACTION-VISIBLE", parent_key_result=kr.name, parent_plan="PLAN-1",
            status="Done", progress=100, metric_type="Number", metric_direction="Increase",
            baseline_value=0, target_value=100, current_value=100, owner_user="owner@example.com",
        )
        hidden = frappe._dict(
            name="ACTION-HIDDEN", parent_key_result=kr.name, parent_plan="PLAN-1",
            status="In Progress", progress=99, metric_type="Number", metric_direction="Increase",
            baseline_value=0, target_value=100, current_value=99, owner_user="hidden@example.com",
        )
        scope = {
            "read_all": False, "visible_objectives": {objective.name}, "visible_key_results": {kr.name},
            "visible_action_items": {visible.name}, "checkin_action_items": {visible.name},
            "full_plan_names": set(), "owned_objectives": set(), "owned_key_results": set(),
            "direct_action_items": set(),
        }
        with (
            patch.object(okr_workspace, "get_workspace_plan_names", return_value=["PLAN-1"]),
            patch.object(okr_workspace, "get_hierarchy_visibility_scope", return_value=scope),
            patch.object(okr_workspace, "get_key_results", return_value=[kr]),
            patch.object(okr_workspace, "get_action_items", side_effect=[[visible, hidden], [visible]]),
            patch.object(okr_workspace, "get_latest_submitted_checkin_values", return_value={}),
            patch.object(okr_workspace, "get_checkin_history", return_value={}),
            patch.object(okr_workspace, "get_active_plan_names", return_value=["PLAN-1"]),
            patch.object(okr_workspace, "add_period_labels"),
            patch.object(frappe, "get_all", side_effect=[[objective], [], ["PLAN-1"]]),
        ):
            response = okr_workspace.get_workspace_data(owner="team")
        returned_actions = response["objectives"][0]["key_results"][0]["action_items"]
        self.assertEqual([row.name for row in returned_actions], [visible.name])
        self.assertNotIn(hidden.name, repr(response))
        self.assertFalse(response["objectives"][0]["key_results"][0]["completion_verified"])
        self.assertEqual(visible.current_value, 100)

    def test_percentage_key_result_without_actions_uses_shared_progress(self):
        for current, expected in ((80, True), (79, False)):
            kr = SimpleNamespace(
                name=f"KR-{current}", status="Active", target_progress=current / 80 * 100,
                action_item_count=0, metric_type="Percentage", metric_direction="Increase",
                baseline_value=0, target_value=80, current_value=current,
            )
            self.assertEqual(okr_completion.is_key_result_complete(kr, []), expected)

    def test_route_guard_preserves_non_okr_and_authorized_navigation(self):
        guard = (Path(__file__).parent / "public" / "js" / "okr_routing.js").read_text()
        script = r'''
const assert = require("assert");
let path = "/app/plan";
let permission = false;
let requestError = false;
let pendingPermission = false;
let resolvePermission = null;
let xcalls = 0;
let assigned = null;
let currentPage = "Plan";
const handlers = {};
const routerHandlers = {};
const localStorage = {
  getItem: (key) => key === "current_page" ? currentPage : null,
  removeItem: (key) => { if (key === "current_page") currentPage = null; },
  setItem: () => {},
};
global.window = { location: { pathname: path, assign: (value) => { assigned = value; } }, localStorage };
global.document = {};
global.$ = () => ({ on: (events, selector, callback) => {
  const handler = typeof callback === "function" ? callback : selector;
  events.split(" ").forEach((event) => { handlers[event] = handler; });
} });
global.frappe = {
  provide: () => {},
  user: { name: "test@example.com" },
  session: { user: "test@example.com" },
  boot: { user: { default_workspace: { name: "Desk" } } },
  workspaces: { desk: { title: "Desk", module: "Core", public: true } },
  get_route: () => ["desk"],
  router: {
    slug: (value) => String(value).toLowerCase().replace(/\s+/g, "-"),
    on: (event, handler) => { routerHandlers[event] = handler; },
  },
  xcall: async () => {
    xcalls += 1;
    if (requestError) throw new Error("request failed");
    if (pendingPermission) return new Promise((resolve) => { resolvePermission = resolve; });
    return permission;
  },
};
''' + guard + r'''
(async () => {
  const navigate = async (nextPath) => {
    path = nextPath;
    window.location.pathname = nextPath;
    routerHandlers.change();
    await new Promise((resolve) => setTimeout(resolve, 5));
  };
  await new Promise((resolve) => setTimeout(resolve, 5));
  assert.strictEqual(xcalls, 1);
  assert.strictEqual(assigned, "/app/desk");
  xcalls = 0;
  assigned = null;
  await navigate("/app/sales-invoice");
  assert.strictEqual(xcalls, 0);
  assert.strictEqual(assigned, null);
  assert.strictEqual(currentPage, null);
  currentPage = "Action Item";
  handlers["page-change"]();
  assert.strictEqual(currentPage, "Action Item");
  currentPage = "Check-In";
  handlers["page-change"]();
  assert.strictEqual(currentPage, "Check-In");
  path = "/app/sales-invoice/SINV-0001";
  await navigate(path);
  assert.strictEqual(xcalls, 0);
  assert.strictEqual(assigned, null);
  path = "/app/plan";
  permission = false;
  xcalls = 0;
  assigned = null;
  await navigate(path);
  assert.strictEqual(xcalls, 1);
  assert.strictEqual(assigned, "/app/desk");
  path = "/app/key-result";
  permission = true;
  xcalls = 0;
  assigned = null;
  await navigate(path);
  assert.strictEqual(xcalls, 1);
  assert.strictEqual(assigned, null);
  permission = false;
  await navigate("/app/action-item");
  assert.strictEqual(assigned, "/app/desk");
  requestError = true;
  assigned = null;
  await navigate("/app/check-in");
  assert.strictEqual(assigned, null);
  requestError = false;
  pendingPermission = true;
  path = "/app/objective";
  window.location.pathname = path;
  assigned = null;
  routerHandlers.change();
  await new Promise((resolve) => setTimeout(resolve, 5));
  assert.ok(resolvePermission);
  path = "/app/sales-invoice";
  window.location.pathname = path;
  routerHandlers.change();
  resolvePermission(false);
  await new Promise((resolve) => setTimeout(resolve, 5));
  assert.strictEqual(assigned, null);
  pendingPermission = false;
  permission = false;
  await navigate("/app/plan");
  assert.strictEqual(assigned, "/app/desk");
  const outside = { button: 0, preventDefault: () => { throw new Error("outside logo was intercepted"); } };
  path = "/app/sales-invoice";
  window.location.pathname = path;
  handlers.click(outside);
  const modified = { button: 0, ctrlKey: true, preventDefault: () => { throw new Error("modified logo was intercepted"); } };
  path = "/app/okr-workspace";
  window.location.pathname = path;
  handlers.click(modified);
  const middle = { button: 1, preventDefault: () => { throw new Error("middle-click logo was intercepted"); } };
  handlers.click(middle);
})().catch((error) => { console.error(error); process.exit(1); });
'''
        result = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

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
            okr_completion.verify_objective_completion([objective], okr_workspace.get_key_results, okr_workspace.get_action_items)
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
            okr_completion.verify_objective_completion([objective], okr_workspace.get_key_results, okr_workspace.get_action_items)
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
        self.assertTrue(okr_completion.is_key_result_complete(kr, actions))
        actions[2].status = "In Progress"
        actions[2].progress = 99
        actions[2].current_value = 99
        self.assertFalse(okr_completion.is_key_result_complete(kr, actions))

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
            self.assertFalse(okr_completion.is_key_result_complete(kr, [action]))
