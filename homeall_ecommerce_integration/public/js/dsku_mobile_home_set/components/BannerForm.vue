<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";
import BannerItem from "./BannerItem.vue";
import BannerPreview from "./BannerPreview.vue";
import { ASPECT_RATIOS, CONTENT_STYLES, DISPLAY_STYLES, TITLE_LANGUAGES } from "../data";
import { formatDateTime } from "../utils";

// `store` is the object returned by useBannerSet(). The form edits store.draft in place;
// it is only rendered once the banner has loaded, so draft is never null here.
const props = defineProps({
	store: { type: Object, required: true },
});

const draft = computed(() => props.store.draft.value);

function confirmRemove(item) {
	const message = __("Remove banner “{0}”?", [item.internalName || item.localizations.en.title || __("Untitled")]);
	const remove = () => props.store.removeItem(item.id);
	if (window.frappe?.confirm) window.frappe.confirm(message, remove);
	else if (window.confirm(message)) remove();
}
</script>

<template>
	<div class="dmh-form">
		<div class="dmh-form__main">
			<!-- General settings -->
			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div class="dmh-panel__heading">
						<span class="dmh-card__tile"><AppIcon name="image" :size="22" /></span>
						<div>
							<h3>{{ __("Banner settings") }}</h3>
							<p>{{ __("Last saved {0}", [formatDateTime(store.saved.value.updatedAt)]) }}</p>
						</div>
					</div>
					<span
						class="dmh-status"
						:class="draft.status === 'Published' ? 'dmh-status--published' : 'dmh-status--draft'"
					>
						{{ __(draft.status) }}
					</span>
				</header>

				<div class="dmh-fields">
					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Title") }} <em>*</em></span>
						<input v-model="draft.title" class="dmh-input" :class="{ 'is-invalid': store.errors.value.title }" type="text" />
						<span v-if="store.errors.value.title" class="dmh-field__error">{{ store.errors.value.title }}</span>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Key") }}</span>
						<input :value="draft.key" class="dmh-input dmh-input--mono" type="text" readonly />
						<span class="dmh-field__help">{{ __("Used by the mobile app. Cannot be changed.") }}</span>
					</label>

					<fieldset class="dmh-field dmh-field--full dmh-titles">
						<legend class="dmh-field__label">{{ __("Display title") }}</legend>
						<div class="dmh-titles__grid">
							<label v-for="lang in TITLE_LANGUAGES" :key="lang.code" class="dmh-field">
								<span class="dmh-field__help">{{ __(lang.label) }} ({{ lang.code.toUpperCase() }})</span>
								<input v-model="draft.titles[lang.code]" class="dmh-input" type="text" :lang="lang.code" />
							</label>
						</div>
					</fieldset>

					<div class="dmh-field">
						<span class="dmh-field__label">{{ __("Display style") }}</span>
						<div class="dmh-segmented" role="radiogroup" :aria-label="__('Display style')">
							<button
								v-for="style in DISPLAY_STYLES"
								:key="style"
								type="button"
								role="radio"
								:aria-checked="draft.display === style"
								:class="{ 'is-active': draft.display === style }"
								@click="draft.display = style"
							>
								{{ __(style) }}
							</button>
						</div>
					</div>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Aspect ratio") }}</span>
						<select v-model="draft.aspect" class="dmh-input">
							<option v-for="a in ASPECT_RATIOS" :key="a.value" :value="a.value">{{ a.label }}</option>
						</select>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Content style") }}</span>
						<select v-model="draft.contentStyle" class="dmh-input">
							<option v-for="c in CONTENT_STYLES" :key="c.value" :value="c.value">{{ __(c.label) }}</option>
						</select>
					</label>
					
					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Maximum items") }}</span>
						<input v-if="draft.display === 'Single'" class="dmh-input" type="number" value="1" disabled />
						<input
							v-else
							v-model.number="draft.maxItems"
							class="dmh-input"
							:class="{ 'is-invalid': store.errors.value.maxItems }"
							type="number"
							min="1"
							step="1"
						/>
						<span v-if="draft.display !== 'Single' && store.errors.value.maxItems" class="dmh-field__error">{{ store.errors.value.maxItems }}</span>
					</label>

							<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Start date") }}</span>
						<input v-model="draft.startDate" class="dmh-input" type="date" />
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("End date") }}</span>
						<input
							v-model="draft.endDate"
							class="dmh-input"
							:class="{ 'is-invalid': store.errors.value.endDate }"
							type="date"
							:min="draft.startDate || undefined"
						/>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Background colour") }}</span>
						<span class="dmh-color">
							<input v-model="draft.backgroundColor" type="color" />
							<code>{{ draft.backgroundColor }}</code>
						</span>
					</label>
					
					


					<div class="dmh-field dmh-field--full dmh-toggles">
						<button
							type="button"
							role="switch"
							class="dmh-switch"
							:aria-checked="draft.status === 'Published'"
							@click="draft.status = draft.status === 'Published' ? 'Draft' : 'Published'"
						>
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __("Published") }}
						</button>

						<button
							type="button"
							role="switch"
							class="dmh-switch"
							:aria-checked="draft.showTitle"
							@click="draft.showTitle = !draft.showTitle"
						>
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __("Show display title in app") }}
						</button>

						<template v-if="draft.display === 'Carousel'">
							<button
								type="button"
								role="switch"
								class="dmh-switch"
								:aria-checked="draft.loop"
								@click="draft.loop = !draft.loop"
							>
								<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
								{{ __("Loop") }}
							</button>

							<button
								type="button"
								role="switch"
								class="dmh-switch"
								:aria-checked="draft.autoplay"
								@click="draft.autoplay = !draft.autoplay"
							>
								<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
								{{ __("Autoplay") }}
							</button>

							<label v-if="draft.autoplay" class="dmh-inline-field">
								{{ __("Every") }}
								<input
									v-model.number="draft.interval"
									class="dmh-input dmh-input--sm"
									:class="{ 'is-invalid': store.errors.value.interval }"
									type="number"
									min="2"
									max="30"
								/>
								{{ __("sec") }}
							</label>

							<button
								type="button"
								role="switch"
								class="dmh-switch"
								:aria-checked="draft.showIndicators"
								@click="draft.showIndicators = !draft.showIndicators"
							>
								<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
								{{ __("Show indicators") }}
							</button>
						</template>
					</div>
					<span v-if="draft.display === 'Carousel' && draft.autoplay && store.errors.value.interval" class="dmh-field__error dmh-field--full">
						{{ __("Autoplay interval:") }} {{ store.errors.value.interval }}
					</span>
				</div>
		
			</section>

			<!-- Banner items -->
			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div>
						<h3>{{ __("Banner items") }}</h3>
						<p>{{ __("{0}/{1} published · shown in this order", [store.publishedCount.value, draft.items.length]) }}</p>
					</div>
					<button type="button" class="dmh-btn dmh-btn--outline dmh-btn--sm" @click="store.addItem()">
						<AppIcon name="add" :size="16" />
						{{ __("Add item") }}
					</button>
				</header>

				<p v-if="!draft.items.length" class="dmh-items-empty">
					{{ __("No banner items yet. Add one to show it in the app.") }}
				</p>

				<ol class="dmh-items">
					<BannerItem
						v-for="(item, index) in draft.items"
						:key="item.id"
						:item="item"
						:index="index"
						:count="draft.items.length"
						:aspect="draft.aspect"
						:color="draft.backgroundColor"
						:errors="store.errors.value.items[item.id] || {}"
						:upload="store.uploadImage"
						@move="store.moveItem(item.id, $event)"
						@remove="confirmRemove(item)"
					/>
				</ol>
			</section>
		</div>

		<aside class="dmh-form__preview">
			<BannerPreview :banner="draft" />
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

.dmh-input--sm {
	width: 64px;
	height: 30px;
}

.dmh-input.is-invalid {
	border-color: #c0392b;
}

.dmh-segmented {
	display: flex;
	padding: 3px;
	background: #eef0f2;
	border-radius: 6px;
}

.dmh-segmented button {
	flex: 1;
	height: 30px;
	padding: 0 8px;
	font-size: 12.5px;
	color: #4b5563;
	white-space: nowrap;
	background: transparent;
	border: 0;
	border-radius: 4px;
	cursor: pointer;
}

.dmh-segmented button.is-active {
	font-weight: 600;
	color: var(--dmh-text);
	background: #fff;
	box-shadow: 0 1px 2px rgba(16, 24, 40, 0.12);
}

.dmh-segmented button:focus-visible {
	outline: 2px solid var(--dmh-primary);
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

.dmh-switch--sm {
	font-size: 12px;
	color: var(--dmh-muted);
}

.dmh-inline-field {
	display: inline-flex;
	align-items: center;
	gap: 6px;
	margin: 0;
	font-size: 13px;
	font-weight: 400;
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
