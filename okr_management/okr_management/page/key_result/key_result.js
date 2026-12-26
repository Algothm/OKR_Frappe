frappe.pages["key-result"].on_page_show = function () {
	const doctype = "OKR Key Result";
	if (window.okr_management?.connection_filters?.clear_and_navigate) {
		window.okr_management.connection_filters.clear_and_navigate(doctype, "objective");
		return;
	}
	frappe.route_flags.replace_route = true;
	frappe.set_route("List", doctype, "List");
};
