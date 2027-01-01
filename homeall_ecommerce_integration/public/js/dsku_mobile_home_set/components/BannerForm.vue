<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";
import BannerArtwork from "./BannerArtwork.vue";
import BannerItem from "./BannerItem.vue";
import BannerPreview from "./BannerPreview.vue";
import { BANNER_STYLES, MAX_BANNER_ITEMS, TITLE_LANGUAGES } from "../data";
import { formatDateTime } from "../utils";

// `store` is the object returned by useBanners(). The form edits store.draft in place;
// it is only rendered while a banner is open, so draft and saved are never null here.
const props = defineProps({
	store: { type: Object, required: true },
});
const emit = defineEmits(["back"]);

const SWITCHES = [
	{ key: "published", label: "Published" },
	{ key: "showTitle", label: "Show display title in app" },
	{ key: "autoplay", label: "Autoplay" },
	{ key: "loop", label: "Loop" },
	{ key: "showIndicators", label: "Show page dots" },
];

const draft = computed(() => props.store.draft.value);
const saved = computed(() => props.store.saved.value);
const errors = computed(() => props.store.errors.value);
const template = computed(() => BANNER_STYLES.find((t) => t.value === draft.value.style) || BANNER_STYLES[0]);

const sizeLabel = (t) =>
	t.perPage > 1 ? __("{0} × {1} each", [t.width, t.height]) : `${t.width} × ${t.height}`;

function confirmRemove(item) {
	const name = frappe.utils.escape_html(item.internalName || __("Untitled"));
	frappe.confirm(__("Remove banner item “{0}”?", [name]), () => props.store.removeItem(item.id));
}
</script>

