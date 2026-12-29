<script setup>
import { computed, reactive, ref } from "vue";
import AppIcon from "./AppIcon.vue";
import { ASPECT_RATIOS, LINK_TYPES, TITLE_LANGUAGES } from "../data";
import { imageStyle } from "../utils";

// `item` belongs to the store's draft and is edited in place, like the rest of the form.
const props = defineProps({
	item: { type: Object, required: true },
	index: { type: Number, required: true },
	count: { type: Number, required: true },
	aspect: { type: String, required: true },
	color: { type: String, required: true },
	errors: { type: Object, required: true },
	upload: { type: Function, required: true },
});
const emit = defineEmits(["move", "remove"]);

const LINK_PLACEHOLDERS = {
	Deeplink: "e.g. dsku://businesses",
	Category: "e.g. new-arrivals",
	Brand: "e.g. brand-slug",
	Product: "e.g. SKU-10234",
	Collection: "e.g. year-end-sale",
	URL: "https://",
};
const IMAGES = [
	{ key: "image_url", label: "Main image" },
	{ key: "wide_image_url", label: "Wide image" },
];
const FOCAL_AXES = [
	{ key: "focal_x", label: "Horizontal" },
	{ key: "focal_y", label: "Vertical" },
];

// Collapsed by default to keep the list short; an item that was just added opens for editing.
const open = ref(props.item.id.startsWith("bni-new-"));
const bodyId = computed(() => `dmh-item-${props.item.id}`);
const hasErrors = computed(() => Object.keys(props.errors).length > 0);

const lang = ref("en");
const loc = computed(() => props.item.localizations[lang.value]);
const name = computed(
	() => props.item.internalName || props.item.localizations.en.title || __("Untitled")
);
const ratio = computed(() => ASPECT_RATIOS.find((a) => a.value === props.aspect)?.ratio || "16 / 9");

// Keyed by language and image, so an upload stays with the tab it was started from.
const uploads = reactive({});
const uploadState = (key) => uploads[`${lang.value}.${key}`] || {};

async function onFile(event, key) {
	const input = event.target;
	const file = input.files[0];
	input.value = ""; // lets the same file be chosen again
	if (!file) return;
	const code = lang.value;
	const id = `${code}.${key}`;
	uploads[id] = { busy: true };
	try {
		const url = await props.upload(file);
		props.item.localizations[code][key] = url;
		uploads[id] = {};
	} catch (e) {
		uploads[id] = { error: e.message };
	}
}

function onLinkTypeChange() {
	if (props.item.linkType === "None") props.item.linkTarget = "";
}
</script>

