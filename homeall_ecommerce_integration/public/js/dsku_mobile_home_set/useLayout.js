import { computed, ref } from "vue";
import { TITLE_LANGUAGES } from "./data";
import { useLayoutAssignments } from "./useLayoutAssignments";
import { clone } from "./utils";

const MODULE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.layouts";

let seq = 0;
const newId = () => `blk-new-${Date.now()}-${++seq}`;

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Every language needs a key for its input, even when Supabase has none.
const allTitles = (titles) => ({
	...titles,
	...Object.fromEntries(TITLE_LANGUAGES.map(({ code }) => [code, titles[code] ?? ""])),
});

function normalize(layout) {
	for (const block of layout.blocks) block.titles = allTitles(block.titles);
	return layout;
}

const changedKeys = (now, old) =>
	Object.fromEntries(Object.entries(now).filter(([key, value]) => !same(value, old[key])));

// Only what changed since the last load/save. When blocks changed, the list is sent in display
// order (that also tells the server about moves and removals), and an unchanged block is just {id}.
export function changes(saved, draft) {
	const out = {};
	if (draft.title !== saved.title) out.title = draft.title;
	if (!same(draft.blocks, saved.blocks)) {
		const before = Object.fromEntries(saved.blocks.map((block) => [block.id, block]));
		out.blocks = draft.blocks.map((block) => {
			const old = before[block.id];
			const change = { id: block.id };
			if (!old) change.type = block.type;
			if (block.enabled !== old?.enabled) change.enabled = block.enabled;
			if (block.showTitle !== old?.showTitle) change.showTitle = block.showTitle;
			const titles = changedKeys(block.titles, old?.titles || allTitles({}));
			if (Object.keys(titles).length) change.titles = titles;
			const settings = changedKeys(block.settings, old?.settings || {});
			if (Object.keys(settings).length) change.settings = settings;
			return change;
		});
	}
	return out;
}

export function useLayout() {
	const saved = ref(null);
	const draft = ref(null);
	const blockTypes = ref({});
	const references = ref({}); // {table: [{name, label}]}: what a block can point to
	const heroStyles = ref({}); // {layout_template: label}: the banner sets that work as the hero
	const maxBodyBlocks = ref(0);
	const assignments = useLayoutAssignments();
	const loading = ref(false);
	const loaded = ref(false);
	const loadError = ref("");
	const saving = ref(false); // saving or publishing
	const uploading = ref(0); // blocks have no uploads; the page toolbar reads this from every store

	function show(layout) {
		saved.value = normalize(layout);
		draft.value = clone(saved.value);
	}

	async function load() {
		loading.value = true;
		loadError.value = "";
		try {
			const { message } = await frappe.call({ method: `${MODULE}.get_layout`, type: "GET" });
			blockTypes.value = message.blockTypes;
			references.value = message.references;
			heroStyles.value = message.heroStyles;
			maxBodyBlocks.value = message.maxBodyBlocks;
			show(message.layout);
			loaded.value = true;
			// The Assignments tab loads when it is first opened; after that Refresh covers it too.
			if (assignments.loaded.value) return await assignments.load();
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
			loadError.value = __("Could not load the layout from Supabase.");
			return false;
		} finally {
			loading.value = false;
		}
	}

	const dirty = computed(() => !!draft.value && !same(draft.value, saved.value));
	const hasUnpublished = computed(() => !!saved.value?.hasUnpublished);

	// Only changed values are checked, so an odd stored value does not block other edits.
	function blockErrors(block, old) {
		const out = {};
		for (const [key, field] of Object.entries(blockTypes.value[block.type]?.settings || {})) {
			const value = block.settings[key];
			if (old && same(value, old.settings[key])) continue;
			if (field.kind === "number" && !(Number.isInteger(value) && value >= 1)) {
				out[key] = __("Use a whole number of 1 or more");
			}
			if (field.kind === "reference" && !value) out[key] = __("{0} is required", [__(field.label)]);
		}
		return out;
	}
	const errors = computed(() => {
		const out = { title: null, blocks: {} };
		if (!draft.value) return out;
		if (!draft.value.title.trim()) out.title = __("Name is required");
		const before = Object.fromEntries(saved.value.blocks.map((block) => [block.id, block]));
		for (const block of draft.value.blocks) out.blocks[block.id] = blockErrors(block, before[block.id]);
		return out;
	});
	const valid = computed(
		() =>
			!!draft.value &&
			!errors.value.title &&
			Object.values(errors.value.blocks).every((e) => !Object.keys(e).length)
	);

	// The hero is a banner that is fixed in first place; the other blocks are the body.
	const hero = computed(() => draft.value?.blocks.find((b) => b.id === draft.value.heroId));
	const bodyBlocks = computed(() => (draft.value?.blocks || []).filter((b) => b !== hero.value));

	function addBlock(type) {
		if (bodyBlocks.value.length >= maxBodyBlocks.value) return;
		const { titles, show_title, settings } = blockTypes.value[type];
		const block = {
			id: newId(),
			type,
			enabled: true,
			titles: allTitles({}),
			settings: Object.fromEntries(
				Object.entries(settings).map(([key, field]) => [key, field.default ?? ""])
			),
		};
		if (titles) block.titles.en = __(blockTypes.value[type].label);
		if (show_title) block.showTitle = true;
		draft.value.blocks.push(block);
	}

	function removeBlock(id) {
		const { blocks } = draft.value;
		const index = blocks.findIndex((b) => b.id === id);
		if (index !== -1) blocks.splice(index, 1);
	}

	function moveBlock(id, delta) {
		const { blocks } = draft.value;
		const from = blocks.findIndex((b) => b.id === id);
		const to = from + delta;
		if (from === -1 || to < (hero.value ? 1 : 0) || to >= blocks.length) return;
		const [block] = blocks.splice(from, 1);
		blocks.splice(to, 0, block);
	}

	// Resolves true when Supabase has accepted the write.
	async function write(method, args) {
		saving.value = true;
		try {
			const { message } = await frappe.call({
				method: `${MODULE}.${method}`,
				type: "POST",
				args: { id: saved.value.id, updated_at: saved.value.updatedAt, ...args },
			});
			show(message);
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error; the draft is kept so no edit is lost.
			console.error(e);
			return false;
		} finally {
			saving.value = false;
		}
	}

	// Saves a draft; the app keeps showing the published blocks until publish().
	async function save() {
		if (!valid.value || saving.value || loading.value) return false;
		return write("save_layout", { changes: changes(saved.value, draft.value) });
	}

	async function publish() {
		if (dirty.value || !hasUnpublished.value || saving.value || loading.value) return false;
		return write("publish_layout");
	}

	function discard() {
		draft.value = clone(saved.value);
	}

	return {
		draft,
		saved,
		blockTypes,
		references,
		heroStyles,
		maxBodyBlocks,
		hero,
		bodyBlocks,
		assignments,
		dirty,
		hasUnpublished,
		errors,
		valid,
		loading,
		loaded,
		loadError,
		saving,
		uploading,
		load,
		addBlock,
		removeBlock,
		moveBlock,
		save,
		publish,
		discard,
	};
}