<template>
	<div class="dmh-form">
		<div class="dmh-form__main">
			<!-- General settings -->
			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div class="dmh-panel__heading">
						<button
							type="button"
							class="dmh-icon-btn"
							:aria-label="__('Back to banners')"
							:title="__('Back to banners')"
							@click="emit('back')"
						>
							<AppIcon name="back" :size="22" />
						</button>
						<div>
							<h3>{{ saved.title || saved.name }}</h3>
							<p>{{ __("Last saved {0}", [formatDateTime(saved.updatedAt)]) }}</p>
						</div>
					</div>
					<span class="dmh-status" :class="draft.published ? 'dmh-status--published' : 'dmh-status--draft'">
						{{ draft.published ? __("Published") : __("Draft") }}
					</span>
				</header>

				<div class="dmh-fields">
					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Title") }} <em>*</em></span>
						<input
							v-model="draft.title"
							class="dmh-input"
							:class="{ 'is-invalid': errors.title }"
							type="text"
							maxlength="160"
						/>
						<span v-if="errors.title" class="dmh-field__error">{{ errors.title }}</span>
						<span v-else class="dmh-field__help">{{ __("Only shown here, not in the app.") }}</span>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Key") }}</span>
						<input :value="draft.name" class="dmh-input dmh-input--mono" type="text" readonly />
						<span class="dmh-field__help">{{ __("Used by the mobile app. Cannot be changed.") }}</span>
					</label>

					<fieldset class="dmh-field dmh-field--full dmh-titles">
						<legend class="dmh-field__label">{{ __("Display title") }}</legend>
						<div class="dmh-titles__grid">
							<label v-for="lang in TITLE_LANGUAGES" :key="lang.code" class="dmh-field">
								<span class="dmh-field__help">{{ __(lang.label) }} ({{ lang.code.toUpperCase() }})</span>
								<input
									v-model="draft.titles[lang.code]"
									class="dmh-input"
									:class="{ 'is-invalid': lang.code === 'en' && errors.titles }"
									type="text"
									maxlength="160"
									:lang="lang.code"
								/>
							</label>
						</div>
						<span v-if="errors.titles" class="dmh-field__error">{{ errors.titles }}</span>
						<span v-else class="dmh-field__help">
							{{ __("The heading above the artwork. Languages left empty use the English title.") }}
						</span>
					</fieldset>

					<fieldset class="dmh-field dmh-field--full dmh-titles">
						<legend class="dmh-field__label">{{ __("Style") }}</legend>
						<div class="dmh-styles">
							<label
								v-for="t in BANNER_STYLES"
								:key="t.value"
								class="dmh-style"
								:class="{ 'is-active': draft.style === t.value }"
							>
								<input v-model="draft.style" type="radio" name="dmh-banner-style" :value="t.value" />
								<span class="dmh-style__screen">
									<span class="dmh-style__page">
										<BannerArtwork v-for="n in t.perPage" :key="n" :template="t" />
									</span>
								</span>
								<strong>{{ __(t.label) }}</strong>
								<span class="dmh-field__help">{{ sizeLabel(t) }}</span>
							</label>
						</div>
						<span class="dmh-field__help">
							{{ __("Use images with the same proportions. Offer text, prices and buttons belong in the image.") }}
						</span>
					</fieldset>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Starts") }}</span>
						<input v-model="draft.startsAt" class="dmh-input" type="datetime-local" />
						<span class="dmh-field__help">{{ __("Phnom Penh time. Empty: as soon as it is published.") }}</span>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Ends") }}</span>
						<input
							v-model="draft.endsAt"
							class="dmh-input"
							:class="{ 'is-invalid': errors.endsAt }"
							type="datetime-local"
							:min="draft.startsAt || undefined"
						/>
						<span v-if="errors.endsAt" class="dmh-field__error">{{ errors.endsAt }}</span>
						<span v-else class="dmh-field__help">{{ __("Phnom Penh time. Hidden from this moment on. Empty: no end.") }}</span>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Autoplay interval (seconds)") }}</span>
						<input
							v-model.number="draft.interval"
							class="dmh-input"
							:class="{ 'is-invalid': errors.interval }"
							type="number"
							min="3"
							max="15"
							step="any"
						/>
						<span v-if="errors.interval" class="dmh-field__error">{{ errors.interval }}</span>
						<span v-else class="dmh-field__help">{{ __("3 to 15. Used when Autoplay is on.") }}</span>
					</label>

					<div class="dmh-field dmh-field--full dmh-toggles">
						<button
							v-for="s in SWITCHES"
							:key="s.key"
							type="button"
							role="switch"
							class="dmh-switch"
							:aria-checked="draft[s.key]"
							@click="draft[s.key] = !draft[s.key]"
						>
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __(s.label) }}
						</button>
					</div>
					<span v-if="errors.published" class="dmh-field__error dmh-field--full">{{ errors.published }}</span>
				</div>
			</section>

			<!-- Banner items -->
			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div>
						<h3>{{ __("Banner items") }}</h3>
						<p>{{ __("{0}/{1} published · shown in this order", [store.publishedCount.value, draft.items.length]) }}</p>
					</div>
					<button
						type="button"
						class="dmh-btn dmh-btn--outline dmh-btn--sm"
						:disabled="!store.canAddItem.value"
						:title="store.canAddItem.value ? '' : __('A banner can have at most {0} items', [MAX_BANNER_ITEMS])"
						@click="store.addItem()"
					>
						<AppIcon name="add" :size="16" />
						{{ __("Add item") }}
					</button>
				</header>

				<p v-if="!draft.items.length" class="dmh-items-empty">
					{{ __("No banner items yet. Add one to show it in the app.") }}
				</p>

				<ol v-else class="dmh-items">
					<BannerItem
						v-for="(item, index) in draft.items"
						:key="item.id"
						:item="item"
						:index="index"
						:count="draft.items.length"
						:template="template"
						:errors="errors.items[item.id] || {}"
						:upload="store.uploadImage"
						@move="store.moveItem(item.id, $event)"
						@remove="confirmRemove(item)"
					/>
				</ol>
			</section>
		</div>

		<aside class="dmh-form__preview">
			<BannerPreview :banner="draft" :template="template" />
		</aside>
	</div>
</template>

<style>
.dmh-form {
	display: grid;
	grid-template-columns: minmax(0, 1fr) 300px;
	align-items: start;
	gap: 24px;
}

.dmh-form__main {
	display: grid;
	gap: 20px;
	min-width: 0;
}

