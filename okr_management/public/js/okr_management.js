window.okr_management = window.okr_management || {};

(() => {
	const page_cache_version = "20261207-4";

	try {
		if (window.localStorage?.getItem("_okr_workspace_cache_version") !== page_cache_version) {
			window.localStorage?.removeItem("_page:okr-workspace");
			window.localStorage?.removeItem("_page:objective");
			window.localStorage?.setItem("_okr_workspace_cache_version", page_cache_version);
		}
	} catch (error) {
		// Ignore unavailable localStorage.
	}
})();

frappe.listview_settings["OKR Objective"] = {
	onload(listview) {
		$(listview.page.wrapper).addClass("okr-objective-list");

		// Frappe always promotes title_field to the first (subject) column.
		// Build this list with name as its subject, then restore DocType metadata.
		const setup_columns = listview.setup_columns.bind(listview);
		listview.setup_columns = function () {
			const title_field = this.meta.title_field;
			this.meta.title_field = null;
			setup_columns();
			this.meta.title_field = title_field;
		};
		listview.setup_columns();

		// Frappe counts the hidden tag column toward its responsive limit.
		// Build all meaningful columns before applying the final order.
		if (Number(listview.list_view_settings.total_fields || 0) < 5) {
			listview.list_view_settings.total_fields = 5;
			listview.setup_columns();
		}

		const preferred_order = ["name", "objective_title", "level", "priority"];
		const columns_by_field = new Map(
			listview.columns
				.filter((column) => column.df?.fieldname)
				.map((column) => [column.df.fieldname, column])
		);
		const preferred_columns = preferred_order
			.map((fieldname) => {
				if (columns_by_field.has(fieldname)) return columns_by_field.get(fieldname);
				const df = frappe.meta.get_docfield(listview.doctype, fieldname);
				return df ? { type: "Field", df } : null;
			})
			.filter(Boolean);
		const id_column = preferred_columns.find((column) => column.df?.fieldname === "name");
		const title_column = preferred_columns.find(
			(column) => column.df?.fieldname === "objective_title"
		);
		if (id_column) id_column.type = "Subject";
		if (title_column) title_column.type = "Field";

		const fixed_columns = listview.columns.filter((column) => !column.df?.fieldname);
		const remaining_columns = listview.columns.filter(
			(column) => column.df?.fieldname && !preferred_order.includes(column.df.fieldname)
		);
		listview.columns = [...preferred_columns, ...fixed_columns, ...remaining_columns];
		listview.render_header(true);

		// Frappe can rebuild the default columns after metadata refreshes.
		// Reapply the requested order immediately before every row render.
		const original_before_render = listview.before_render.bind(listview);
		listview.before_render = function () {
			const current_by_field = new Map(
				this.columns
					.filter((column) => column.df?.fieldname)
					.map((column) => [column.df.fieldname, column])
			);
			const ordered = preferred_order
				.map((fieldname) => current_by_field.get(fieldname))
				.filter(Boolean);
			const current_id = ordered.find((column) => column.df?.fieldname === "name");
			const current_title = ordered.find(
				(column) => column.df?.fieldname === "objective_title"
			);
			if (current_id) current_id.type = "Subject";
			if (current_title) current_title.type = "Field";
			const non_fields = this.columns.filter((column) => !column.df?.fieldname);
			this.columns = [...ordered, ...non_fields];
			this.render_header(true);
			return original_before_render();
		};

		if (!document.getElementById("okr-objective-list-layout")) {
			$("<style>", { id: "okr-objective-list-layout" })
				.text(
					`
                    .okr-objective-list .list-row .level-left {
                        min-width: 0;
                        flex: 1 1 auto;
                    }
                    .okr-objective-list .list-row-col:nth-of-type(2) {
                        flex: 0 0 230px !important;
                        min-width: 230px;
                    }
                    .okr-objective-list .list-row-col:nth-of-type(3) {
                        flex: 1 1 420px !important;
                        min-width: 220px;
                    }
                    .okr-objective-list .list-row-col:nth-of-type(4) {
                        flex: 0 0 190px !important;
                        min-width: 160px;
                    }
                    .okr-objective-list .list-row-col:nth-of-type(5) {
                        flex: 0 0 130px !important;
                        min-width: 110px;
                    }
                `
				)
				.appendTo(document.head);
		}
	},
};

