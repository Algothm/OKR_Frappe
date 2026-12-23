frappe.pages.objective.on_page_show = function () {
	const doctype = "OKR Objective";
	const filter_field = "parent_plan";
	const navigate = () => {
		const list_view = frappe.views?.list_view?.[`List/${doctype}/List`];
		if (list_view?.filter_area?.filter_list) {
			list_view.filter_area.remove(filter_field);
		}
		frappe.route_flags.replace_route = true;
		frappe.set_route("List", doctype, "List");
	};

	const saved = frappe.get_user_settings(doctype);
	const existing_filters = saved?.List?.filters;
	if (Array.isArray(existing_filters)) {
		const cleaned = existing_filters.filter((f) => f[1] !== filter_field);
		if (cleaned.length !== existing_filters.length) {
			frappe.model.user_settings
				.save(doctype, "List", { filters: cleaned })
				.then(navigate, navigate);
			return;
		}
	}
	navigate();
};
