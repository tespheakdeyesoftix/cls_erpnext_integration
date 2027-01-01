<script setup>
import { computed, ref, watch } from "vue";
import AppIcon from "./components/AppIcon.vue";
import BannerForm from "./components/BannerForm.vue";
import CollectionCard from "./components/CollectionCard.vue";
import LayoutForm from "./components/LayoutForm.vue";
import ShortcutForm from "./components/ShortcutForm.vue";
import SectionNav from "./components/SectionNav.vue";
import { BANNER_STYLES, SECTIONS } from "./data";
import { byTitle, formatDateTime } from "./utils";
import { useBanners } from "./useBanners";
import { useLayout } from "./useLayout";
import { useSectionRoute } from "./useSectionRoute";
import { useShortcuts } from "./useShortcuts";

const props = defineProps({
	// Frappe page object (optional) so the desk title follows the active section.
	page: { type: Object, default: null },
});

const PANEL_ID = "dmh-section-panel";

const { activeId, select: selectSection } = useSectionRoute(SECTIONS);
const lastRefreshed = ref(new Date());
const refreshing = ref(false);
const banners = useBanners();
const layout = useLayout();
const shortcuts = useShortcuts();
// The Supabase store behind each section, by section id.
const STORES = { banners, layouts: layout, shortcuts };

const section = computed(() => SECTIONS.find((s) => s.id === activeId.value));
const isForm = computed(() => section.value.variant === "form");
const store = computed(() => STORES[activeId.value]);
// True while a form is on screen, so there is something to save.
const editing = computed(() => !!store.value.draft.value);
const bannerCards = computed(() =>
	banners.list.value.map((b) => ({
		id: b.id,
		title: b.title || b.name,
		key: b.name,
		status: b.published ? "Published" : "Draft",
		tags: [__(BANNER_STYLES.find((t) => t.value === b.style)?.label || b.style)],
		published: b.items.filter((i) => i.published).length,
		total: b.items.length,
		updatedAt: b.updatedAt,
	})).sort(byTitle)
);
const shortcutCards = computed(() =>
	shortcuts.list.value.map((s) => ({
		id: s.id,
		title: s.title || s.name,
		key: s.name,
		status: s.published ? "Published" : "Draft",
		tags: [
			__(shortcuts.options.value.presentation?.[s.presentation] || s.presentation || "—"),
			`${s.rowCount ?? "—"}×${s.columnCount ?? "—"}`,
		],
		published: s.items.filter((i) => i.published).length,
		total: s.items.length,
		updatedAt: s.updatedAt,
	})).sort(byTitle)
);
const cards = computed(() => (activeId.value === "banners" ? bannerCards.value : shortcutCards.value));

watch(
	section,
	(s) => props.page?.set_title?.(__(s.label)),
	{ immediate: true }
);

function notify(message, indicator = "green") {
	window.frappe?.show_alert?.({ message, indicator }, 3);
}

// Opening a section for the first time loads its data.
watch(
	store,
	async (active) => {
		if (active.loaded.value || active.loading.value) return;
		if (await active.load()) lastRefreshed.value = new Date();
	},
	{ immediate: true }
);

function confirmDiscard() {
	return new Promise((resolve) =>
		frappe.confirm(
			__("Your unsaved changes will be discarded. Continue?"),
			() => resolve(true),
			() => resolve(false)
		)
	);
}

async function refresh() {
	const active = store.value;
	if (refreshing.value || active.loading.value || active.saving.value) return;
	if (active.dirty.value && !(await confirmDiscard())) return;
	refreshing.value = true;
	try {
		if (!(await active.load())) return;
		lastRefreshed.value = new Date();
	} finally {
		refreshing.value = false;
	}
}

async function save() {
	const active = store.value;
	if (!active.valid.value) {
		notify(__("Fix the highlighted fields before saving"), "red");
		return;
	}
	// On failure frappe.call has already shown the server's message.
	if (await active.save()) notify(__("Saved {0}", [active.saved.value.title]));
}

// Back to the list of banners or shortcuts.
async function closeForm() {
	const active = store.value;
	// An upload that is still running would be lost too.
	if ((active.dirty.value || active.uploading.value) && !(await confirmDiscard())) return;
	active.close();
}

