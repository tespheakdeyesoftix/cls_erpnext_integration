<script setup>
import { computed, ref } from "vue";
import AppIcon from "./AppIcon.vue";
import LayoutAssignments from "./LayoutAssignments.vue";
import LayoutBlock from "./LayoutBlock.vue";
import LayoutHero from "./LayoutHero.vue";
import LayoutPreview from "./LayoutPreview.vue";
import SectionNav from "./SectionNav.vue";
import { formatDateTime } from "../utils";

// `store` is the object returned by useLayout(). The form edits store.draft in place;
// it is only rendered once the layout has loaded, so draft and saved are never null here.
const props = defineProps({
	store: { type: Object, required: true },
});
const emit = defineEmits(["notify"]);

const PANEL_ID = "dmh-layout-panel";
const TABS = [
	{ id: "blocks", label: "Blocks", description: "What the home screen shows", icon: "layout" },
	{ id: "assignments", label: "Assignments", description: "Who sees which layout", icon: "team" },
];
const tab = ref("blocks");

const draft = computed(() => props.store.draft.value);
const saved = computed(() => props.store.saved.value);
const errors = computed(() => props.store.errors.value);
const blockTypes = computed(() => props.store.blockTypes.value);
const references = computed(() => props.store.references.value);
const hero = computed(() => props.store.hero.value);
const bodyBlocks = computed(() => props.store.bodyBlocks.value);
const maxBodyBlocks = computed(() => props.store.maxBodyBlocks.value);
const newType = ref(Object.keys(blockTypes.value)[0]);

const publishHint = computed(() => {
	if (props.store.dirty.value) return __("Save your changes before publishing");
	return props.store.hasUnpublished.value ? "" : __("The saved layout is already published");
});

function confirmRemove(block) {
	const type = blockTypes.value[block.type];
	frappe.confirm(__("Remove block “{0}”?", [type ? __(type.label) : frappe.utils.escape_html(block.type)]), () =>
		props.store.removeBlock(block.id)
	);
}

function confirmPublish() {
	frappe.confirm(__("Publish this layout? It replaces the home screen layout in the mobile app."), async () => {
		if (await props.store.publish()) emit("notify", __("Layout published"));
	});
}
</script>

