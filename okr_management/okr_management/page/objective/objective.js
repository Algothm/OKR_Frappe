frappe.pages.objective.on_page_show = function () {
	frappe.route_flags.replace_route = true;
	frappe.set_route("List", "OKR Objective");
};
