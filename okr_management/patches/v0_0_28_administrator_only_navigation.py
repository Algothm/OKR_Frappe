from __future__ import annotations

import frappe


def execute() -> None:
    frappe.reload_doc("okr_management", "workspace", "admin_workspace")

    if frappe.db.exists("Workspace", "Admin Workspace"):
        frappe.db.set_value(
            "Workspace", "Admin Workspace",
            {"label": "OKR Admin Workspace", "title": "OKR Admin Workspace"},
            update_modified=False,
        )

    if frappe.db.exists("Workspace", "OKR Plan Planning"):
        frappe.db.set_value(
            "Workspace", "OKR Plan Planning",
            {"label": "Plan", "title": "Plan", "parent_page": "Admin Workspace"},
            update_modified=False,
        )

