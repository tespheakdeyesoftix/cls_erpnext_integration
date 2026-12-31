// Copyright (c) 2026, Tes Pheakdey and contributors
// For license information, please see license.txt

{% include "homeall_ecommerce_integration/homeall_ecommerce_integration/doctype/homeall_market_order/homeall_market_order_status.js" %}

frappe.ui.form.on("Homeall Market Order", {
	refresh(frm) {
		// Orders live in Supabase: the fields are read-only and only a Workflow action changes an order.
		frm.disable_save();

		homeall.market_order.status_fields.forEach((fieldname) => {
			const { options } = frm.get_docfield(fieldname);
			if (typeof options === "string") {
				frm.set_df_property(
					fieldname,
					"options",
					homeall.market_order.labelled_options(options)
				);
			}
		});

		frm.page.set_indicator(
			homeall.market_order.status_label(frm.doc.status),
			homeall.market_order.status_colors[frm.doc.status] || "gray"
		);

		frm.set_df_property(
			"erp_order_number",
			"formatter",
			homeall.market_order.format_invoice
		);
		frm.set_df_property("delivery_address_snapshot", "label", __("Delivery Address"));
		frm.set_df_property(
			"delivery_address_snapshot",
			"formatter",
			homeall.market_order.format_address
		);
		homeall.market_order.load_timeline(frm);
	},

	before_workflow_action(frm) {
		frm.invoice_before_action = frm.doc.erp_order_number;
		// Frappe freezes the page before this event, which would block the dialog.
		frappe.dom.unfreeze();
		return homeall.market_order
			.confirm_action(frm, frm.selected_workflow_action)
			.finally(() => frappe.dom.freeze());
	},

	after_workflow_action(frm) {
		const invoice = frm.doc.erp_order_number;
		frappe.show_alert({
			message:
				invoice && invoice !== frm.invoice_before_action
					? __("Draft Sales Invoice {0} created", [
							frappe.utils.get_form_link("Sales Invoice", invoice, true),
					  ])
					: __("Order status updated"),
			indicator: "green",
		});
	},
});

// Reads the number from the document, because Frappe has already escaped the value of a Data field.
homeall.market_order.format_invoice = (_value, _df, _options, doc) => {
	const invoice = doc?.erp_order_number;
	if (!invoice) return "";
	return frappe.model.can_read("Sales Invoice")
		? frappe.utils.get_form_link("Sales Invoice", invoice, true)
		: frappe.utils.escape_html(invoice);
};

homeall.market_order.parse_address = (value) => {
	try {
		const address = JSON.parse(value);
		return address && typeof address === "object" && !Array.isArray(address) ? address : null;
	} catch {
		return null;
	}
};

homeall.market_order.get_map_url = ({ latitude, longitude }) => {
	const coordinates = [latitude, longitude];
	const is_valid = coordinates.every(
		(value) => value != null && value !== "" && Number.isFinite(Number(value))
	);
	return is_valid
		? `https://www.google.com/maps/search/?api=1&query=${coordinates.map(Number).join(",")}`
		: null;
};

