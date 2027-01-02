<script setup>
import { computed, reactive, ref } from "vue";
import ActionFields from "./ActionFields.vue";
import AppIcon from "./AppIcon.vue";
import { TITLE_LANGUAGES } from "../data";

// `item` belongs to the store's draft and is edited in place, like the rest of the form.
const props = defineProps({
	item: { type: Object, required: true },
	index: { type: Number, required: true },
	errors: { type: Object, required: true },
	upload: { type: Function, required: true },
});

const open = ref(false);
const hasErrors = computed(() => Object.keys(props.errors).length > 0);
const bodyId = computed(() => `dmh-shortcut-${props.item.id}`);
const lang = ref("en");
const loc = computed(() => props.item.localizations[lang.value]);
const english = computed(() => props.item.localizations.en);
const name = computed(() => english.value.label || props.item.internalName || __("Untitled"));

// Keyed by language, so an upload stays with the tab it was started from.
const uploads = reactive({});
const uploadState = computed(() => uploads[lang.value] || {});

async function onFile(event) {
	const input = event.target;
	const file = input.files[0];
	input.value = ""; // lets the same file be chosen again
	if (!file) return;
	const code = lang.value;
	uploads[code] = { busy: true };
	try {
		const url = await props.upload(file);
		props.item.localizations[code].image_url = url;
		uploads[code] = {};
	} catch (e) {
		uploads[code] = { error: e.message };
	}
}
</script>

<template>
	<li class="dmh-item" :class="{ 'is-unpublished': !item.published, 'is-open': open, 'has-errors': hasErrors }">
		<div class="dmh-item__bar">
			<button type="button" class="dmh-item__toggle" :aria-expanded="open" :aria-controls="bodyId" @click="open = !open">
				<AppIcon name="expand" :size="20" class="dmh-item__chevron" />
				<span class="dmh-item__index">{{ index + 1 }}</span>
				<span class="dmh-shortcut-icon dmh-shortcut-icon--sm">
					<img v-if="english.image_url" :src="english.image_url" alt="" loading="lazy" />
					<AppIcon v-else name="image" :size="16" />
				</span>
				<strong class="dmh-item__name">{{ name }}</strong>
				<span v-if="hasErrors" class="dmh-status dmh-status--error">{{ __("Needs attention") }}</span>
				<span v-if="!item.published" class="dmh-status dmh-status--draft">{{ __("Draft") }}</span>
			</button>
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

			<div class="dmh-shortcut-edit">
				<span class="dmh-shortcut-icon">
					<img v-if="loc.image_url" :src="loc.image_url" alt="" loading="lazy" />
					<AppIcon v-else name="image" :size="32" />
				</span>
				<div class="dmh-shortcut-edit__fields">
					<label class="dmh-field" :lang="lang">
						<span class="dmh-field__label">{{ __("Text") }}</span>
						<input v-model="loc.label" class="dmh-input" :class="{ 'is-invalid': errors[lang] }" type="text" />
						<span v-if="errors[lang]" class="dmh-field__error">{{ errors[lang] }}</span>
					</label>
					<div class="dmh-item__upload">
						<label class="dmh-btn dmh-btn--outline dmh-btn--sm dmh-upload" :class="{ 'is-busy': uploadState.busy }">
							<AppIcon name="upload" :size="16" />
							{{ uploadState.busy ? __("Uploading…") : __("Upload icon") }}
							<input
								type="file"
								accept="image/jpeg,image/png,image/webp,image/gif,image/avif"
								:disabled="uploadState.busy"
								@change="onFile"
							/>
						</label>
						<button
							v-if="loc.image_url"
							type="button"
							class="dmh-icon-btn is-danger"
							:disabled="uploadState.busy"
							:aria-label="__('Remove icon')"
							:title="__('Remove icon')"
							@click="loc.image_url = ''"
						>
							<AppIcon name="delete" :size="16" />
						</button>
						<span v-if="uploadState.error" class="dmh-field__error" role="alert">{{ uploadState.error }}</span>
					</div>
				</div>
			</div>

			<div class="dmh-fields dmh-item__shared">
				<ActionFields :item="item" :errors="errors" />
			</div>
		</div>
	</li>
</template>

<style>
.dmh-shortcut-icon {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	flex-shrink: 0;
	width: 96px;
	height: 96px;
	overflow: hidden;
	color: var(--dmh-muted);
	background: #f5f6f7;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
}

.dmh-shortcut-icon--sm {
	width: 28px;
	height: 28px;
	border-radius: 4px;
}

.dmh-shortcut-icon img {
	width: 100%;
	height: 100%;
	object-fit: contain;
}

.dmh-item.is-unpublished .dmh-shortcut-icon {
	opacity: 0.5;
}

.dmh-shortcut-edit {
	display: flex;
	align-items: flex-start;
	gap: 16px;
}

.dmh-shortcut-edit__fields {
	display: grid;
	flex: 1;
	gap: 12px;
	min-width: 0;
}
</style>