function newBanner() {
	const dialog = new frappe.ui.Dialog({
		title: __("New banner"),
		fields: [
			{ fieldname: "title", fieldtype: "Data", label: __("Title"), reqd: 1, length: 160 },
			{
				fieldname: "key",
				fieldtype: "Data",
				label: __("Key"),
				reqd: 1,
				length: 120,
				description: __(
					"The mobile app finds the banner by this key, and it cannot be changed later. Use lowercase letters and digits, with dots between words, such as home.promotions."
				),
			},
		],
		primary_action_label: __("Create draft"),
		primary_action: async ({ title, key }) => {
			dialog.disable_primary_action();
			const created = await banners.create(key, title);
			dialog.enable_primary_action();
			// On failure the server's message is shown and the dialog keeps what was typed.
			if (!created) return;
			dialog.hide();
			// Lets a layout block choose it without reloading the Layouts tab.
			layout.references.value.banners?.push({ name: created.name, label: created.title });
		},
	});
	dialog.show();
}
</script>

<template>
	<div class="dsku-mobile-home-set-page">
		<SectionNav :sections="SECTIONS" :active="activeId" :panel-id="PANEL_ID" :label="__('Mobile home settings')" @select="selectSection" />

		<div :id="PANEL_ID" class="dmh-main" role="tabpanel" :aria-labelledby="`dmh-tab-${activeId}`">
			<div class="dmh-toolbar" :class="{ 'is-sticky': isForm || editing }">
				<span class="dmh-toolbar__stamp">
					{{ __("Last refreshed {0}", [formatDateTime(lastRefreshed)]) }}
				</span>
				<button type="button" class="dmh-btn dmh-btn--outline" :disabled="refreshing || store.saving.value" @click="refresh">
					<AppIcon name="refresh" :size="18" :class="{ 'dmh-spin': refreshing }" />
					{{ __("Refresh") }}
				</button>
				<button
					v-if="activeId === 'banners' && store.loaded.value && !editing"
					type="button"
					class="dmh-btn dmh-btn--primary"
					@click="newBanner"
				>
					<AppIcon name="add" :size="18" />
					{{ __("New banner") }}
				</button>
				<template v-if="editing">
					<span v-if="store.dirty.value" class="dmh-toolbar__dirty">{{ __("Unsaved changes") }}</span>
					<button
						v-if="store.dirty.value"
						type="button"
						class="dmh-btn dmh-btn--outline"
						:disabled="store.saving.value"
						@click="store.discard()"
					>
						{{ __("Discard") }}
					</button>
					<button
						type="button"
						class="dmh-btn dmh-btn--primary"
						:disabled="!store.dirty.value || store.saving.value || store.loading.value || store.uploading.value > 0"
						@click="save"
					>
						<AppIcon name="save" :size="18" />
						{{ store.saving.value ? __("Saving…") : __("Save") }}
					</button>
				</template>
			</div>

			<div v-if="!store.loaded.value" class="dmh-empty">
				<AppIcon :name="section.icon" :size="36" />
				<p v-if="store.loading.value || !store.loadError.value">{{ __("Loading…") }}</p>
				<template v-else>
					<p>{{ store.loadError.value }}</p>
					<button type="button" class="dmh-btn dmh-btn--outline" @click="refresh">
						{{ __("Try again") }}
					</button>
				</template>
			</div>

			<LayoutForm v-else-if="activeId === 'layouts'" :store="layout" @notify="notify" />

			<BannerForm
				v-else-if="editing && activeId === 'banners'"
				:key="banners.saved.value.id"
				:store="banners"
				@back="closeForm"
			/>

			<ShortcutForm v-else-if="editing" :key="shortcuts.saved.value.id" :store="shortcuts" @back="closeForm" />

			<div v-else-if="cards.length" class="dmh-grid">
				<CollectionCard
					v-for="item in cards"
					:key="item.id"
					:item="item"
					:icon="section.icon"
					:can-duplicate="false"
					@open="store.open(item.id)"
				/>
			</div>

			<div v-else class="dmh-empty">
				<AppIcon :name="section.icon" :size="36" />
				<p>{{ __("No {0} yet", [__(section.label).toLowerCase()]) }}</p>
			</div>
		</div>
	</div>