// Shows the address snapshot as a card. Customers type these values, so each one is escaped.
homeall.market_order.format_address = (value) => {
	const address = homeall.market_order.parse_address(value);
	if (!address) return frappe.form.formatters.Code(value);

	const escape = (text) => frappe.utils.escape_html(String(text));
	const muted = "color: var(--text-muted);";
	const parts = [];

	const name = address.recipient_name || address.label;
	if (name || address.is_default) {
		const badge = address.is_default
			? `<span class="indicator-pill blue no-indicator-dot">${__("Default")}</span>`
			: "";
		parts.push(
			`<div style="display: flex; justify-content: space-between; gap: 8px;">` +
				`<strong style="font-size: var(--text-lg);">${escape(name || "")}</strong>${badge}</div>`
		);
	}
	if (address.label && address.label !== name) {
		parts.push(`<div style="${muted}">${escape(address.label)}</div>`);
	}
	if (address.phone) {
		const number = String(address.phone).replace(/[^+\d]/g, "");
		const phone = escape(address.phone);
		parts.push(`<div>${number ? `<a href="tel:${number}">${phone}</a>` : phone}</div>`);
	}

	const full_address =
		address.formatted_address ||
		[address.address_line1, address.address_line2].filter(Boolean).join(", ");
	if (full_address) {
		parts.push(`<div style="margin-top: 8px;">${escape(full_address)}</div>`);
	}

	const rows = [
		[__("Street"), address.street],
		[__("Village"), address.village],
		[__("Commune"), address.commune],
		[__("District"), address.district],
		[__("City"), address.city],
		[__("Province"), address.state_province],
		[__("Postal Code"), address.postal_code],
		[__("Country"), address.country_code],
		[__("Landmark"), address.landmark],
		[__("Delivery Note"), address.delivery_note],
	].filter(([, text]) => text);
	if (rows.length) {
		const cells = rows.map(
			([label, text]) =>
				`<span style="${muted}">${label}</span><span style="min-width: 0;">${escape(text)}</span>`
		);
		parts.push(
			`<div style="display: grid; grid-template-columns: max-content 1fr; gap: 4px 16px; ` +
				`margin-top: 8px; padding-top: 12px; border-top: 1px solid var(--border-color);">` +
				`${cells.join("")}</div>`
		);
	}

	const map_url = homeall.market_order.get_map_url(address);
	if (map_url) {
		parts.push(
			`<div style="margin-top: 8px;"><a href="${map_url}" target="_blank" rel="noopener noreferrer">` +
				`${__("Open in Google Maps")}</a></div>`
		);
	}

	if (!parts.length) return frappe.form.formatters.Code(value);

	// The field keeps whitespace and is styled as a disabled input, so the card resets both.
	return (
		`<div class="delivery-address-card" style="display: grid; gap: 4px; max-width: 560px; ` +
		`margin: 4px 0; padding: 16px; white-space: normal; overflow-wrap: anywhere; ` +
		`color: var(--text-color); background: var(--card-bg); ` +
		`border: 1px solid var(--border-color); border-radius: var(--border-radius);">` +
		`${parts.join("")}</div>`
	);
};

// The normal way through the shop. Rejected and cancelled orders leave it.
homeall.market_order.status_flow = [
	"pending",
	"accepted",
	"processing",
	"out_for_delivery",
	"delivered",
	"completed",
];

// Loaded apart from the order, so an error here does not stop the form from opening.
homeall.market_order.load_timeline = async (frm) => {
	const field = frm.get_field("timeline_html");
	if (!field) return;

	const order_id = frm.doc.name;
	const request = (frm.timeline_request = {});
	const message = (text) => `<p style="color: var(--text-muted);">${text}</p>`;
	let html;
	field.html(message(__("Loading...")));
	try {
		const { status, history } = await frappe.xcall(
			"homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.orders.get_order_status_history",
			{ order_id },
			"GET"
		);
		html = homeall.market_order.format_timeline(
			homeall.market_order.get_timeline(status, history, frm.doc.created_at)
		);
	} catch {
		html = message(__("Could not load the timeline. Reload the page to try again."));
	}
	// The user may have opened another order, or changed this one, in the meantime
	if (frm.timeline_request === request) field.html(html);
};

// Returns the steps from first to last: what happened, where the order is now, and what is left.
homeall.market_order.get_timeline = (status, history, created_at) => {
	const changes = [...(history || [])]
		.reverse() // Supabase sends the newest first
		.filter(({ from_status, to_status }) => from_status || to_status !== "pending")
		// Supabase and ERPNext can both save the same change
		.filter(
			(row, index, rows) =>
				!index ||
				row.from_status !== rows[index - 1].from_status ||
				row.to_status !== rows[index - 1].to_status
		)
		.map(({ to_status, changed_at, changed_by, reason }) => ({
			status: to_status,
			time: changed_at,
			by: changed_by,
			reason,
			state: "done",
		}));
	const steps = [{ status: "order_placed", time: created_at, state: "done" }, ...changes];

	if (steps.at(-1).status !== status) steps.push({ status });
	steps.at(-1).state = "current";

	const position = homeall.market_order.status_flow.indexOf(status);
	const next = position < 0 ? [] : homeall.market_order.status_flow.slice(position + 1);
	return [...steps, ...next.map((next_status) => ({ status: next_status, state: "next" }))];
};

