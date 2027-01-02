import { computed, ref } from "vue";
import { TITLE_LANGUAGES } from "./data";
import { ACTION_FIELDS, actionErrors } from "./itemAction";
import { uploadImage as sendImage } from "./uploadImage";
import { clone } from "./utils";

const MODULE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.shortcuts";

// Fields the form edits and the server saves, besides `items`.
const FIELDS = [
	"name",
	"title",
	"titles",
	"showTitle",
	"presentation",
	"displayStyle",
	"backgroundColor",
	"showBorder",
	"tileWidth",
	"tileHeight",
	"rowCount",
	"columnCount",
	"fontSize",
	"startDate",
	"endDate",
	"published",
];
const NUMBER_FIELDS = ["tileWidth", "tileHeight", "rowCount", "columnCount", "fontSize"];

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Every language needs a key for its input, even when Supabase has none.
function normalize(shortcut) {
	const { titles } = shortcut;
	shortcut.titles = {
		...titles,
		...Object.fromEntries(TITLE_LANGUAGES.map(({ code }) => [code, titles[code] ?? ""])),
	};
	for (const item of shortcut.items) {
		const stored = item.localizations;
		item.localizations = Object.fromEntries(
			TITLE_LANGUAGES.map(({ code }) => [
				code,
				{ label: stored[code]?.label ?? "", image_url: stored[code]?.image_url ?? "" },
			])
		);
	}
	return shortcut;
}

// Only what changed since the last load/save; items carry only their changed languages and action fields.
export function changes(saved, draft) {
	const out = {};
	for (const field of FIELDS) {
		if (!same(draft[field], saved[field])) out[field] = draft[field];
	}
	const items = draft.items
		.map((item, i) => {
			const old = saved.items[i];
			const change = { id: item.id };
			const localizations = Object.entries(item.localizations).filter(
				([code, loc]) => !same(loc, old.localizations[code])
			);
			if (localizations.length) change.localizations = Object.fromEntries(localizations);
			for (const field of ACTION_FIELDS) {
				if (!same(item[field], old[field])) change[field] = item[field];
			}
			return change;
		})
		.filter((change) => Object.keys(change).length > 1);
	if (items.length) out.items = items;
	return out;
}

export function useShortcuts() {
	const list = ref([]);
	const options = ref({});
	const defaultFontSize = ref(13);
	const saved = ref(null); // the open shortcut as stored; null while the list is shown
	const draft = ref(null);
	const loading = ref(false);
	const loaded = ref(false);
	const loadError = ref("");
	const saving = ref(false);
	const uploading = ref(0); // uploads in progress; saving waits for them

	function open(id) {
		const shortcut = list.value.find((s) => s.id === id);
		saved.value = shortcut ? clone(shortcut) : null;
		draft.value = shortcut ? clone(shortcut) : null;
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
			const { message } = await frappe.call({ method: `${MODULE}.get_shortcuts` });
			list.value = message.shortcuts.map(normalize);
			options.value = message.options;
			defaultFontSize.value = message.defaultFontSize;
			loaded.value = true;
			// Show the open shortcut's new version, unless it was edited while loading.
			if (draft.value && JSON.stringify(draft.value) === before) open(draft.value.id);
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
			loadError.value = __("Could not load shortcuts from Supabase.");
			return false;
		} finally {
			loading.value = false;
		}
	}

	const dirty = computed(() => !!draft.value && !same(draft.value, saved.value));

	// Only changed values are checked, so an odd stored value does not block other edits.
	const errors = computed(() => {
		const d = draft.value;
		const s = saved.value;
		const out = { items: {} };
		if (!d) return out;
		const name = d.name.trim();
		if (!name) out.name = __("Name is required");
		else if (list.value.some((other) => other.id !== d.id && other.name === name)) {
			out.name = __("Another shortcut already has this name");
		}
		if (!d.title.trim()) out.title = __("Title is required");
		for (const field of NUMBER_FIELDS) {
			if (!same(d[field], s[field]) && !(Number.isInteger(d[field]) && d[field] >= 1)) {
				out[field] = __("Use a whole number of 1 or more");
			}
		}
		const datesChanged = d.startDate !== s.startDate || d.endDate !== s.endDate;
		if (datesChanged && d.startDate && d.endDate && d.endDate < d.startDate) {
			out.endDate = __("End date is before start date");
		}
		d.items.forEach((item, i) => {
			const old = s.items[i];
			if (same(item, old)) return;
			const found = {};
			const { label, image_url } = item.localizations.en;
			if (!label.trim() && !image_url) found.en = __("Add an English text or icon");
			if (ACTION_FIELDS.some((field) => !same(item[field], old[field]))) {
				Object.assign(found, actionErrors(item));
			}
			if (Object.keys(found).length) out.items[item.id] = found;
		});
		return out;
	});
	const valid = computed(() => {
		const { items, ...fields } = errors.value;
		return !!draft.value && !Object.keys(fields).length && !Object.keys(items).length;
	});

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
				method: `${MODULE}.save_shortcut`,
				type: "POST",
				args: {
					id: saved.value.id,
					changes: changes(saved.value, draft.value),
					updated_at: saved.value.updatedAt,
				},
			});
			const shortcut = normalize(message);
			list.value = list.value.map((s) => (s.id === shortcut.id ? shortcut : s));
			open(shortcut.id);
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
		options,
		defaultFontSize,
		draft,
		saved,
		dirty,
		errors,
		valid,
		loading,
		loaded,
		loadError,
		saving,
		uploading,
		uploadImage,
		load,
		open,
		close,
		save,
		discard,
	};
}