window.okr_management.linkify_http_urls = function (text) {
	const value = String(text || "");
	const url_pattern = /https?:\/\/[^\s<>"']+/gi;
	let html = "";
	let last_index = 0;
	for (const match of value.matchAll(url_pattern)) {
		const url = match[0];
		html += frappe.utils.escape_html(value.slice(last_index, match.index));
		let parsed;
		try {
			parsed = new URL(url);
		} catch (error) {
			parsed = null;
		}
		if (parsed && (parsed.protocol === "http:" || parsed.protocol === "https:")) {
			const safe_url = frappe.utils.escape_html(url);
			html += `<a href="${safe_url}" target="_blank" rel="noopener noreferrer">${safe_url}</a>`;
		} else {
			html += frappe.utils.escape_html(url);
		}
		last_index = match.index + url.length;
	}
	return html + frappe.utils.escape_html(value.slice(last_index));
};

window.okr_management.show_external_link = function (file_url) {
	let parsed;
	try {
		parsed = new URL(String(file_url));
	} catch (error) {
		frappe.msgprint(__("Invalid attachment URL."));
		return;
	}
	if (!(parsed.protocol === "http:" || parsed.protocol === "https:")) {
		frappe.msgprint(__("Only HTTP and HTTPS links can be opened."));
		return;
	}
	const exact_url = String(file_url);
	const dialog = new frappe.ui.Dialog({
		title: __("External Link"),
		fields: [{ fieldtype: "HTML", fieldname: "external_link" }],
	});
	const safe_url = frappe.utils.escape_html(exact_url);
	dialog.fields_dict.external_link.$wrapper.html(`
		<div class="okr-external-link-row">
			<input type="text" class="form-control okr-external-link-input" value="${safe_url}" readonly aria-label="${__("External link URL")}">
			<button type="button" class="btn btn-default okr-external-link-action" data-copy-external-link title="${__("Copy link")}" aria-label="${__("Copy link")}">
				<i class="fa fa-copy" aria-hidden="true"></i>
			</button>
			<button type="button" class="btn btn-primary okr-external-link-action" data-open-external-link title="${__("Open Link")}" aria-label="${__("Open Link")}">${frappe.utils.icon("external-link", "sm")}</button>
		</div>`);
	dialog.$wrapper.on("focus click", ".okr-external-link-input", function () {
		this.select();
	});
	dialog.$wrapper.on("click", "[data-copy-external-link]", () => {
		frappe.utils.copy_to_clipboard(exact_url);
		frappe.show_alert({ message: __("Link copied"), indicator: "green" });
	});
	dialog.$wrapper.on("click", "[data-open-external-link]", () => {
		const opened = window.open(exact_url, "_blank", "noopener,noreferrer");
		if (opened) opened.opener = null;
	});
	dialog.show();
};

window.okr_management.preview_attachment = function (file_url, is_external_link = false) {
	if (!file_url) return;
	let parsed;
	try {
		parsed = new URL(String(file_url), window.location.origin);
	} catch (error) {
		frappe.msgprint(__("Invalid attachment URL."));
		return;
	}
	if (
		is_external_link ||
		parsed.origin !== window.location.origin ||
		!(parsed.pathname.startsWith("/files/") || parsed.pathname.startsWith("/private/files/"))
	) {
		if (parsed.protocol === "http:" || parsed.protocol === "https:") {
			okr_management.show_external_link(String(file_url));
			return;
		}
		frappe.msgprint(__("Only HTTP and HTTPS links can be opened."));
		return;
	}

	const preview_url = parsed.pathname + parsed.search;
	const safe_url = frappe.utils.escape_html(preview_url);
	const filename = decodeURIComponent(parsed.pathname.split("/").pop() || __("Attachment"));
	const safe_filename = frappe.utils.escape_html(filename);
	const extension = filename.includes(".") ? filename.split(".").pop().toLowerCase() : "";
	const image_types = new Set(["png", "jpg", "jpeg", "gif", "webp", "bmp", "svg"]);
	const spreadsheet_types = new Set(["xlsx", "xlsm", "xls", "csv"]);

	const show_preview = (preview_html) => {
		const dialog = new frappe.ui.Dialog({
			title: __("Attachment: {0}", [filename]),
			size: "extra-large",
			fields: [{ fieldtype: "HTML", fieldname: "attachment_preview" }],
		});
		dialog.fields_dict.attachment_preview.$wrapper.html(preview_html);
		dialog.show();
		const download_html = `
			<a href="${safe_url}" download="${safe_filename}"
				class="btn btn-sm btn-primary okr-attachment-download" target="_blank" rel="noopener noreferrer"
				title="${__("Download attachment")}">
				${__("Download")}
			</a>`;
		const $modal_header = dialog.$wrapper.find(".modal-header");
		const $modal_actions = $modal_header.find(".modal-actions");
		$modal_header.css({
			display: "flex",
			alignItems: "center",
			justifyContent: "space-between",
			flexWrap: "nowrap",
			gap: "16px",
		});
		$modal_header.find(".modal-title").css({
			margin: 0,
			minWidth: 0,
			lineHeight: "1.35",
			wordBreak: "break-word",
		});
		if ($modal_actions.length) {
			$modal_actions.prepend($(download_html)).css({
				display: "flex",
				flexDirection: "row",
				alignItems: "center",
				justifyContent: "flex-end",
				flexWrap: "nowrap",
				gap: "8px",
				marginLeft: "auto",
				flexShrink: 0,
			});
			$modal_actions.children().css({ margin: 0, flexShrink: 0 });
			$modal_actions.find(".okr-attachment-download").css({
				display: "inline-flex",
				alignItems: "center",
				justifyContent: "center",
				padding: "6px 14px",
			});
		} else {
			$modal_header.append($(download_html));
		}
	};

	if (spreadsheet_types.has(extension)) {
		frappe.call({
			method: "okr_management.attachment_preview.get_spreadsheet_preview",
			args: { file_url: preview_url },
			freeze: true,
			freeze_message: __("Preparing spreadsheet preview..."),
			callback: (r) => {
				if (r.exc) return;
				const result = r.message || {};
				const rows = result.rows || [];
				if (!rows.length) {
					show_preview(`<div class="text-muted" style="padding:32px;text-align:center">${__("This spreadsheet is empty.")}</div>`);
					return;
				}
				const width = Math.max(...rows.map((row) => row.length), 1);
				const table = rows.map((row, row_index) => {
					const tag = row_index === 0 ? "th" : "td";
					const cells = Array.from({ length: width }, (_, index) =>
						`<${tag} style="padding:7px 10px;border:1px solid var(--border-color);white-space:nowrap;text-align:left">${frappe.utils.escape_html(String(row[index] ?? ""))}</${tag}>`
					).join("");
					return `<tr>${cells}</tr>`;
				}).join("");
				const note = result.truncated
					? `<div class="text-muted" style="padding:8px 2px">${__("Preview limited to the first {0} rows and {1} columns. Download to view the complete spreadsheet.", [100, 30])}</div>`
					: "";
				show_preview(`${note}<div style="max-height:70vh;overflow:auto;border:1px solid var(--border-color);border-radius:8px"><table style="border-collapse:collapse;min-width:100%;background:var(--card-bg);color:var(--text-color)">${table}</table></div>`);
			},
		});
		return;
	}

	if (image_types.has(extension)) {
		show_preview(`<div style="display:flex;justify-content:center;max-height:72vh;overflow:auto;background:var(--subtle-fg);padding:12px;border-radius:8px"><img src="${safe_url}" alt="${safe_filename}" style="max-width:100%;height:auto;object-fit:contain"></div>`);
		return;
	}
	const embedded_url = extension === "pdf" ? safe_url + "#toolbar=0&navpanes=0" : safe_url;
	show_preview(`<iframe src="${embedded_url}" title="${safe_filename}" style="width:100%;height:72vh;border:1px solid var(--border-color);border-radius:8px;background:var(--card-bg)"></iframe>`);
};

(() => {
	function escape_html(value) {
		return frappe.utils.escape_html(String(value ?? "—"));
	}

	function render_preview_cards(field, cards, empty_message, title) {
		if (!field || !field.$wrapper) return;
		const visible_cards = cards || [];
		const escape_html = (val) => frappe.utils.escape_html(String(val ?? "—"));
		const header_title = title || __("Context and Preview");

		const card_html = visible_cards.length
			? visible_cards
					.map((card) => {
						if (!card) return "";
						const wide = Boolean(card.wide);
						let val = "—";
						if (
							card.value !== undefined &&
							card.value !== null &&
							String(card.value).trim() !== ""
						) {
							val = String(card.value);
						}
						const content =
							card.html ||
							'<div style="font-size:13px;font-weight:' +
								(wide ? "500" : "600") +
								";color:#1e293b;line-height:" +
								(wide ? "1.5" : "1.4") +
								';word-break:break-word;white-space:pre-wrap;">' +
								escape_html(val) +
								"</div>";
						return (
							'<div style="' +
							(wide ? "width:100%;" : "flex:1 1 45%;min-width:180px;") +
							"display:flex;align-items:" +
							(wide ? "flex-start" : "center") +
							';gap:10px;background:#f8f9fc;border:1px solid #e3e8ef;border-radius:10px;padding:10px 14px;">' +
							'<span style="font-size:18px;flex-shrink:0;margin-top:' +
							(wide ? "2px" : "0") +
							';color:#5b6b8a;display:flex;align-items:center;">' +
							(card.icon || "📌") +
							"</span>" +
							'<div style="min-width:0;">' +
							'<div style="font-size:10px;font-weight:600;color:#8d99ae;text-transform:uppercase;letter-spacing:0.04em;margin-bottom:2px;">' +
							escape_html(__(card.label || "")) +
							"</div>" +
							content +
							"</div></div>"
						);
					})
					.join("")
			: '<div style="width:100%;padding:12px 14px;border:1px dashed #d6dbe6;border-radius:10px;color:var(--text-muted);background:#fbfcfe;">' +
			  escape_html(empty_message || __("No context available.")) +
			  "</div>";

		const title_html =
			'<div style="font-size:14px;font-weight:700;color:#0f172a;margin-bottom:10px;">' +
			escape_html(header_title) +
			"</div>";

		const cards_box_html =
			'<div style="border:1.5px solid #cbd5e0;border-radius:10px;background:#fafbff;padding:16px 18px;box-shadow:0 1px 6px rgba(0,0,0,0.06);display:flex;flex-wrap:wrap;gap:12px;">' +
			card_html +
			"</div>";

		field.$wrapper.prev(".okr-context-heading").remove();
		$(title_html).addClass("okr-context-heading").insertBefore(field.$wrapper);
		const full_html = cards_box_html;

		if (field.$wrapper && field.$wrapper[0]) {
			field.$wrapper[0].innerHTML = full_html;
		} else if (typeof field.set_value === "function") {
			field.set_value(full_html);
		}

		if (field.$wrapper) {
			field.$wrapper.css({
				border: "none",
				"border-radius": "0",
				background: "transparent",
				padding: "0",
				"box-shadow": "none",
				display: "block",
			});
		}
	}
})();

// Keep Connections closed by default on every OKR form.
(() => {
	const OKR_DOCTYPES = new Set([
		"OKR Plan",
		"OKR Objective",
		"OKR Key Result",
		"OKR Action Item",
		"OKR Check In",
	]);

	function collapse_okr_connections() {
		const route = frappe.get_route ? frappe.get_route() || [] : [];
		if (route[0] !== "Form" || !OKR_DOCTYPES.has(route[1])) return;

		localStorage.setItem("form-links-closed", "1");
		const links_area = window.cur_frm?.dashboard?.links_area;
		if (links_area && !links_area.is_collapsed()) {
			links_area.collapse(true);
		}
	}

	$(document).on("page-change route-change", () => {
		setTimeout(collapse_okr_connections, 0);
		setTimeout(collapse_okr_connections, 100);
	});
})();

// The document badge already contains the linked-record count.
// Suppress Frappe's separate open-record count after every dashboard refresh.
(() => {
	const OKR_DOCTYPES = new Set([
		"OKR Plan",
		"OKR Objective",
		"OKR Key Result",
		"OKR Action Item",
		"OKR Check In",
	]);

	["OKR Plan", "OKR Objective", "OKR Key Result", "OKR Action Item", "OKR Check In"].forEach(
		(doctype) => {
			frappe.ui.form.on(doctype, {
				dashboard_update(frm) {
					frm.$wrapper
						.find(".form-dashboard .open-notification")
						.addClass("hidden")
						.hide();

					// Ensure all document links show their count badge even if count is 0
					if (frm.dashboard_data?.count) {
						const all_links = [
							...(frm.dashboard_data.count.internal_links_found || []),
							...(frm.dashboard_data.count.external_links_found || []),
						];
						all_links.forEach((d) => {
							const $link = frm.$wrapper.find(`.form-dashboard .document-link[data-doctype="${d.doctype}"]`);
							if ($link.length) {
								let $count = $link.find(".count");
								if (!$count.length) {
									$count = $('<span class="count"></span>').prependTo($link.find(".document-link-badge"));
								}
								const count_num = cint(d.count);
								const count_text = count_num > 99 ? "99+" : `${count_num}`;
								$count.text(count_text).removeClass("hidden").show();
							}
						});
					}
				},
			});
		}
	);

	$(document).on("click", ".form-links .section-head", function () {
		const frm = window.cur_frm;
		if (frm && frm.dashboard && OKR_DOCTYPES.has(frm.doctype) && !frm.is_new()) {
			frm.dashboard._fetched_counts = false;
			if (typeof frm.dashboard.set_open_count === "function") {
				frm.dashboard.set_open_count();
			}
		}
	});
})();

// Track filters applied from Connections links and clear only those exact
// filters when navigating via sidebar, Awesomebar, workspace, or fresh load.
(() => {
	const CONNECTION_LINKS = {
		"OKR Plan": { target: "OKR Objective", fieldname: "parent_plan" },
		"OKR Objective": { target: "OKR Key Result", fieldname: "objective" },
		"OKR Key Result": { target: "OKR Action Item", fieldname: "parent_key_result" },
		"OKR Action Item": { target: "OKR Check In", fieldname: "action_item" },
	};
	const TARGET_META = Object.values(CONNECTION_LINKS).reduce((acc, cfg) => {
		acc[cfg.target] = cfg.fieldname;
		return acc;
	}, {});
	const SLUG_TO_DOCTYPE = {
		"okr-objective": "OKR Objective",
		objective: "OKR Objective",
		"okr-key-result": "OKR Key Result",
		"key-result": "OKR Key Result",
		"okr-action-item": "OKR Action Item",
		"action-item": "OKR Action Item",
		"okr-check-in": "OKR Check In",
		"check-in": "OKR Check In",
	};

	let pending_target = null;
	let active_list_target = null;

	function storage_key(doctype) {
		return `okr_connection_filter:${frappe.session?.user || ""}:${doctype}`;
	}

	function read_tracked(doctype, expected_fieldname) {
		try {
			const raw = localStorage.getItem(storage_key(doctype));
			if (!raw) return null;
			const parsed = JSON.parse(raw);
			const fieldname = expected_fieldname || TARGET_META[doctype];
			if (parsed?.fieldname === fieldname && parsed?.value) {
				return parsed;
			}
		} catch (error) {
			// Ignore unavailable localStorage.
		}
		return null;
	}

	function write_tracked(doctype, fieldname, value) {
		try {
			localStorage.setItem(storage_key(doctype), JSON.stringify({ fieldname, value }));
		} catch (error) {
			// Ignore unavailable localStorage.
		}
		pending_target = doctype;
		active_list_target = null;
	}

	function remove_tracked_key(doctype) {
		try {
			localStorage.removeItem(storage_key(doctype));
		} catch (error) {
			// Ignore unavailable localStorage.
		}
	}

	function matches_tracked(filter, tracked) {
		return (
			Array.isArray(filter) &&
			filter[1] === tracked.fieldname &&
			filter[2] === "=" &&
			filter[3] === tracked.value
		);
	}

	function clear_in_memory_filter(doctype, tracked) {
		const list_view = frappe.views?.list_view?.[`List/${doctype}/List`];
		if (!list_view?.filter_area?.filter_list) return;

		const std_field = list_view.page?.fields_dict?.[tracked.fieldname];
		const std_val = std_field?.get_value?.();
		const adv_filter = list_view.filter_area.filter_list.get_filter(tracked.fieldname);
		const adv_tuple = adv_filter?.get_value?.();

		if (std_val === tracked.value || matches_tracked(adv_tuple, tracked)) {
			list_view.filter_area.remove(tracked.fieldname);
		}
	}

	function load_user_settings(doctype) {
		return Promise.resolve(frappe.model.with_doctype(doctype)).then(() => {
			if (frappe.model.user_settings?.[doctype]) {
				return frappe.model.user_settings[doctype];
			}
			return frappe.model.user_settings.get(doctype).then((settings) => {
				frappe.model.user_settings[doctype] = settings || {};
				return frappe.model.user_settings[doctype];
			});
		});
	}

	function clear_tracked_filter(doctype, expected_fieldname) {
		const tracked = read_tracked(doctype, expected_fieldname);
		if (!tracked) {
			return Promise.resolve(false);
		}

		const finalize = () => {
			remove_tracked_key(doctype);
			clear_in_memory_filter(doctype, tracked);
			return true;
		};

		return load_user_settings(doctype)
			.then((saved) => {
				const existing_filters = saved?.List?.filters;
				if (Array.isArray(existing_filters)) {
					const cleaned = existing_filters.filter((f) => !matches_tracked(f, tracked));
					if (cleaned.length !== existing_filters.length) {
						return frappe.model.user_settings.save(doctype, "List", {
							filters: cleaned,
						});
					}
				}
				return null;
			})
			.then(finalize, finalize);
	}

	function attach_connection_tracker(frm) {
		const cfg = CONNECTION_LINKS[frm?.doctype];
		if (!cfg || frm.is_new() || !frm.dashboard || frm.dashboard._okr_conn_filter_tracked) {
			return;
		}
		if (typeof frm.dashboard.open_document_list !== "function") return;

		const open_document_list = frm.dashboard.open_document_list.bind(frm.dashboard);
		frm.dashboard.open_document_list = function ($link, show_open) {
			const doctype = $link?.attr("data-doctype");
			if (!show_open && doctype === cfg.target && frm.doc?.name) {
				write_tracked(cfg.target, cfg.fieldname, frm.doc.name);
			}
			return open_document_list($link, show_open);
		};
		frm.dashboard._okr_conn_filter_tracked = true;
	}

	function handle_route_change() {
		const route = frappe.get_route ? frappe.get_route() || [] : [];
		if (route[0] === "List" && TARGET_META[route[1]]) {
			const doctype = route[1];
			if (pending_target === doctype) {
				pending_target = null;
				active_list_target = doctype;
				return;
			}
			if (active_list_target === doctype) {
				return;
			}
			const previous_active = active_list_target;
			active_list_target = null;
			if (previous_active && read_tracked(previous_active)) {
				clear_tracked_filter(previous_active);
			}
			clear_tracked_filter(doctype);
			return;
		}

		if (route[0] === "Form" && active_list_target === route[1]) {
			return;
		}

		// Leaving the active connection drill-down for another page clears stale
		// connection filters while leaving manually saved filters untouched.
		pending_target = null;
		active_list_target = null;
		Object.keys(TARGET_META).forEach((doctype) => {
			if (read_tracked(doctype)) {
				clear_tracked_filter(doctype);
			}
		});
	}

	function clear_and_navigate(doctype, expected_fieldname) {
		const navigate = () => {
			active_list_target = null;
			pending_target = null;
			frappe.route_flags.replace_route = true;
			frappe.set_route("List", doctype, "List");
		};
		clear_tracked_filter(doctype, expected_fieldname).then(navigate, navigate);
	}

	Object.keys(CONNECTION_LINKS).forEach((source_doctype) => {
		frappe.ui.form.on(source_doctype, {
			refresh(frm) {
				attach_connection_tracker(frm);
			},
		});
	});

	window.okr_management.connection_filters = {
		attach_connection_tracker,
		clear_tracked_filter,
		clear_and_navigate,
		handle_route_change,
	};

	$(document).on("page-change", handle_route_change);
	$(document).on("click", ".sidebar-item-container a[href], .desk-sidebar a[href]", function () {
		const href = ($(this).attr("href") || "").toLowerCase();
		for (const [slug, doctype] of Object.entries(SLUG_TO_DOCTYPE)) {
			if (href.endsWith(`/app/${slug}`) || href.endsWith(`/app/list/${slug}/list`)) {
				if (active_list_target === doctype) {
					active_list_target = null;
					pending_target = null;
					clear_tracked_filter(doctype);
				}
				break;
			}
		}
	});
})();
