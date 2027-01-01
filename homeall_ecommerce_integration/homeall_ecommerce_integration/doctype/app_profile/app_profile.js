// Copyright (c) 2027, Tes Pheakdey and contributors
// For license information, please see license.txt

frappe.provide("homeall.app_profile");

// `currency` names the field that holds the currency of the amount.
homeall.app_profile.cards = [
	{
		fieldname: "mtd_sales_revenue",
		label: __("MTD Sales Revenue"),
		note: __("This month so far"),
		icon: "trending-up",
		color: "blue",
		currency: "currency",
	},
	{
		fieldname: "receivable",
		label: __("Receivable"),
		note: __("Customer balance due"),
		icon: "receipt-text",
		color: "orange",
		currency: "currency",
	},
	{
		fieldname: "total_earned_cashback",
		label: __("Total Earned Cashback"),
		note: __("Lifetime"),
		icon: "hand-coins",
		color: "purple",
		currency: "currency",
	},
	{
		fieldname: "cashback_balance",
		label: __("Cashback Balance"),
		note: __("In the wallet"),
		icon: "wallet",
		color: "green",
		currency: "cashback_currency",
	},
];

frappe.ui.form.on("App Profile", {
	refresh(frm) {
		// Profiles live in Supabase and are only shown here.
		frm.disable_save();
		frm.page.set_indicator(
			frm.doc.active ? __("Active") : __("Inactive"),
			frm.doc.active ? "green" : "gray"
		);

		const field = frm.get_field("overview_cards");
		if (!field) return;
		field.html(homeall.app_profile.format_cards(frm.doc));
		// The cards replace these fields on the form. Print and reports still use them.
		homeall.app_profile.cards.forEach(({ fieldname }) => frm.toggle_display(fieldname, false));
	},
});

homeall.app_profile.format_cards = (doc) => {
	const escape = (text) => frappe.utils.escape_html(String(text));

	const cards = homeall.app_profile.cards.map((card) => {
		const value = doc[card.fieldname];
		const amount = value == null ? "—" : format_currency(value, doc[card.currency]);
		return (
			`<div style="display: flex; flex-direction: column; gap: 12px; min-width: 0; padding: 16px; ` +
			`background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px;">` +
			`<div style="display: flex; align-items: center; gap: 10px;">` +
			`<span aria-hidden="true" style="display: inline-flex; flex: none; align-items: center; ` +
			`justify-content: center; width: 32px; height: 32px; border-radius: 8px; ` +
			`background: var(--bg-${card.color}); color: var(--text-on-${card.color});">` +
			`${frappe.utils.icon(card.icon, "sm")}</span>` +
			`<span style="color: var(--text-muted);">${escape(card.label)}</span></div>` +
			`<div><div style="font-size: 24px; font-weight: 600; line-height: 1.3; ` +
			`color: var(--heading-color); overflow-wrap: anywhere;">${escape(amount)}</div>` +
			`<div style="font-size: var(--text-sm); color: var(--text-muted);">${escape(card.note)}</div>` +
			`</div></div>`
		);
	});

	return (
		`<div class="app-profile-cards" style="display: grid; gap: 12px; margin-bottom: 8px; ` +
		`grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));">${cards.join("")}</div>`
	);
};
