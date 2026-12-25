frappe.pages.objective.on_page_show = function () {
	const doctype = "OKR Objective";
	if (window.okr_management?.connection_filters?.clear_and_navigate) {
		window.okr_management.connection_filters.clear_and_navigate(doctype, "parent_plan");
		return;
	}
	frappe.route_flags.replace_route = true;
	frappe.set_route("List", doctype, "List");
};