.dmh-form__preview {
	position: sticky;
	/* page header + sticky toolbar (57px) + gap */
	top: calc(var(--page-head-height, 48px) + 57px + 14px);
}

.dmh-panel {
	display: grid;
	gap: 18px;
	padding: 18px 20px 20px;
	background: #fff;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
	box-shadow: 0 1px 3px rgba(16, 24, 40, 0.06);
}

.dmh-panel__head {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 12px;
}

.dmh-panel__head .dmh-status {
	margin-top: 0;
}

.dmh-panel__heading {
	display: flex;
	align-items: center;
	gap: 12px;
}

.dmh-panel__heading .dmh-card__tile {
	margin-top: 0;
}

.dmh-panel h3 {
	margin: 0;
	font-size: 17px;
	font-weight: 600;
	color: var(--dmh-text);
}

.dmh-panel__head p {
	margin: 2px 0 0;
	font-size: 12.5px;
	color: var(--dmh-muted);
}

/* fields */
.dmh-fields {
	display: grid;
	grid-template-columns: repeat(2, minmax(0, 1fr));
	gap: 14px 16px;
	min-width: 0;
}

.dmh-field {
	display: grid;
	align-content: start;
	gap: 5px;
	min-width: 0;
	margin: 0;
	font-weight: 400;
}

.dmh-field--full {
	grid-column: 1 / -1;
}

.dmh-titles {
	padding: 0;
	border: 0;
}

.dmh-titles legend {
	float: left;
	width: 100%;
	margin: 0 0 5px;
	padding: 0;
	border: 0;
}

.dmh-titles__grid {
	display: grid;
	grid-template-columns: repeat(3, minmax(0, 1fr));
	gap: 10px 16px;
}

.dmh-field__label {
	font-size: 12.5px;
	font-weight: 500;
	color: #374151;
}

.dmh-field__label em {
	font-style: normal;
	color: #c0392b;
}

.dmh-field__help {
	font-size: 11.5px;
	color: var(--dmh-muted);
}

.dmh-field__error {
	font-size: 11.5px;
	color: #c0392b;
}

