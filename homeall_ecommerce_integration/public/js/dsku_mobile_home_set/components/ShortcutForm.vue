<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";
import ShortcutItem from "./ShortcutItem.vue";
import ShortcutPreview from "./ShortcutPreview.vue";
import { TITLE_LANGUAGES } from "../data";
import { formatDateTime } from "../utils";

// `store` is the object returned by useShortcuts(). The form edits store.draft in place;
// it is only rendered while a shortcut is open, so draft and saved are never null here.
const props = defineProps({
	store: { type: Object, required: true },
});
const emit = defineEmits(["back"]);

const SELECTS = [
	{ key: "presentation", column: "presentation", label: "Presentation" },
	{
		key: "displayStyle",
		column: "style",
		label: "Style",
		help: "The preview does not show the style or border. Check them in the app.",
	},
];
const NUMBERS = [
	{ key: "fontSize", label: "Title font size" },
	{ key: "tileWidth", label: "Tile width" },
	{ key: "tileHeight", label: "Tile height" },
	{ key: "rowCount", label: "Rows" },
	{ key: "columnCount", label: "Columns" },
];

const draft = computed(() => props.store.draft.value);
const saved = computed(() => props.store.saved.value);
// The server leaves out settings whose column is not in Supabase.
const selects = computed(() => SELECTS.filter(({ key }) => key in saved.value));
const numbers = computed(() => NUMBERS.filter(({ key }) => key in saved.value));
const errors = computed(() => props.store.errors.value);
const defaultFontSize = computed(() => props.store.defaultFontSize.value);
const publishedCount = computed(() => draft.value.items.filter((i) => i.published).length);

// A stored value the server does not list yet stays selectable.
function choices({ key, column }) {
	const known = props.store.options.value[column] || {};
	const current = saved.value[key];
	return current && !(current in known) ? { ...known, [current]: current } : known;
}
</script>

<template>
	<div class="dmh-form dmh-form--shortcut">
		<div class="dmh-form__main">
			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div class="dmh-panel__heading">
						<button
							type="button"
							class="dmh-icon-btn"
							:disabled="store.saving.value"
							:aria-label="__('Back to shortcuts')"
							:title="__('Back to shortcuts')"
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
						<input v-model="draft.title" class="dmh-input" :class="{ 'is-invalid': errors.title }" type="text" />
						<span v-if="errors.title" class="dmh-field__error">{{ errors.title }}</span>
					</label>

					<label class="dmh-field">
						<span class="dmh-field__label">{{ __("Name") }} <em>*</em></span>
						<input v-model="draft.name" class="dmh-input dmh-input--mono" :class="{ 'is-invalid': errors.name }" type="text" readonly/>
						<span v-if="errors.name" class="dmh-field__error">{{ errors.name }}</span>
						<span v-else-if="draft.name !== saved.name" class="dmh-field__error" role="alert">
							{{ __("The mobile app finds this shortcut by its name. Renaming it can hide it from the app.") }}
						</span>
						<span v-else class="dmh-field__help">{{ __("Used by the mobile app.") }}</span>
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

					<label v-for="select in selects" :key="select.key" class="dmh-field">
						<span class="dmh-field__label">{{ __(select.label) }}</span>
						<select v-model="draft[select.key]" class="dmh-input">
							<option v-for="(label, value) in choices(select)" :key="value" :value="value">{{ __(label) }}</option>
						</select>
						<span v-if="select.help" class="dmh-field__help">{{ __(select.help) }}</span>
					</label>

					<label v-if="'backgroundColor' in saved" class="dmh-field">
						<span class="dmh-field__label">{{ __("Background colour") }}</span>
						<span class="dmh-color">
							<input v-model="draft.backgroundColor" type="color" />
							<code>{{ draft.backgroundColor || __("Not set") }}</code>
						</span>
					</label>

					<label v-for="number in numbers" :key="number.key" class="dmh-field">
						<span class="dmh-field__label">{{ __(number.label) }}</span>
						<input
							v-model.number="draft[number.key]"
							class="dmh-input"
							:class="{ 'is-invalid': errors[number.key] }"
							type="number"
							min="1"
							step="1"
							:placeholder="number.key === 'fontSize' ? defaultFontSize : undefined"
						/>
						<span v-if="errors[number.key]" class="dmh-field__error">{{ errors[number.key] }}</span>
					</label>

					<label v-if="!('fontSize' in saved)" class="dmh-field">
						<span class="dmh-field__label">{{ __("Title font size") }}</span>
						<input class="dmh-input" type="number" disabled />
						<span class="dmh-field__help">
							{{ __("Cannot be edited: the title_font_size column is missing in Supabase.") }}
						</span>
					</label>

					<div class="dmh-field dmh-field--full dmh-toggles">
						<button type="button" role="switch" class="dmh-switch" :aria-checked="draft.published" @click="draft.published = !draft.published">
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __("Published") }}
						</button>
						<button type="button" role="switch" class="dmh-switch" :aria-checked="draft.showTitle" @click="draft.showTitle = !draft.showTitle">
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __("Show display title in app") }}
						</button>
						<button
							v-if="'showBorder' in saved"
							type="button"
							role="switch"
							class="dmh-switch"
							:aria-checked="draft.showBorder"
							@click="draft.showBorder = !draft.showBorder"
						>
							<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
							{{ __("Show border") }}
						</button>
					</div>
				</div>
			</section>

			<section class="dmh-panel">
				<header class="dmh-panel__head">
					<div>
						<h3>{{ __("Shortcut items") }}</h3>
						<p>{{ __("{0}/{1} published", [publishedCount, draft.items.length]) }}</p>
					</div>
				</header>
				<p v-if="!draft.items.length" class="dmh-items-empty">{{ __("This shortcut has no items.") }}</p>
				<ol v-else class="dmh-items">
					<ShortcutItem
						v-for="(item, index) in draft.items"
						:key="item.id"
						:item="item"
						:index="index"
						:errors="errors.items[item.id] || {}"
						:upload="store.uploadImage"
					/>
				</ol>
			</section>
		</div>

		<aside class="dmh-form__preview">
			<ShortcutPreview :shortcut="draft" :default-font-size="defaultFontSize" />
		</aside>
	</div>
</template>

<style>
/* Two classes: these override BannerForm.vue's .dmh-form rules. */
.dmh-form.dmh-form--shortcut {
	grid-template-columns: minmax(0, 1fr) minmax(0, 420px);
}

@media (max-width: 1200px) {
	.dmh-form.dmh-form--shortcut {
		grid-template-columns: minmax(0, 1fr);
	}

	.dmh-form--shortcut .dmh-form__preview {
		justify-self: stretch;
		width: auto;
	}
}
</style>
