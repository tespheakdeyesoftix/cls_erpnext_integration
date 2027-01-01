import { computed, ref } from "vue";
import { MAX_BANNER_ITEMS, TITLE_LANGUAGES } from "./data";
import { uploadImage as sendImage } from "./uploadImage";
import { clone } from "./utils";

const MODULE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.dsku_mobile_home_set";

// Fields the form edits and the server saves. The rest (id, name, updatedAt) is read-only.
const FIELDS = [
	"title",
	"style",
	"titles",
	"showTitle",
	"autoplay",
	"interval",
	"loop",
	"showIndicators",
	"published",
	"startsAt",
	"endsAt",
];
const ITEM_FIELDS = [
	"internalName",
	"published",
	"showAds",
	"actionType",
	"actionUrl",
	"openIn",
	"localizations",
];

const LINK_RULES = {
	deeplink: {
		pattern: /^(dsku|homeall):\/\/\S+$/,
		message: () => __("Enter a link that starts with dsku:// or homeall://"),
	},
	web: {
		pattern: /^https:\/\/[^\s/]\S*$/i,
		message: () => __("Enter a link that starts with https://"),
	},
};

let seq = 0;
const newId = () => `bni-new-${Date.now()}-${++seq}`;

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Every language needs a key for its inputs, even when Supabase has none.
const allLanguages = (valueOf) => Object.fromEntries(TITLE_LANGUAGES.map(({ code }) => [code, valueOf(code)]));
const allLocalizations = (stored = {}) =>
	allLanguages((code) => ({ image_url: "", wide_image_url: "", accessibility_text: "", ...stored[code] }));

function normalize(banner) {
	const { titles } = banner;
	banner.titles = allLanguages((code) => titles[code] ?? "");
	for (const item of banner.items) item.localizations = allLocalizations(item.localizations);
	return banner;
}

// Only what changed since the last load/save. When items changed, the list is sent in display
// order (that also tells the server about moves and removals), and an unchanged item is just {id}.
export function changes(saved, draft) {
	const out = {};
	for (const field of FIELDS) {
		if (!same(draft[field], saved[field])) out[field] = draft[field];
	}
	if (!same(draft.items, saved.items)) {
		const before = Object.fromEntries(saved.items.map((item) => [item.id, item]));
		out.items = draft.items.map((item) => {
			const old = before[item.id];
			const fields = old ? ITEM_FIELDS.filter((f) => !same(item[f], old[f])) : ITEM_FIELDS;
			return Object.fromEntries([["id", item.id], ...fields.map((f) => [f, item[f]])]);
		});
	}
	return out;
}

// Errors of one item: {en, km, zh} for its languages, and one per field.
function itemErrors(item, others) {
	const out = {};
	for (const { code } of TITLE_LANGUAGES) {
		const loc = item.localizations[code];
		if (!loc.image_url && (loc.wide_image_url || loc.accessibility_text.trim())) {
			out[code] = __("Add a main image for this language");
		}
	}
	if (item.published && !item.localizations.en.image_url) {
		out.en = __("Add an English main image before publishing this item");
	}
	const rule = LINK_RULES[item.actionType];
	if (!item.actionType) out.actionType = __("Choose a tap action");
	else if (rule && !rule.pattern.test(item.actionUrl.trim())) out.actionUrl = rule.message();

	const name = item.internalName.trim();
	if (name && others.some((other) => other.internalName.trim() === name)) {
		out.internalName = __("Another item already has this name");
	}
	return out;
}

