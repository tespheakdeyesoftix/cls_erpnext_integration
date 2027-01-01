// Copyright (c) 2027, Tes Pheakdey and contributors
// For license information, please see license.txt

frappe.listview_settings["App Profile"] = {
	// The amounts need their currency
	add_fields: ["active", "currency", "cashback_currency"],

	get_indicator(doc) {
		return doc.active
			? [__("Active"), "green", "active,=,1"]
			: [__("Inactive"), "gray", "active,=,0"];
	},
};
