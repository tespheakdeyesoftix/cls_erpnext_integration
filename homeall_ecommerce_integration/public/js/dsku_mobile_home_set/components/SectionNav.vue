<script setup>
import { ref } from "vue";
import AppIcon from "./AppIcon.vue";

const props = defineProps({
	sections: { type: Array, required: true },
	active: { type: String, required: true },
	// id of the element that shows the active section
	panelId: { type: String, required: true },
	label: { type: String, required: true },
});
const emit = defineEmits(["select"]);

const tabs = ref([]);

// Arrow keys, Home and End move between tabs; Tab itself moves on to the content.
function onKeydown(event, index) {
	const last = props.sections.length - 1;
	const target = {
		ArrowRight: index === last ? 0 : index + 1,
		ArrowLeft: index === 0 ? last : index - 1,
		Home: 0,
		End: last,
	}[event.key];
	if (target === undefined) return;
	event.preventDefault();
	tabs.value[target]?.focus();
	emit("select", props.sections[target].id);
}
</script>

<template>
	<div class="dmh-section-tabs" role="tablist" :aria-label="label">
		<button
			v-for="(section, index) in sections"
			:id="`dmh-tab-${section.id}`"
			:key="section.id"
			ref="tabs"
			type="button"
			role="tab"
			class="dmh-section-tabs__item"
			:class="{ 'is-active': section.id === active }"
			:aria-selected="section.id === active"
			:aria-controls="panelId"
			:tabindex="section.id === active ? 0 : -1"
			:title="__(section.description)"
			@click="emit('select', section.id)"
			@keydown="onKeydown($event, index)"
		>
			<AppIcon :name="section.icon" :size="18" />
			{{ __(section.label) }}
		</button>
	</div>
</template>

<style>
.dmh-section-tabs {
	display: flex;
	gap: 4px;
	overflow-x: auto;
	scrollbar-width: none;
	border-bottom: 1px solid var(--dmh-border);
}

.dmh-section-tabs__item {
	display: inline-flex;
	flex: 0 0 auto;
	align-items: center;
	gap: 8px;
	padding: 10px 14px;
	font-size: 13.5px;
	font-weight: 500;
	color: var(--dmh-muted);
	white-space: nowrap;
	cursor: pointer;
	background: transparent;
	border: 0;
	border-bottom: 2px solid transparent;
	transition: color 0.15s ease, border-color 0.15s ease;
}

.dmh-section-tabs__item:hover {
	color: var(--dmh-text);
}

.dmh-section-tabs__item:focus-visible {
	outline: 2px solid var(--dmh-primary);
	outline-offset: -2px;
	border-radius: 6px;
}

.dmh-section-tabs__item.is-active {
	color: var(--dmh-primary);
	border-bottom-color: var(--dmh-primary);
}
</style>