export function useBanners() {
	const list = ref([]);
	const saved = ref(null); // the open banner as stored; null while the list is shown
	const draft = ref(null);
	const loading = ref(false);
	const loaded = ref(false);
	const loadError = ref("");
	const saving = ref(false);
	const uploading = ref(0); // uploads in progress; saving waits for them

	function open(id) {
		const banner = list.value.find((b) => b.id === id);
		saved.value = banner ? clone(banner) : null;
		draft.value = banner ? clone(banner) : null;
	}

	function close() {
		saved.value = null;
		draft.value = null;
	}

	async function load() {
		loading.value = true;
		loadError.value = "";
		const before = JSON.stringify(draft.value);
		try {
			const { message } = await frappe.call({ method: `${MODULE}.get_banners`, type: "GET" });
			list.value = (message || []).map(normalize);
			loaded.value = true;
			// Show the open banner's new version, unless it was edited while loading.
			if (draft.value && JSON.stringify(draft.value) === before) open(draft.value.id);
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
			loadError.value = __("Could not load banners from Supabase.");
			return false;
		} finally {
			loading.value = false;
		}
	}

	// Adds a draft banner and opens it. Resolves to the banner, or null when the server refused it.
	async function create(name, title) {
		try {
			const { message } = await frappe.call({
				method: `${MODULE}.create_banner`,
				type: "POST",
				args: { name, title },
			});
			list.value.push(normalize(message));
			open(message.id);
			return message;
		} catch (e) {
			// frappe.call has already shown the server's error.
			console.error(e);
			return null;
		}
	}

	const dirty = computed(() => !!draft.value && !same(draft.value, saved.value));
	const publishedCount = computed(() => draft.value?.items.filter((i) => i.published).length ?? 0);

	// Only changed values are checked, so an odd stored value does not block other edits.
	const errors = computed(() => {
		const d = draft.value;
		const s = saved.value;
		const out = { items: {} };
		if (!d) return out;
		const changed = (...fields) => fields.some((f) => !same(d[f], s[f]));
		if (!d.title.trim()) out.title = __("Title is required");
		if (changed("titles", "showTitle") && d.showTitle && !d.titles.en.trim()) {
			out.titles = __("Enter the English title, or turn off “Show display title in app”");
		}
		if (changed("interval") && !(d.interval >= 3 && d.interval <= 15)) {
			out.interval = __("Use 3 to 15 seconds");
		}
		if (changed("startsAt", "endsAt") && d.startsAt && d.endsAt && d.endsAt <= d.startsAt) {
			out.endsAt = __("The end must be after the start");
		}
		if (changed("published", "items") && d.published && !publishedCount.value) {
			out.published = __("Publish at least one item before publishing the banner");
		}
		const before = Object.fromEntries(s.items.map((item) => [item.id, item]));
		for (const item of d.items) {
			if (same(item, before[item.id])) continue;
			const found = itemErrors(
				item,
				d.items.filter((other) => other !== item)
			);
			if (Object.keys(found).length) out.items[item.id] = found;
		}
		return out;
	});
	const valid = computed(() => {
		const { items, ...fields } = errors.value;
		return !!draft.value && !Object.keys(fields).length && !Object.keys(items).length;
	});

	const canAddItem = computed(() => !!draft.value && draft.value.items.length < MAX_BANNER_ITEMS);

	function addItem() {
		if (!canAddItem.value) return;
		draft.value.items.push({
			id: newId(),
			internalName: "",
			published: false,
			showAds: false,
			actionType: "none",
			actionUrl: "",
			openIn: "webview",
			oldAction: "",
			localizations: allLocalizations(),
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

	// Resolves true when Supabase has the draft. Sends only the changed fields.
	async function save() {
		if (!valid.value || saving.value || loading.value || uploading.value) return false;
		saving.value = true;
		try {
			const { message } = await frappe.call({
				method: `${MODULE}.save_banner`,
				type: "POST",
				args: {
					name: saved.value.name,
					changes: changes(saved.value, draft.value),
					updated_at: saved.value.updatedAt,
				},
			});
			const banner = normalize(message);
			list.value = list.value.map((b) => (b.id === banner.id ? banner : b));
			open(banner.id);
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
		list,
		draft,
		saved,
		dirty,
		errors,
		valid,
		publishedCount,
		canAddItem,
		loading,
		loaded,
		loadError,
		saving,
		uploading,
		uploadImage,
		load,
		open,
		close,
		create,
		addItem,
		removeItem,
		moveItem,
		save,
		discard,
	};
}