<template>
	<div class="dmh-layout">
		<SectionNav :sections="TABS" :active="tab" :panel-id="PANEL_ID" :label="__('Layout settings')" @select="tab = $event" />

		<div :id="PANEL_ID" role="tabpanel" :aria-labelledby="`dmh-tab-${tab}`">
			<LayoutAssignments v-if="tab === 'assignments'" :store="store.assignments" @changed="emit('notify', $event)" />

			<div v-else class="dmh-form dmh-form--layout">
				<div class="dmh-form__main">
					<section class="dmh-panel">
						<header class="dmh-panel__head">
							<div class="dmh-panel__heading">
								<span class="dmh-card__tile"><AppIcon name="layout" :size="22" /></span>
								<div>
									<h3>{{ saved.title || saved.key }}</h3>
									<p>
										{{ __("Last saved {0}", [formatDateTime(saved.updatedAt)]) }} ·
										{{ __("Version {0} published {1}", [saved.publishedVersion ?? "—", formatDateTime(saved.publishedAt)]) }}
									</p>
								</div>
							</div>
							<div class="dmh-layout__publish">
								<span class="dmh-status" :class="store.hasUnpublished.value ? 'dmh-status--draft' : 'dmh-status--published'">
									{{ store.hasUnpublished.value ? __("Unpublished changes") : __("Published") }}
								</span>
								<button
									type="button"
									class="dmh-btn dmh-btn--outline dmh-btn--sm"
									:disabled="!!publishHint || store.saving.value || store.loading.value"
									:title="publishHint"
									@click="confirmPublish"
								>
									<AppIcon name="upload" :size="16" />
									{{ __("Publish") }}
								</button>
							</div>
						</header>

						<div class="dmh-fields">
							<label class="dmh-field">
								<span class="dmh-field__label">{{ __("Name") }} <em>*</em></span>
								<input v-model="draft.title" class="dmh-input" :class="{ 'is-invalid': errors.title }" type="text" />
								<span v-if="errors.title" class="dmh-field__error">{{ errors.title }}</span>
							</label>
							<label class="dmh-field">
								<span class="dmh-field__label">{{ __("Key") }}</span>
								<input :value="draft.key" class="dmh-input dmh-input--mono" type="text" readonly />
								<span class="dmh-field__help">{{ __("Used by the mobile app. Cannot be changed.") }}</span>
							</label>
						</div>
					</section>

					<LayoutHero
						v-if="hero"
						:block="hero"
						:banners="references.banners || []"
						:styles="store.heroStyles.value"
						:error="errors.blocks[hero.id]?.banner_name"
					/>

					<section class="dmh-panel">
						<header class="dmh-panel__head">
							<div>
								<h3>{{ __("Blocks") }}</h3>
								<p>{{ __("{0}/{1} body blocks · in this order", [bodyBlocks.length, maxBodyBlocks]) }}</p>
							</div>
							<div class="dmh-layout__add">
								<select v-model="newType" class="dmh-input" :aria-label="__('Block type')">
									<option v-for="(type, key) in blockTypes" :key="key" :value="key">{{ __(type.label) }}</option>
								</select>
								<button
									type="button"
									class="dmh-btn dmh-btn--outline dmh-btn--sm"
									:disabled="bodyBlocks.length >= maxBodyBlocks"
									@click="store.addBlock(newType)"
								>
									<AppIcon name="add" :size="16" />
									{{ __("Add block") }}
								</button>
							</div>
						</header>

						<p v-if="!bodyBlocks.length" class="dmh-items-empty">
							{{ __("No blocks yet. Add one to show it in the app.") }}
						</p>

						<ol v-else class="dmh-items">
							<LayoutBlock
								v-for="(block, index) in bodyBlocks"
								:key="block.id"
								:block="block"
								:index="index"
								:count="bodyBlocks.length"
								:definition="blockTypes[block.type]"
								:references="references"
								:errors="errors.blocks[block.id] || {}"
								@move="store.moveBlock(block.id, $event)"
								@remove="confirmRemove(block)"
							/>
						</ol>
					</section>
				</div>

				<aside class="dmh-form__preview">
					<LayoutPreview :layout="draft" :block-types="blockTypes" />
				</aside>
			</div>
		</div>
	</div>
</template>

<style>
.dmh-layout {
	display: grid;
	gap: 14px;
	min-width: 0;
}

/* Two classes: these override BannerForm.vue's .dmh-form rules. */
.dmh-form.dmh-form--layout {
	grid-template-columns: minmax(0, 1fr) 360px;
}

/* A long layout scrolls inside the preview, so it stays in view beside the blocks. */
.dmh-form--layout .dmh-form__preview {
	max-height: calc(100vh - var(--page-head-height, 48px) - 57px - 28px);
	overflow-y: auto;
}

.dmh-layout__publish,
.dmh-layout__add {
	display: flex;
	flex-shrink: 0;
	align-items: center;
	gap: 10px;
}

.dmh-layout__publish .dmh-btn:disabled,
.dmh-layout__add .dmh-btn:disabled {
	cursor: not-allowed;
	opacity: 0.5;
}

.dmh-layout__add .dmh-input {
	width: 150px;
	height: 32px;
}

.dmh-layout__add .dmh-btn {
	white-space: nowrap;
}

@media (max-width: 1200px) {
	.dmh-form.dmh-form--layout {
		grid-template-columns: minmax(0, 1fr);
	}

	/* Below the form: it is too long to come first. */
	.dmh-form--layout .dmh-form__preview {
		order: 0;
		width: min(100%, 360px);
		max-height: none;
	}
}

@media (max-width: 720px) {
	.dmh-form--layout .dmh-panel__head {
		flex-wrap: wrap;
	}
}
</style>
