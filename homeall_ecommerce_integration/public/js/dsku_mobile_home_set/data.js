// Sections and fixed options of the DSKU Mobile Home Setting page.

// `hash` is the section's part of the page URL (…/dsku-mobile-home-set#banner).
export const SECTIONS = [
	{
		id: "banners",
		hash: "banner",
		label: "Banners",
		description: "Promotional placements and hero images",
		icon: "image",
		variant: "banners",
	},
	{
		id: "shortcuts",
		hash: "shortcut",
		label: "Shortcuts",
		description: "App shortcut groups and actions",
		icon: "apps",
		variant: "shortcuts",
	},
	{
		id: "layouts",
		hash: "layout",
		label: "App Screen Layouts",
		description: "App screen blocks and audience targeting",
		icon: "layout",
		// Only one layout (dsku-home) exists, so it is edited as a single form.
		variant: "form",
	},
];

// Artwork templates of a banner (Supabase `banners.style`), also listed in dsku_mobile_home_set.py.
// Sizes are on a screen that is 390 wide; the app scales them to the phone.
export const BANNER_STYLES = [
	{ value: "classic_banner", label: "Classic banner", width: 360, height: 126, perPage: 1 },
	{ value: "full_width_hero", label: "Full-width hero", width: 390, height: 180, perPage: 1 },
	{ value: "full_width_strip", label: "Full-width strip", width: 390, height: 96, perPage: 1 },
	{ value: "product_spotlight", label: "Product spotlight", width: 390, height: 216, perPage: 1 },
	{ value: "slim_strip", label: "Slim strip", width: 360, height: 72, perPage: 1 },
	{ value: "two_offers", label: "Two offers", width: 175, height: 104, perPage: 2 },
	{ value: "voucher_ticket", label: "Voucher ticket", width: 360, height: 112, perPage: 1 },
];

export const MAX_BANNER_ITEMS = 20;

// What a tap on a banner or shortcut item does.
export const ACTION_TYPES = [
	{ value: "none", label: "None" },
	{ value: "deeplink", label: "Deep link" },
	{ value: "web", label: "Web page" },
];
export const OPEN_IN = [
	{ value: "webview", label: "Inside the app" },
	{ value: "external_browser", label: "External browser" },
];

// Languages of titles and artwork in Supabase.
export const TITLE_LANGUAGES = [
	{ code: "en", label: "English" },
	{ code: "km", label: "Khmer" },
	{ code: "zh", label: "Chinese" },
];
