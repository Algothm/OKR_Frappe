from __future__ import annotations

import frappe


ALIAS_PAGES = (
	{
		"name": "okr-admin-workspace",
		"page_name": "okr-admin-workspace",
		"title": "OKR Admin Workspace",
		"roles": ("OKR Admin", "System Manager"),
	},
	{
		"name": "objective",
		"page_name": "objective",
		"title": "Objective",
		"roles": ("Desk User",),
	},
	{
		"name": "key-result",
		"page_name": "key-result",
		"title": "Key Result",
		"roles": ("Desk User",),
	},
)


def execute() -> None:
	"""Restore permanent Page aliases without depending on legacy JSON files."""
	for page_data in ALIAS_PAGES:
		page = frappe.get_doc("Page", page_data["name"]) if frappe.db.exists("Page", page_data["name"]) else frappe.new_doc("Page")
		page.update(
			{
				"name": page_data["name"],
				"page_name": page_data["page_name"],
				"title": page_data["title"],
				"module": "OKR Management",
				"standard": "Yes",
				"system_page": 0,
			}
		)
		page.set("roles", [{"role": role} for role in page_data["roles"]])
		if page.is_new():
			page.insert(ignore_permissions=True)
		else:
			page.save(ignore_permissions=True)
	frappe.clear_cache()
