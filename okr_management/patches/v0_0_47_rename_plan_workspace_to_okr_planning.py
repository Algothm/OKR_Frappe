from __future__ import annotations

import frappe


def execute() -> None:
	"""Rename 'OKR Plan Planning' Workspace title and label from 'Plan' to 'OKR Planning'.

	NOTE: Browser workspace state is intentionally not rewritten here. The migration only
	updates database records; the client keeps the one-time workspace cache reset separate
	from native Desk navigation.
	"""
	if frappe.db.exists("Workspace", "OKR Plan Planning"):
		frappe.db.set_value(
			"Workspace",
			"OKR Plan Planning",
			{
				"title": "OKR Planning",
				"label": "OKR Planning",
			},
			update_modified=False,
		)
	frappe.clear_cache()
