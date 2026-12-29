<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";

// The banner block that is fixed in first place. `block` belongs to the store's draft and is edited in place.
const props = defineProps({
	block: { type: Object, required: true },
	banners: { type: Array, required: true },
	// {layout_template: label} of the banner sets that work as a hero
	styles: { type: Object, required: true },
	error: { type: String, default: "" },
});

const storedName = props.block.settings.banner_name;

// The stored banner stays selectable, even if it no longer fits.
const choices = computed(() => {
	const fitting = props.banners
		.filter((b) => b.layout_template in props.styles || b.name === storedName)
		.map((b) => ({
			name: b.name,
			label: `${b.label || b.name} (${b.name}) · ${__(props.styles[b.layout_template] || b.layout_template || "—")}`,
		}));
	if (!storedName || fitting.some((b) => b.name === storedName)) return fitting;
	return [...fitting, { name: storedName, label: storedName }];
});
</script>

<template>
	<section class="dmh-panel">
		<header class="dmh-panel__head">
			<div class="dmh-panel__heading">
				<span class="dmh-card__tile"><AppIcon name="image" :size="22" /></span>
				<div>
					<h3>{{ __("Immersive hero") }}</h3>
					<p>{{ __("Always the first block. Shown edge to edge behind the DSKU Home app bar.") }}</p>
				</div>
			</div>
			<button type="button" role="switch" class="dmh-switch" :aria-checked="block.enabled" @click="block.enabled = !block.enabled">
				<span class="dmh-switch__track"><span class="dmh-switch__thumb"></span></span>
				{{ __("Show hero") }}
			</button>
		</header>
		<label class="dmh-field">
			<span class="dmh-field__label">{{ __("Hero banner") }} <em>*</em></span>
			<select v-model="block.settings.banner_name" class="dmh-input" :class="{ 'is-invalid': error }">
				<option v-for="banner in choices" :key="banner.name" :value="banner.name">{{ banner.label }}</option>
			</select>
			<span v-if="error" class="dmh-field__error">{{ error }}</span>
			<span v-else class="dmh-field__help">{{ __("Use a Single banner set for one image or a Carousel for several.") }}</span>
		</label>
	</section>
</template>
