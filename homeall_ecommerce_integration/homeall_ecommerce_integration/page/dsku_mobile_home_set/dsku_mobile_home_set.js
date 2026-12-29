frappe.pages["dsku-mobile-home-set"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({
		parent: wrapper,
		title: "DSKU Mobile Home Setting",
		single_column: true,
	});
};

frappe.pages["dsku-mobile-home-set"].on_page_show = function (wrapper) {
	wrapper.dskuMobileHomeSetVisible = true;
	// The desk shows the page again on every back/forward between its #sections. The app follows the
	// hash itself; mounting it again would drop unsaved changes.
	if (wrapper.dskuMobileHomeSetApp) return;

	const $mount = $(wrapper).find(".layout-main-section");
	$mount.empty();

	frappe.require("dsku_mobile_home_set.bundle.js").then(() => {
		if (!wrapper.dskuMobileHomeSetVisible) return;
		wrapper.dskuMobileHomeSetApp?.destroy();
		wrapper.dskuMobileHomeSetApp = new frappe.ui.DskuMobileHomeSetPage({
			wrapper: $mount,
			page: wrapper.page,
		});
	});
};

frappe.pages["dsku-mobile-home-set"].on_page_hide = function (wrapper) {
	wrapper.dskuMobileHomeSetVisible = false;
	wrapper.dskuMobileHomeSetApp?.destroy();
	wrapper.dskuMobileHomeSetApp = null;
};
