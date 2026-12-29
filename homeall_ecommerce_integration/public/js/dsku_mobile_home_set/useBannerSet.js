import { computed, ref } from "vue";
import { BANNER_KEY, TITLE_LANGUAGES } from "./data";
import { uploadImage as sendImage } from "./uploadImage";
import { clone } from "./utils";

const PAGE_MODULE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.dsku_mobile_home_set";
const GET_BANNER_SET = `${PAGE_MODULE}.get_banner_set`;
const SAVE_BANNER_SET = `${PAGE_MODULE}.save_banner_set`;

// Fields the form edits and the server saves. The rest (id, key, createdAt, updatedAt) is read-only.
const BANNER_FIELDS = [
	"title",
	"titles",
	"showTitle",
	"display",
	"aspect",
	"contentStyle",
	"backgroundColor",
	"maxItems",
	"autoplay",
	"interval",
	"loop",
	"showIndicators",
	"status",
	"startDate",
	"endDate",
];
const ITEM_FIELDS = ["internalName", "showTitle", "linkType", "linkTarget", "published", "localizations"];

// One language of an item. Keys are the ones stored in Supabase; focal point 0 = left/top, 1 = right/bottom.
const EMPTY_LOCALIZATION = {
	title: "",
	subtitle: "",
	cta_label: "",
	accessibility_text: "",
	image_url: "",
	wide_image_url: "",
	focal_x: 0.5,
	focal_y: 0.5,
};

let seq = 0;
const newId = () => `bni-new-${Date.now()}-${++seq}`;

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function normalizeLocalizations(stored) {
	const out = {};
	for (const { code } of TITLE_LANGUAGES) {
		out[code] = { ...EMPTY_LOCALIZATION };
		for (const key of Object.keys(EMPTY_LOCALIZATION)) out[code][key] = stored?.[code]?.[key] ?? out[code][key];
	}
	return out;
}

// Every language needs a key for its input, even when Supabase has none.
function normalize(set) {
	const titles = set.titles && typeof set.titles === "object" ? set.titles : {};
	set.titles = {
		...titles,
		...Object.fromEntries(TITLE_LANGUAGES.map(({ code }) => [code, titles[code] ?? ""])),
	};
	for (const item of set.items) {
		item.localizations = normalizeLocalizations(item.localizations);
		// Copies of one language; the form edits `localizations` instead.
		delete item.title;
		delete item.subtitle;
		delete item.imageUrl;
		delete item.color; // the banner's backgroundColor
	}
	return set;
}

// Only the languages that changed, so untouched ones are not rewritten.
function changedLanguages(item, old) {
	return Object.fromEntries(
		Object.entries(item.localizations).filter(([code, loc]) => !same(loc, old?.localizations[code]))
	);
}

// Only what changed since the last load/save. When items changed, the list is sent in display
// order (that also tells the server about moves and removals), and an unchanged item is just {id}.

export function changes(saved, draft) {
	const out = {};
	for (const field of BANNER_FIELDS) {
		if (!same(draft[field], saved[field])) out[field] = draft[field];
	}
	if (!same(draft.items, saved.items)) {
		const before = Object.fromEntries(saved.items.map((item) => [item.id, item]));
		out.items = draft.items.map((item) => {
			const old = before[item.id];
			const fields = old ? ITEM_FIELDS.filter((f) => !same(item[f], old[f])) : ITEM_FIELDS;
			return Object.fromEntries([
				["id", item.id],
				...fields.map((f) => [f, f === "localizations" ? changedLanguages(item, old) : item[f]]),
			]);
		});
	}
	return out;
}

function itemErrors(item) {
	const errors = {};
	// Image-only banners (content_style image_only) have no title.
	const english = item.localizations.en;
	if (!english.title.trim() && !english.image_url) errors.title = __("Add an English title or main image");
	if (item.linkType !== "None" && !item.linkTarget.trim()) {
		errors.linkTarget = item.linkType === "URL" ? __("Enter a URL") : __("Enter a target");
	}
	if (item.linkType === "URL" && item.linkTarget.trim() && !/^https?:\/\//i.test(item.linkTarget.trim())) {
		errors.linkTarget = __("URL must start with http:// or https://");
	}
	return errors;
}