<template>
	<li class="dmh-item" :class="{ 'is-unpublished': !item.published, 'is-open': open, 'has-errors': hasErrors }">
		<div class="dmh-item__bar">
			<button type="button" class="dmh-item__toggle" :aria-expanded="open" :aria-controls="bodyId" @click="open = !open">
				<AppIcon name="expand" :size="20" class="dmh-item__chevron" />
				<span class="dmh-item__index">{{ index + 1 }}</span>
				<span
					class="dmh-item__thumb"
					:style="imageStyle(item.localizations.en.image_url, item.localizations.en, color)"
				></span>
				<strong class="dmh-item__name">{{ name }}</strong>
				<span v-if="hasErrors" class="dmh-status dmh-status--error">{{ __("Needs attention") }}</span>
				<span v-if="!item.published" class="dmh-status dmh-status--draft">{{ __("Draft") }}</span>
			</button>
			<div class="dmh-item__actions">
				<button type="button" class="dmh-icon-btn" :disabled="index === 0" :aria-label="__('Move up')" :title="__('Move up')" @click="emit('move', -1)">
					<AppIcon name="arrowUp" :size="18" />
				</button>
				<button type="button" class="dmh-icon-btn" :disabled="index === count - 1" :aria-label="__('Move down')" :title="__('Move down')" @click="emit('move', 1)">
					<AppIcon name="arrowDown" :size="18" />
				</button>
				<button type="button" class="dmh-icon-btn is-danger" :aria-label="__('Remove')" :title="__('Remove')" @click="emit('remove')">
					<AppIcon name="delete" :size="18" />
				</button>
			</div>
		</div>

		<div v-show="open" :id="bodyId" class="dmh-item__body">
			<div class="dmh-tabs" role="group" :aria-label="__('Language')">
				<button
					v-for="l in TITLE_LANGUAGES"
					:key="l.code"
					type="button"
					:aria-pressed="lang === l.code"
					:class="{ 'is-active': lang === l.code, 'has-error': l.code === 'en' && errors.title }"
					@click="lang = l.code"
				>
					{{ __(l.label) }}<template v-if="l.code === 'en'"> *</template>
				</button>
			</div>

			<div
				class="dmh-item__image"
				:style="[imageStyle(loc.image_url, loc, color), { aspectRatio: ratio, width: `min(100%, calc(320px * ${ratio}))` }]"
			>
				<AppIcon v-if="!loc.image_url" name="image" :size="40" />
			</div>
			<div v-if="loc.wide_image_url" class="dmh-item__wide">
				<span class="dmh-field__help">{{ __("Wide image") }}</span>
				<img :src="loc.wide_image_url" alt="" />
			</div>

			<div class="dmh-item__uploads">
				<div v-for="image in IMAGES" :key="image.key" class="dmh-item__upload">
					<label class="dmh-btn dmh-btn--outline dmh-btn--sm dmh-upload" :class="{ 'is-busy': uploadState(image.key).busy }">
						<AppIcon name="upload" :size="16" />
						{{ uploadState(image.key).busy ? __("Uploading…") : __("Upload {0}", [__(image.label).toLowerCase()]) }}
						<input
							type="file"
							accept="image/jpeg,image/png,image/webp,image/gif,image/avif"
							:disabled="uploadState(image.key).busy"
							@change="onFile($event, image.key)"
						/>
					</label>
					<button
						v-if="loc[image.key]"
						type="button"
						class="dmh-icon-btn is-danger"
						:disabled="uploadState(image.key).busy"
						:aria-label="__('Remove {0}', [__(image.label).toLowerCase()])"
						:title="__('Remove {0}', [__(image.label).toLowerCase()])"
						@click="loc[image.key] = ''"
					>
						<AppIcon name="delete" :size="16" />
					</button>
					<span v-if="uploadState(image.key).error" class="dmh-field__error" role="alert">{{ uploadState(image.key).error }}</span>
				</div>
			</div>

			<div class="dmh-fields" :lang="lang">
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Title") }}</span>
					<input v-model="loc.title" class="dmh-input" :class="{ 'is-invalid': lang === 'en' && errors.title }" type="text" />
					<span v-if="lang === 'en' && errors.title" class="dmh-field__error">{{ errors.title }}</span>
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Call-to-action label") }}</span>
					<input v-model="loc.cta_label" class="dmh-input" type="text" />
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Subtitle") }}</span>
					<textarea v-model="loc.subtitle" class="dmh-input dmh-input--area" rows="2"></textarea>
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Accessibility text (optional)") }}</span>
					<textarea v-model="loc.accessibility_text" class="dmh-input dmh-input--area" rows="2"></textarea>
				</label>
				<label v-for="axis in FOCAL_AXES" :key="axis.key" class="dmh-field">
					<span class="dmh-field__label dmh-range__label">
						{{ __("Focal point") }}: {{ __(axis.label) }}
						<output>{{ Math.round(loc[axis.key] * 100) }}%</output>
					</span>
					<input v-model.number="loc[axis.key]" class="dmh-range" type="range" min="0" max="1" step="0.01" />
				</label>
			</div>

			<div class="dmh-fields dmh-item__shared">
				<label class="dmh-field dmh-field--full">
					<span class="dmh-field__label">{{ __("Internal name (optional)") }}</span>
					<input v-model="item.internalName" class="dmh-input" type="text" />
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Tap action") }}</span>
					<select v-model="item.linkType" class="dmh-input" @change="onLinkTypeChange">
						<option v-for="t in LINK_TYPES" :key="t" :value="t">{{ __(t) }}</option>
					</select>
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Link target") }}</span>
					<input
						v-model="item.linkTarget"
						class="dmh-input"
						:class="{ 'is-invalid': errors.linkTarget }"
						type="text"
						:disabled="item.linkType === 'None'"
						:placeholder="LINK_PLACEHOLDERS[item.linkType] || ''"
					/>
					<span v-if="errors.linkTarget" class="dmh-field__error">{{ errors.linkTarget }}</span>
				</label>
				<div class="dmh-field">
					<button type="button" role="switch" class="dmh-switch" :aria-checked="item.showTitle" @click="item.showTitle = !item.showTitle">
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __("Show banner title in app") }}
					</button>
					<span class="dmh-field__help">{{ __("Turn this off to keep the title for administration while hiding it from customers.") }}</span>
				</div>
				<div class="dmh-field">
					<button type="button" role="switch" class="dmh-switch" :aria-checked="item.published" @click="item.published = !item.published">
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __("Publish this item") }}
					</button>
				</div>
			</div>
		</div>
	</li>
