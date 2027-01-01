<script setup>
import { computed, reactive, ref } from "vue";
import AppIcon from "./AppIcon.vue";
import BannerArtwork from "./BannerArtwork.vue";
import { ACTION_TYPES, OPEN_IN, TITLE_LANGUAGES } from "../data";

// `item` belongs to the store's draft and is edited in place, like the rest of the form.
const props = defineProps({
	item: { type: Object, required: true },
	index: { type: Number, required: true },
	count: { type: Number, required: true },
	// The banner's entry of BANNER_STYLES
	template: { type: Object, required: true },
	errors: { type: Object, required: true },
	upload: { type: Function, required: true },
});
const emit = defineEmits(["move", "remove"]);

const IMAGES = [
	{ key: "image_url", label: "Main image" },
	{ key: "wide_image_url", label: "Wide image" },
];
const LINK_PLACEHOLDERS = {
	deeplink: "dsku://products?collection=featured",
	web: "https://example.com/promotion",
};

// Collapsed by default to keep the list short; an item that was just added opens for editing.
const open = ref(props.item.id.startsWith("bni-new-"));
const bodyId = computed(() => `dmh-item-${props.item.id}`);
const hasErrors = computed(() => Object.keys(props.errors).length > 0);

const lang = ref("en");
const loc = computed(() => props.item.localizations[lang.value]);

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

// Pixel size of each main image that has loaded, by URL.
const sizes = reactive({});
const shapeWarning = computed(() => {
	const size = sizes[loc.value.image_url];
	const { width, height } = props.template;
	if (!size?.height || Math.abs(size.width / size.height / (width / height) - 1) <= 0.02) return "";
	return __("This image is {0} × {1}. This style needs the proportions {2} × {3}.", [
		size.width,
		size.height,
		width,
		height,
	]);
});

function onActionTypeChange() {
	if (props.item.actionType === "none") props.item.actionUrl = "";
}
</script>

<template>
	<li class="dmh-item" :class="{ 'is-unpublished': !item.published, 'is-open': open, 'has-errors': hasErrors }">
		<div class="dmh-item__bar">
			<button type="button" class="dmh-item__toggle" :aria-expanded="open" :aria-controls="bodyId" @click="open = !open">
				<AppIcon name="expand" :size="20" class="dmh-item__chevron" />
				<span class="dmh-item__index">{{ index + 1 }}</span>
				<span class="dmh-item__thumb">
					<img v-if="item.localizations.en.image_url" :src="item.localizations.en.image_url" alt="" />
					<AppIcon v-else name="image" :size="16" />
				</span>
				<strong class="dmh-item__name">{{ item.internalName || __("Untitled") }}</strong>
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
					:class="{ 'is-active': lang === l.code, 'has-error': errors[l.code] }"
					@click="lang = l.code"
				>
					{{ __(l.label) }}<template v-if="l.code === 'en'"> *</template>
				</button>
			</div>

			<div class="dmh-item__image" :style="{ '--template-width': template.width }">
				<BannerArtwork
					:template="template"
					:src="loc.image_url"
					:ads="item.showAds && !!loc.image_url"
					placeholder
					@size="sizes[loc.image_url] = $event"
				/>
				<span v-if="errors[lang]" class="dmh-field__error">{{ errors[lang] }}</span>
				<span v-else-if="shapeWarning" class="dmh-item__warning">{{ shapeWarning }}</span>
				<span v-else-if="lang !== 'en' && !loc.image_url" class="dmh-field__help">
					{{ __("Without an image, this language uses the English artwork.") }}
				</span>
			</div>
			<div v-if="loc.wide_image_url" class="dmh-item__wide">
				<span class="dmh-field__help">{{ __("Wide image, for tablets (600 or wider)") }}</span>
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

			<label class="dmh-field">
				<span class="dmh-field__label">{{ __("Accessibility text (optional)") }}</span>
				<textarea v-model="loc.accessibility_text" class="dmh-input dmh-input--area" rows="2" maxlength="300" :lang="lang"></textarea>
				<span class="dmh-field__help">{{ __("Read aloud by screen readers. Describe the offer in the image.") }}</span>
			</label>

			<div class="dmh-fields dmh-item__shared">
				<label class="dmh-field dmh-field--full">
					<span class="dmh-field__label">{{ __("Internal name (optional)") }}</span>
					<input
						v-model="item.internalName"
						class="dmh-input"
						:class="{ 'is-invalid': errors.internalName }"
						type="text"
						maxlength="160"
					/>
					<span v-if="errors.internalName" class="dmh-field__error">{{ errors.internalName }}</span>
				</label>
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Tap action") }}</span>
					<select
						v-model="item.actionType"
						class="dmh-input"
						:class="{ 'is-invalid': errors.actionType }"
						@change="onActionTypeChange"
					>
						<option v-if="!item.actionType" value="" disabled>{{ __("Choose…") }}</option>
						<option v-for="t in ACTION_TYPES" :key="t.value" :value="t.value">{{ __(t.label) }}</option>
					</select>
					<span v-if="!item.actionType" class="dmh-field__error">
						{{ __("The old action “{0}” is no longer supported. Choose a new one.", [item.oldAction]) }}
					</span>
				</label>
				<label v-if="item.actionType === 'web'" class="dmh-field">
					<span class="dmh-field__label">{{ __("Opens in") }}</span>
					<select v-model="item.openIn" class="dmh-input">
						<option v-for="o in OPEN_IN" :key="o.value" :value="o.value">{{ __(o.label) }}</option>
					</select>
				</label>
				<label v-if="LINK_PLACEHOLDERS[item.actionType]" class="dmh-field dmh-field--full">
					<span class="dmh-field__label">{{ __("Link") }} <em>*</em></span>
					<input
						v-model="item.actionUrl"
						class="dmh-input"
						:class="{ 'is-invalid': errors.actionUrl }"
						type="text"
						:placeholder="LINK_PLACEHOLDERS[item.actionType]"
					/>
					<span v-if="errors.actionUrl" class="dmh-field__error">{{ errors.actionUrl }}</span>
				</label>
				<div class="dmh-field dmh-field--full dmh-toggles">
					<button type="button" role="switch" class="dmh-switch" :aria-checked="item.published" @click="item.published = !item.published">
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __("Publish this item") }}
					</button>
					<button type="button" role="switch" class="dmh-switch" :aria-checked="item.showAds" @click="item.showAds = !item.showAds">
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __("Show Ads badge") }}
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
	display: inline-flex;
	flex-shrink: 0;
	align-items: center;
	justify-content: center;
	width: 52px;
	height: 28px;
	overflow: hidden;
	color: #9ca3af;
	background: #e9eaec;
	border-radius: 4px;
}

.dmh-item__thumb img {
	width: 100%;
	height: 100%;
	object-fit: cover;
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

/* --template-width: the artwork's width on the 390-wide reference screen. */
.dmh-item__image {
	display: grid;
	gap: 6px;
	width: min(100%, calc(var(--template-width) * 1px));
	container-type: inline-size;
}

.dmh-item__image .dmh-art {
	--u: calc(100cqw / var(--template-width));
}

.dmh-item.is-unpublished .dmh-item__image .dmh-art {
	opacity: 0.6;
}

.dmh-item__warning {
	font-size: 12px;
	color: #b45309;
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

.dmh-item__shared {
	padding-top: 16px;
	border-top: 1px solid var(--dmh-border);
}
</style>