homeall.market_order.format_timeline = (steps) => {
	const escape = (text) => frappe.utils.escape_html(String(text));
	const is_uuid = (text) => /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(text);
	const muted = "color: var(--text-muted);";

	const rows = steps.map(({ status, time, by, reason, state }, index) => {
		const color = homeall.market_order.status_colors[status] || "blue";
		const label = escape(homeall.market_order.status_label(status));
		const dot =
			state === "next"
				? "background: var(--card-bg); border: 2px solid var(--gray-400);"
				: `background: var(--${color}-500);`;
		const line =
			index < steps.length - 1
				? `<span style="flex: 1; width: 2px; margin: 4px 0; background: var(--border-color);"></span>`
				: "";
		const title =
			state === "current"
				? `<span class="indicator-pill ${color} no-indicator-dot">${label}</span>`
				: `<span style="${state === "next" ? muted : "font-weight: 500;"}">${label}</span>`;
		const details = [
			time ? escape(frappe.form.formatters.Datetime(time)) : "",
			// Changes made outside ERPNext carry a user ID, which tells staff nothing
			by && !is_uuid(by) ? __("By {0}", [escape(by)]) : "",
		].filter(Boolean);

		return (
			`<li style="display: flex; gap: 12px;"${state === "current" ? ' aria-current="step"' : ""}>` +
			`<span style="display: flex; flex-direction: column; align-items: center; width: 12px;">` +
			`<span style="flex: none; width: 12px; height: 12px; margin-top: 5px; border-radius: 50%; ${dot}"></span>` +
			`${line}</span>` +
			`<div style="min-width: 0; padding-bottom: 20px; overflow-wrap: anywhere;">${title}` +
			(details.length ? `<div style="${muted}">${details.join(" · ")}</div>` : "") +
			(reason
				? `<div style="white-space: pre-wrap;">${__("Reason")}: ${escape(reason)}</div>`
				: "") +
			`</div></li>`
		);
	});
	return `<ol style="max-width: 560px; margin: 0; padding: 0; list-style: none;">${rows.join("")}</ol>`;
};

// Statuses that need a Sales Invoice, as in INVOICE_STATUSES of api/v1/order_invoice.py.
homeall.market_order.invoice_statuses = [
	"accepted",
	"processing",
	"out_for_delivery",
	"delivered",
	"completed",
];

// Statuses that need a reason, as in REASON_REQUIRED_STATUSES of api/v1/orders.py.
homeall.market_order.reason_statuses = ["rejected", "cancelled"];

// Each action is named after the label of the status it leads to.
homeall.market_order.leads_to = (action, statuses) =>
	statuses.some((status) => homeall.market_order.status_label(status) === action);

homeall.market_order.get_notice = (frm, action) => {
	const invoice = frm.doc.erp_order_number;
	const needs_invoice = homeall.market_order.leads_to(
		action,
		homeall.market_order.invoice_statuses
	);
	if (needs_invoice) {
		return invoice
			? ""
			: __("A draft Sales Invoice will be created for this order, unless it already has one.");
	}
	return invoice
		? __("Sales Invoice {0} will not be changed. Cancel or delete it yourself if needed.", [
				frappe.utils.escape_html(invoice),
		  ])
		: "";
};

// Resolves when the user confirms and rejects when they close the dialog, which stops the action.
homeall.market_order.confirm_action = (frm, action) =>
	new Promise((resolve, reject) => {
		const notice = homeall.market_order.get_notice(frm, action);
		const needs_reason = homeall.market_order.leads_to(
			action,
			homeall.market_order.reason_statuses
		);
		const dialog = new frappe.ui.Dialog({
			title: __(action),
			fields: [
				...(notice
					? [{ fieldname: "notice", fieldtype: "HTML", options: `<p>${notice}</p>` }]
					: []),
				{
					fieldname: "reason",
					fieldtype: "Small Text",
					label: __("Reason"),
					reqd: needs_reason ? 1 : 0,
				},
			],
			primary_action_label: __("Confirm"),
			primary_action({ reason }) {
				// Sent with the document and saved in the order's status history
				frm.doc.status_reason = reason || null;
				resolve();
				dialog.hide();
			},
			onhide: () => reject(new Error("Workflow action cancelled")),
		});
		dialog.show();
	});