export function useBannerSet() {
	const saved = ref(null);
	const draft = ref(null);
	const loading = ref(false);
	const loaded = ref(false);
	const loadError = ref("");
	const saving = ref(false);
	const uploading = ref(0); // uploads in progress; saving waits for them

	async function load() {
		loading.value = true;
		loadError.value = "";
		try {
			const { message } = await frappe.call({ method: GET_BANNER_SET, args: { name: BANNER_KEY } });
			normalize(message);
			saved.value = clone(message);
			draft.value = clone(message);
			loaded.value = true;
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
			loadError.value = __("Could not load {0} from Supabase.", [BANNER_KEY]);
			return false;
		} finally {
			loading.value = false;
		}
	}

	const dirty = computed(
		() => !!draft.value && JSON.stringify(draft.value) !== JSON.stringify(saved.value)
	);
	const errors = computed(() => {
		const d = draft.value;
		if (!d) return { title: null, interval: null, maxItems: null, endDate: null, items: {} };
		return {
			title: d.title.trim() ? null : __("Title is required"),
			interval: d.interval >= 2 && d.interval <= 30 ? null : __("Use 2–30 seconds"),
			// null means Supabase has no limit stored; a cleared input is "".
			maxItems:
				d.maxItems === null || (Number.isInteger(d.maxItems) && d.maxItems >= 1)
					? null
					: __("Use a whole number of 1 or more"),
			endDate: d.startDate && d.endDate && d.endDate < d.startDate ? __("End date is before start date") : null,
			items: Object.fromEntries(d.items.map((item) => [item.id, itemErrors(item)])),
		};
	});
	const valid = computed(
		() =>
			!!draft.value &&
			!errors.value.title &&
			!errors.value.endDate &&
			(draft.value.display === "Single" || !errors.value.maxItems) &&
			(draft.value.display !== "Carousel" || !draft.value.autoplay || !errors.value.interval) &&
			Object.values(errors.value.items).every((e) => !Object.keys(e).length)
	);
	const publishedCount = computed(() => draft.value?.items.filter((i) => i.published).length ?? 0);

	function addItem() {
		const items = draft.value.items;
		items.push({
			id: newId(),
			internalName: "",
			showTitle: true,
			localizations: normalizeLocalizations({ en: { title: __("New banner") } }),
			linkType: "None",
			linkTarget: "",
			published: false,
		});
	}

	function removeItem(id) {
		const items = draft.value.items;
		const index = items.findIndex((i) => i.id === id);
		if (index !== -1) items.splice(index, 1);
	}

	function moveItem(id, delta) {
		const items = draft.value.items;
		const from = items.findIndex((i) => i.id === id);
		const to = from + delta;
		if (from === -1 || to < 0 || to >= items.length) return;
		const [item] = items.splice(from, 1);
		items.splice(to, 0, item);
	}

	async function uploadImage(file) {
		uploading.value++;
		try {
			return await sendImage(file);
		} finally {
			uploading.value--;
		}
	}

	// Resolves true when Supabase has the draft. Sends only the changed fields, and nothing at all
	// when no saved field changed.
	async function save() {
		if (!valid.value || saving.value || uploading.value) return false;
		const diff = changes(saved.value, draft.value);
		if (!Object.keys(diff).length) {
			saved.value = clone(draft.value);
			return true;
		}
		saving.value = true;
		try {
			const { message } = await frappe.call({
				method: SAVE_BANNER_SET,
				args: { name: BANNER_KEY, changes: diff, updated_at: saved.value.updatedAt },
			});
			normalize(message);
			saved.value = clone(message);
			draft.value = clone(message);
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error; the draft is kept so no edit is lost.
			console.error(e);
			return false;
		} finally {
			saving.value = false;
		}
	}

	function discard() {
		draft.value = clone(saved.value);
	}

	return {
		draft,
		saved,
		dirty,
		errors,
		valid,
		publishedCount,
		loading,
		loaded,
		loadError,
		saving,
		uploading,
		uploadImage,
		load,
		addItem,
		removeItem,
		moveItem,
		save,
		discard,
	};
}
