// Sections and fixed options of the DSKU Mobile Home Setting page.

// `hash` is the section's part of the page URL (…/dsku-mobile-home-set#banner).
export const SECTIONS = [
	{
		id: "banners",
		hash: "banner",
		label: "Banners",
		description: "Promotional placements and hero images",
		icon: "image",
		// Only one banner set (dsku.home.banners) exists, so it is edited as a single form.
		variant: "form",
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
		// Only one layout (dsku-home) exists, so it is edited as a single form, like the banners.
		variant: "form",
	}

];

export const DISPLAY_STYLES = ["Single", "Carousel", "Horizontal Cards"];

export const ASPECT_RATIOS = [
	{ value: "Hero 16 9", label: "Hero 16:9", ratio: "16 / 9" },
	{ value: "Wide 3 1", label: "Wide 3:1", ratio: "3 / 1" },
	{ value: "Card 3 2", label: "Card 3:2", ratio: "3 / 2" },
	{ value: "Square 1 1", label: "Square 1:1", ratio: "1 / 1" },
];

export const LINK_TYPES = ["None", "Deeplink", "Category", "Brand", "Product", "Collection", "URL"];

// Languages of the banner set's display title (Supabase `banners.titles`).
export const TITLE_LANGUAGES = [
	{ code: "en", label: "English" },
	{ code: "km", label: "Khmer" },
	{ code: "zh", label: "Chinese" },
];

// Supabase `content_style` values.
export const CONTENT_STYLES = [
	{ value: "image_only", label: "Image only" },
	{ value: "text_overlay", label: "Text overlay" },
	{ value: "image_with_caption", label: "Image with caption" }
];


export const BANNER_KEY = "dsku.home.banners";


