<script setup>
import { ACTION_TYPES, OPEN_IN } from "../data";

// The tap action of a banner or shortcut item; rendered inside a .dmh-fields grid.
// `item` belongs to the store's draft and is edited in place, like the rest of the form.
const props = defineProps({
	item: { type: Object, required: true },
	errors: { type: Object, required: true },
});

const LINK_PLACEHOLDERS = {
	deeplink: "dsku://products?collection=featured",
	web: "https://example.com/promotion",
};

function onActionTypeChange() {
	if (props.item.actionType === "none") props.item.actionUrl = "";
}
</script>

<template>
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
</template>