.dmh-input {
	width: 100%;
	height: 36px;
	padding: 0 10px;
	font-size: 13.5px;
	color: var(--dmh-text);
	background: #fff;
	border: 1px solid #d1d5db;
	border-radius: 6px;
	transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.dmh-input:focus {
	border-color: var(--dmh-primary);
	outline: none;
	box-shadow: 0 0 0 3px rgba(23, 101, 79, 0.15);
}

.dmh-input[readonly],
.dmh-input:disabled {
	color: #6b7280;
	background: #f5f6f7;
}

.dmh-input--mono {
	font-family: var(--font-family-monospace, ui-monospace, SFMono-Regular, Menlo, monospace);
	font-size: 12.5px;
}

.dmh-input.is-invalid {
	border-color: #c0392b;
}

.dmh-color {
	display: flex;
	align-items: center;
	gap: 10px;
}

.dmh-color input {
	width: 56px;
	height: 36px;
	padding: 3px;
	background: #fff;
	border: 1px solid #d1d5db;
	border-radius: 6px;
	cursor: pointer;
}

/* style picker */
.dmh-styles {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
	gap: 10px;
}

.dmh-style {
	position: relative;
	display: grid;
	gap: 2px;
	margin: 0;
	padding: 8px 8px 10px;
	font-weight: 400;
	background: #fff;
	border: 1px solid #d1d5db;
	border-radius: 6px;
	cursor: pointer;
}

.dmh-style:hover {
	border-color: #9ca3af;
}

.dmh-style.is-active {
	background: var(--dmh-primary-soft);
	border-color: var(--dmh-primary);
	box-shadow: inset 0 0 0 1px var(--dmh-primary);
}

.dmh-style:focus-within {
	outline: 2px solid var(--dmh-primary);
	outline-offset: 2px;
}

.dmh-style input {
	position: absolute;
	width: 1px;
	height: 1px;
	margin: 0;
	opacity: 0;
}

.dmh-style strong {
	font-size: 12.5px;
	font-weight: 500;
}

.dmh-style__screen {
	display: block;
	margin-bottom: 6px;
	container-type: inline-size;
	background: #f6f7f8;
	border-radius: 3px;
}

/* One reference screen wide, and as high as the highest template. */
.dmh-style__page {
	--u: calc(100cqw / 390);

	display: flex;
	align-items: center;
	justify-content: center;
	gap: calc(10 * var(--u));
	height: calc(232 * var(--u));
}

.dmh-style .dmh-art {
	background: #b9c2c7;
}

.dmh-style.is-active .dmh-art {
	background: var(--dmh-primary);
}

/* switches */
.dmh-toggles {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 12px 24px;
	padding-top: 4px;
}

.dmh-switch {
	display: inline-flex;
	align-items: center;
	gap: 8px;
	padding: 0;
	font-size: 13px;
	color: var(--dmh-text);
	background: transparent;
	border: 0;
	cursor: pointer;
}

.dmh-switch__track {
	position: relative;
	width: 34px;
	height: 20px;
	background: #cfd3d8;
	border-radius: 10px;
	transition: background-color 0.15s ease;
}

.dmh-switch__thumb {
	position: absolute;
	top: 2px;
	left: 2px;
	width: 16px;
	height: 16px;
	background: #fff;
	border-radius: 50%;
	box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
	transition: transform 0.15s ease;
}

.dmh-switch[aria-checked="true"] .dmh-switch__track {
	background: var(--dmh-primary);
}

.dmh-switch[aria-checked="true"] .dmh-switch__thumb {
	transform: translateX(14px);
}

.dmh-switch:focus-visible .dmh-switch__track {
	outline: 2px solid var(--dmh-primary);
	outline-offset: 2px;
}

/* items */
.dmh-items {
	display: grid;
	gap: 8px;
	margin: 0;
	padding: 0;
	list-style: none;
}

.dmh-items-empty {
	margin: 0;
	padding: 28px;
	font-size: 13px;
	color: var(--dmh-muted);
	text-align: center;
	border: 1px dashed var(--dmh-border);
	border-radius: 6px;
}

.dmh-item {
	overflow: hidden;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
}

.dmh-item__bar {
	display: flex;
	align-items: center;
	gap: 4px;
	padding-right: 6px;
	background: #fafafa;
}

.dmh-item.is-open .dmh-item__bar {
	border-bottom: 1px solid var(--dmh-border);
}

.dmh-item__index {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 22px;
	height: 22px;
	font-size: 12px;
	font-weight: 600;
	color: var(--dmh-primary);
	background: var(--dmh-primary-soft);
	border-radius: 50%;
}

.dmh-item__name {
	flex: 1;
	min-width: 0;
	overflow: hidden;
	font-size: 13.5px;
	font-weight: 500;
	white-space: nowrap;
	text-overflow: ellipsis;
}

.dmh-item__actions {
	display: flex;
	gap: 2px;
}

.dmh-icon-btn {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 30px;
	height: 30px;
	padding: 0;
	color: #4b5563;
	background: transparent;
	border: 0;
	border-radius: 6px;
	cursor: pointer;
}

.dmh-icon-btn:hover:not(:disabled) {
	background: #eceef1;
}

.dmh-icon-btn:disabled {
	opacity: 0.35;
	cursor: default;
}

.dmh-icon-btn.is-danger:hover {
	color: #c0392b;
	background: #fdecea;
}

.dmh-btn--sm {
	height: 32px;
	padding: 0 12px;
	font-size: 12px;
	gap: 6px;
}

.dmh-btn--sm:disabled {
	cursor: not-allowed;
	opacity: 0.5;
}

@media (max-width: 1200px) {
	.dmh-form {
		grid-template-columns: minmax(0, 1fr);
	}

	.dmh-form__preview {
		position: static;
		justify-self: center;
		width: 300px;
		order: -1;
	}
}

@media (max-width: 720px) {
	.dmh-fields,
	.dmh-titles__grid {
		grid-template-columns: minmax(0, 1fr);
	}
}
</style>
