frappe.provide("okr_management");

const OKR_WORKSPACE_CACHE_VERSION = "20261204-1";
try {
	if (window.localStorage?.getItem("_okr_workspace_cache_version") !== OKR_WORKSPACE_CACHE_VERSION) {
		window.localStorage?.removeItem("_page:okr-workspace");
		window.localStorage?.setItem("_okr_workspace_cache_version", OKR_WORKSPACE_CACHE_VERSION);
	}
} catch (e) {
	// Ignore unavailable localStorage.
}

// The Plan workspace used to be public, so Desk may retain it as the selected
// workspace even after the server-side role restriction is migrated.
(() => {
	const stale_plan_pages = new Set(["Plan", "OKR Planning", "OKR Plan"]);
	const has_role = (role) =>
		Boolean(frappe.user?.has_role?.(role) || frappe.user_roles?.includes(role));
	const has_admin_role = () =>
		frappe.session.user === "Administrator" ||
		["OKR Admin", "System Manager"].some(has_role);

	function clear_unauthorized_plan_selection() {
		if (has_admin_role()) return;
		try {
			if (window.localStorage && stale_plan_pages.has(localStorage.getItem("current_page"))) {
				localStorage.removeItem("current_page");
				localStorage.removeItem("is_current_page_public");
			}
		} catch (e) {
			// Ignore if localStorage is unavailable.
		}
	}

	function leave_unauthorized_plan_route() {
		if (has_admin_role()) return;
		const route = frappe.get_route?.() || [];
		const path = window.location.pathname.replace(/\/$/, "");
		if (path === "/app/okr-plan" || (route[0] === "List" && route[1] === "OKR Plan")) {
			frappe.set_route("home");
		}
	}

	clear_unauthorized_plan_selection();
	$(document).on("page-change route-change", () => {
		clear_unauthorized_plan_selection();
		leave_unauthorized_plan_route();
	});
	setTimeout(leave_unauthorized_plan_route, 0);
})();

// Keep the Desk logo out of stale OKR child routes while preserving permissions.
(() => {
	const route_doctypes = {
		"okr-plan": "OKR Plan", "okr-objective": "OKR Objective",
		"okr-key-result": "OKR Key Result", "okr-action-item": "OKR Action Item",
		"okr-check-in": "OKR Check In", plan: "OKR Plan", objective: "OKR Objective",
		"key-result": "OKR Key Result", "action-item": "OKR Action Item", "check-in": "OKR Check In",
	};
	const safe_home = () => {
		const workspaces = Object.values(frappe.workspaces || {});
		const default_slug = frappe.router.slug(frappe.boot.user.default_workspace?.name || "");
		const private_home = `home-${frappe.user.name.toLowerCase()}`;
		const workspace = [frappe.workspaces?.[default_slug], frappe.workspaces?.[private_home], frappe.workspaces?.home, ...workspaces]
			.find((item) => item && item.module !== "OKR Management");
		return workspace ? `/app/${workspace.public ? "" : "private/"}${frappe.router.slug(workspace.title)}` : "/app";
	};
	$(document).on("click", ".navbar-home", (event) => {
		const route = frappe.get_route?.() || [];
		const is_okr_workspace = route[0] === "okr-workspace" || window.location.pathname === "/app/okr-workspace";
		if (!is_okr_workspace || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		window.location.assign(safe_home());
	});
	const route_permission_cache = new Map();
	const route_permission_ttl = 30000;
	const get_route_permission = async (doctype) => {
		const cached = route_permission_cache.get(doctype);
		if (cached && cached.expires > Date.now()) return cached.value;
		const value = await frappe.xcall("okr_management.routing.can_open_okr_route", { doctype });
		if (typeof value === "boolean") {
			route_permission_cache.set(doctype, { value, expires: Date.now() + route_permission_ttl });
		}
		return value;
	};
	let route_generation = 0;
	const get_destination = () => window.location.pathname.replace(/^\/+|\/+$/g, "");
	const check_okr_route = async (destination, generation) => {
		const slug = destination.replace(/^app\//, "").split("/")[0];
		const doctype = route_doctypes[slug];
		if (!doctype) return;
		let allowed;
		try {
			allowed = await get_route_permission(doctype);
		} catch (e) {
			return;
		}
		if (allowed === false && generation === route_generation && get_destination() === destination) {
			window.location.assign(safe_home());
		}
	};
	const handle_route_change = () => {
		const destination = get_destination();
		const generation = ++route_generation;
		setTimeout(() => check_okr_route(destination, generation), 0);
	};
	frappe.router.on("change", handle_route_change);
	handle_route_change();
})();
