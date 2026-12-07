from __future__ import annotations

import frappe
from frappe.desk.desktop import Workspace

from okr_management.patches.v0_0_51_restrict_okr_home_workspaces import _sync_roles


EXECUTION_ROLES = ("OKR User", "System Manager")
WORKSPACE_ROLES = {
	"Action Item": EXECUTION_ROLES,
	"Check-In": (*EXECUTION_ROLES, "OKR Admin"),
	"OKR Action Item Execution": EXECUTION_ROLES,
	"OKR Key Result Execution": EXECUTION_ROLES,
	"OKR Objective Execution": (*EXECUTION_ROLES, "OKR Admin"),
}


def execute() -> None:
	workspaces = {
		row.name: row
		for row in frappe.get_all(
			"Workspace",
			filters={"module": "OKR Management"},
			fields=["name", "title", "public", "for_user"],
		)
	}
	for name, roles in WORKSPACE_ROLES.items():
		if name not in workspaces:
			continue
		current_roles = frappe.get_all(
			"Has Role",
			filters={"parent": name, "parenttype": "Workspace", "parentfield": "roles"},
			order_by="idx asc",
			pluck="role",
		)
		if tuple(current_roles) != roles:
			_sync_roles("Workspace", name, roles)
		frappe.clear_document_cache("Workspace", name)

	if workspaces:
		clear_inaccessible_defaults(workspaces)

	frappe.cache.delete_key("bootinfo")


def clear_inaccessible_defaults(workspaces: dict) -> None:
	users = frappe.get_all(
		"User",
		filters={"default_workspace": ["in", list(workspaces)]},
		fields=["name", "default_workspace"],
	)
	current_user = frappe.session.user
	for user in users:
		workspace = workspaces[user.default_workspace]
		try:
			frappe.set_user(user.name)
			allowed = (workspace.public or workspace.for_user == user.name) and (
				Workspace(workspace, minimal=True).is_permitted()
				or "Workspace Manager" in frappe.get_roles()
			)
		except frappe.PermissionError:
			allowed = False
		finally:
			frappe.set_user(current_user)

		if not allowed:
			frappe.db.set_value("User", user.name, "default_workspace", None, update_modified=False)
			frappe.clear_document_cache("User", user.name)
