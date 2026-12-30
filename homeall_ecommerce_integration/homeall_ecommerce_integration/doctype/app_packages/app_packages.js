// Copyright (c) 2026, Tes Pheakdey and contributors
// For license information, please see license.txt

frappe.ui.form.on("App Packages", {
	setup(frm) {
		// frm.set_query("item_code", () => ({
		// 	filters: {
		// 		custom_is_package: 1,
		// 	},
		// }));
	},

	refresh(frm) {
		if (frm.is_new() || !frm.has_perm("write")) {
			return;
		}

		frm.add_custom_button(
			__("Sync to Supabase"),
			() => {
				if (frm.is_dirty()) {
					frappe.msgprint(__("Save your changes before syncing to Supabase."));
					return;
				}

				return frappe
					.call({
						method: "homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_packages.app_packages.sync_to_supabase",
						args: { name: frm.doc.name },
						freeze: true,
						freeze_message: __("Syncing package to Supabase..."),
					})
					.then(({ message }) => {
						if (message?.success) {
							frappe.show_alert({
								message: __("Package synced to Supabase"),
								indicator: "green",
							});
						}
					});
			},
			__("Action")
		);
	},
});