</template>

<style>
.dmh-item__toggle {
	display: flex;
	flex: 1;
	align-items: center;
	gap: 8px;
	min-width: 0;
	padding: 5px 4px 5px 8px;
	color: var(--dmh-text);
	text-align: left;
	background: transparent;
	border: 0;
	cursor: pointer;
}

.dmh-item__toggle:focus-visible {
	outline: 2px solid var(--dmh-primary);
	outline-offset: -2px;
}

.dmh-item__chevron {
	color: var(--dmh-muted);
	transform: rotate(-90deg);
	transition: transform 0.15s ease;
}

.dmh-item.is-open .dmh-item__chevron {
	transform: none;
}

.dmh-item__thumb {
	flex-shrink: 0;
	width: 44px;
	height: 26px;
	background-size: cover;
	border-radius: 4px;
}

.dmh-item.is-unpublished .dmh-item__thumb {
	opacity: 0.5;
}

.dmh-item.has-errors {
	border-color: #c0392b;
}

.dmh-item__toggle .dmh-status {
	height: 20px;
	margin-top: 0;
	padding: 0 7px;
	font-size: 11px;
}

.dmh-status--error {
	color: #c0392b;
	background: #fdecea;
}

.dmh-item__body {
	display: grid;
	gap: 16px;
	padding: 16px 18px 20px;
}

.dmh-tabs {
	display: flex;
	gap: 4px;
	border-bottom: 1px solid var(--dmh-border);
}

.dmh-tabs button {
	margin-bottom: -1px;
	padding: 8px 14px;
	font-size: 13px;
	font-weight: 500;
	color: var(--dmh-muted);
	background: transparent;
	border: 0;
	border-bottom: 2px solid transparent;
	cursor: pointer;
}

.dmh-tabs button.is-active {
	color: var(--dmh-primary);
	border-bottom-color: var(--dmh-primary);
}

.dmh-tabs button.has-error {
	color: #c0392b;
}

.dmh-tabs button:focus-visible {
	outline: 2px solid var(--dmh-primary);
	outline-offset: -2px;
}

.dmh-item__image {
	display: flex;
	align-items: center;
	justify-content: center;
	color: rgba(255, 255, 255, 0.9);
	background-size: cover;
	border-radius: 6px;
}

.dmh-item.is-unpublished .dmh-item__image {
	opacity: 0.5;
}

.dmh-item__wide {
	display: grid;
	justify-items: start;
	gap: 5px;
}

.dmh-item__wide img {
	max-width: 100%;
	max-height: 160px;
	border-radius: 6px;
}

.dmh-item__uploads {
	display: flex;
	flex-wrap: wrap;
	gap: 8px 16px;
}

.dmh-item__upload {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 6px;
}

.dmh-upload {
	position: relative;
	margin: 0;
}

.dmh-upload input {
	position: absolute;
	width: 1px;
	height: 1px;
	overflow: hidden;
	opacity: 0;
}

.dmh-upload:focus-within {
	outline: 2px solid var(--dmh-primary);
	outline-offset: 2px;
}

.dmh-upload.is-busy {
	cursor: progress;
	opacity: 0.6;
}

/* Two classes: BannerForm.vue's .dmh-input loads later. */
.dmh-input.dmh-input--area {
	height: auto;
	min-height: 60px;
	padding: 8px 10px;
	resize: vertical;
}

.dmh-range__label {
	display: flex;
	gap: 6px;
}

.dmh-range__label output {
	margin-left: auto;
	color: var(--dmh-muted);
}

.dmh-range {
	width: 100%;
	accent-color: var(--dmh-primary);
}

.dmh-item__shared {
	padding-top: 16px;
	border-top: 1px solid var(--dmh-border);
}
</style>