</template>

<style>
.dsku-mobile-home-set-page {
	--dmh-primary: #17654f;
	--dmh-primary-hover: #12543f;
	--dmh-primary-soft: #e6f2ed;
	--dmh-text: #1f2328;
	--dmh-muted: #6b7280;
	--dmh-border: #e5e7eb;

	display: grid;
	grid-template-columns: minmax(0, 1fr);
	align-items: start;
	gap: 14px;
	max-width: 1440px;
	margin: 0 auto;
	padding: 12px 24px 40px;
	color: var(--dmh-text);
	font-size: 14px;
}

.dsku-mobile-home-set-page *,
.dsku-mobile-home-set-page *::before,
.dsku-mobile-home-set-page *::after {
	box-sizing: border-box;
}

.dmh-main {
	display: grid;
	gap: 14px;
	min-width: 0;
}

.dmh-toolbar {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	justify-content: flex-end;
	gap: 10px;
}

/* Forms: Save stays in view, just below the desk page header. */
.dmh-toolbar.is-sticky {
	position: sticky;
	top: var(--page-head-height, 48px);
	z-index: 5; /* below .page-head (6) */
	padding: 10px 0;
	background: var(--bg-color, #fff);
	border-bottom: 1px solid var(--dmh-border);
}

.dmh-toolbar__stamp {
	margin-right: 2px;
	font-size: 12px;
	color: #4b5563;
}

.dmh-btn {
	display: inline-flex;
	align-items: center;
	gap: 10px;
	height: 36px;
	padding: 0 16px;
	font-size: 13.5px;
	font-weight: 600;
	letter-spacing: 0.08em;
	text-transform: uppercase;
	border-radius: 6px;
	cursor: pointer;
	transition: background-color 0.15s ease, border-color 0.15s ease;
}

.dmh-btn:focus-visible {
	outline: 2px solid var(--dmh-primary);
	outline-offset: 2px;
}

.dmh-btn--outline:disabled {
	cursor: progress;
}

.dmh-btn--outline {
	color: #1f2937;
	background: #fff;
	border: 1px solid #4b5563;
}

.dmh-btn--outline:hover:not(:disabled) {
	background: #f5f6f7;
}

.dmh-btn--primary {
	color: #fff;
	background: var(--dmh-primary);
	border: 1px solid var(--dmh-primary);
	box-shadow: 0 2px 4px rgba(23, 101, 79, 0.25);
}

.dmh-btn--primary:hover:not(:disabled) {
	background: var(--dmh-primary-hover);
}

.dmh-btn--primary:disabled {
	cursor: not-allowed;
	opacity: 0.5;
	box-shadow: none;
}

.dmh-toolbar__dirty {
	display: inline-flex;
	align-items: center;
	gap: 6px;
	font-size: 12px;
	font-weight: 500;
	color: #b45309;
}

.dmh-toolbar__dirty::before {
	width: 7px;
	height: 7px;
	content: "";
	background: #f59e0b;
	border-radius: 50%;
}

.dmh-grid {
	display: grid;
	grid-template-columns: repeat(3, minmax(0, 1fr));
	gap: 24px;
}

.dmh-empty {
	display: grid;
	justify-items: center;
	gap: 8px;
	padding: 64px 16px;
	color: var(--dmh-muted);
	background: #fff;
	border: 1px dashed var(--dmh-border);
	border-radius: 6px;
}

.dmh-empty p {
	margin: 0;
}

.dmh-spin {
	animation: dmh-spin 0.8s linear infinite;
}

@keyframes dmh-spin {
	to {
		transform: rotate(360deg);
	}
}

@media (max-width: 1280px) {
	.dmh-grid {
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}
}

@media (max-width: 900px) {
	.dsku-mobile-home-set-page {
		padding: 8px 12px 32px;
	}
}

@media (max-width: 640px) {
	.dmh-grid {
		grid-template-columns: minmax(0, 1fr);
		gap: 16px;
	}

	.dmh-toolbar__stamp {
		flex-basis: 100%;
		text-align: right;
	}
}
</style>
