// Copyright (c) 2026, Tes Pheakdey and contributors
// For license information, please see license.txt

{% include "homeall_ecommerce_integration/homeall_ecommerce_integration/doctype/homeall_market_order/homeall_market_order_status.js" %}

frappe.listview_settings["Homeall Market Order"] = {
	onload(listview) {
		homeall.market_order.status_fields.forEach((fieldname) => {
			const field = listview.page.fields_dict[fieldname];
			if (!field) return;
			field.df.options = homeall.market_order.labelled_options(field.df.options);
			field.set_options();
		});
	},

	get_indicator(doc) {
		return [
			homeall.market_order.status_label(doc.status),
			homeall.market_order.status_colors[doc.status] || "gray",
			`status,=,${doc.status}`,
		];
	},

	formatters: Object.fromEntries(
		homeall.market_order.status_fields.map((fieldname) => [
			fieldname,
			(value) => frappe.utils.escape_html(homeall.market_order.status_label(value)),
		])
	),
};
