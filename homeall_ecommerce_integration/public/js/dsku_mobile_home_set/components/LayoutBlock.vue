<script setup>
import { computed, ref } from "vue";
import AppIcon from "./AppIcon.vue";
import { TITLE_LANGUAGES } from "../data";
import { clone } from "../utils";

// `block` belongs to the store's draft and is edited in place, like the rest of the form.
const props = defineProps({
	block: { type: Object, required: true },
	index: { type: Number, required: true },
	count: { type: Number, required: true },
	// This block type's entry in the server's BLOCK_TYPES; undefined for a type the page does not know.
	definition: { type: Object, default: undefined },
	references: { type: Object, required: true },
	errors: { type: Object, required: true },
});
const emit = defineEmits(["move", "remove"]);

// Collapsed by default to keep the list short; a block that was just added opens for editing.
const open = ref(props.block.id.startsWith("blk-new-"));
const bodyId = computed(() => `dmh-block-${props.block.id}`);
const hasErrors = computed(() => Object.keys(props.errors).length > 0);
const typeLabel = computed(() => (props.definition ? __(props.definition.label) : props.block.type));

const fields = computed(() =>
	Object.entries(props.definition?.settings || {}).map(([key, field]) => ({ key, ...field }))
);
const inputs = computed(() => fields.value.filter((f) => f.kind !== "switch"));
const switches = computed(() => fields.value.filter((f) => f.kind === "switch"));

// What tells this block apart from others of its type.
const detail = computed(() => {
	const reference = fields.value.find((f) => f.kind === "reference");
	if (!reference) return props.block.titles.en;
	const name = props.block.settings[reference.key];
	return props.references[reference.table]?.find((r) => r.name === name)?.label || name;
});

const stored = clone(props.block.settings);

// Options of a select. A stored value the server does not list stays selectable.
function choices(field) {
	const known =
		field.kind === "reference"
			? Object.fromEntries(
					(props.references[field.table] || []).map((r) => [
						r.name,
						r.label ? `${r.label} (${r.name})` : r.name,
					])
			  )
			: Object.fromEntries(Object.entries(field.choices).map(([value, label]) => [value, __(label)]));
	const current = stored[field.key];
	return current && !(current in known) ? { ...known, [current]: current } : known;
}
</script>

<template>
	<li class="dmh-item" :class="{ 'is-unpublished': !block.enabled, 'is-open': open, 'has-errors': hasErrors }">
		<div class="dmh-item__bar">
			<button type="button" class="dmh-item__toggle" :aria-expanded="open" :aria-controls="bodyId" @click="open = !open">
				<AppIcon name="expand" :size="20" class="dmh-item__chevron" />
				<span class="dmh-item__index">{{ index + 1 }}</span>
				<strong class="dmh-item__name">
					{{ typeLabel }}<span v-if="detail" class="dmh-block__detail"> · {{ detail }}</span>
				</strong>
				<span v-if="hasErrors" class="dmh-status dmh-status--error">{{ __("Needs attention") }}</span>
				<span v-if="!block.enabled" class="dmh-status dmh-status--draft">{{ __("Hidden") }}</span>
			</button>
			<button
				type="button"
				role="switch"
				class="dmh-switch dmh-block__switch"
				:aria-checked="block.enabled"
				:aria-label="__('Show in app')"
				:title="__('Show in app')"
				@click="block.enabled = !block.enabled"
			>
				<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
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
			<template v-if="!definition">
				<p class="dmh-block__note">{{ __("This page cannot edit the settings of this block type.") }}</p>
				<pre class="dmh-block__json">{{ JSON.stringify(block.settings, null, 2) }}</pre>
			</template>

			<div v-else class="dmh-fields">
				<fieldset v-if="definition.titles" class="dmh-field dmh-field--full dmh-titles">
					<legend class="dmh-field__label">{{ __("Display title") }}</legend>
					<div class="dmh-titles__grid">
						<label v-for="lang in TITLE_LANGUAGES" :key="lang.code" class="dmh-field">
							<span class="dmh-field__help">{{ __(lang.label) }} ({{ lang.code.toUpperCase() }})</span>
							<input v-model="block.titles[lang.code]" class="dmh-input" type="text" :lang="lang.code" />
						</label>
					</div>
				</fieldset>

				<label
					v-for="field in inputs"
					:key="field.key"
					class="dmh-field"
					:class="{ 'dmh-field--full': field.kind === 'reference' }"
				>
					<span class="dmh-field__label">
						{{ __(field.label) }}<template v-if="field.kind === 'reference'"> <em>*</em></template>
					</span>
					<input
						v-if="field.kind === 'number'"
						v-model.number="block.settings[field.key]"
						class="dmh-input"
						:class="{ 'is-invalid': errors[field.key] }"
						type="number"
						min="1"
						step="1"
					/>
					<select v-else v-model="block.settings[field.key]" class="dmh-input" :class="{ 'is-invalid': errors[field.key] }">
						<option v-if="field.kind === 'reference'" value="" disabled>{{ __("Choose…") }}</option>
						<option v-for="(label, value) in choices(field)" :key="value" :value="value">{{ label }}</option>
					</select>
					<span v-if="errors[field.key]" class="dmh-field__error">{{ errors[field.key] }}</span>
				</label>

				<div v-if="definition.show_title || switches.length" class="dmh-field dmh-field--full dmh-toggles">
					<button
						v-if="definition.show_title"
						type="button"
						role="switch"
						class="dmh-switch"
						:aria-checked="block.showTitle"
						@click="block.showTitle = !block.showTitle"
					>
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __("Show display title in app") }}
					</button>
					<button
						v-for="field in switches"
						:key="field.key"
						type="button"
						role="switch"
						class="dmh-switch"
						:aria-checked="!!block.settings[field.key]"
						@click="block.settings[field.key] = !block.settings[field.key]"
					>
						<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
						{{ __(field.label) }}
					</button>
				</div>
			</div>
		</div>
	</li>
</template>

<style>
.dmh-block__detail {
	font-weight: 400;
	color: var(--dmh-muted);
}

.dmh-block__switch {
	flex-shrink: 0;
	margin: 0 8px;
}

.dmh-item.is-unpublished .dmh-item__name {
	opacity: 0.6;
}

.dmh-block__note {
	margin: 0;
	font-size: 13px;
	color: var(--dmh-muted);
}

.dmh-block__json {
	margin: 0;
	padding: 10px;
	overflow-x: auto;
	font-size: 12px;
	background: #f5f6f7;
	border-radius: 6px;
}
</style>
