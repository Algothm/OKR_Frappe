import frappe

OKR_ROUTE_DOCTYPES = {
	"OKR Plan",
	"OKR Objective",
	"OKR Key Result",
	"OKR Action Item",
	"OKR Check In",
}


@frappe.whitelist()
def can_open_okr_route(doctype: str) -> bool:
	if doctype not in OKR_ROUTE_DOCTYPES:
		return False
	return bool(frappe.has_permission(doctype, ptype="read"))
