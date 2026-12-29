<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";

// An outline of the home screen as it is being edited: the blocks the app would show, in order.
const props = defineProps({
	layout: { type: Object, required: true },
	blockTypes: { type: Object, required: true },
});

const ICONS = {
	banner: "image",
	shortcuts: "apps",
	flash_sales: "flash",
	promotions: "offer",
	categories: "category",
	brands: "star",
	products: "bag",
};

const shown = computed(() => props.layout.blocks.filter((b) => b.enabled).map(describe));
const hiddenCount = computed(() => props.layout.blocks.length - shown.value.length);

function describe(block) {
	const type = props.blockTypes[block.type];
	const label = type ? __(type.label) : block.type;
	const details = [];
	const titleHidden = type?.show_title && !block.showTitle;
	if (titleHidden) details.push(__("Title hidden"));
	for (const [key, field] of Object.entries(type?.settings || {})) {
		const value = block.settings[key];
		if (field.kind === "reference") details.push(value || __("Not chosen yet"));
		if (key === "limit" && value) details.push(__("Up to {0}", [value]));
		if (key === "presentation" && value) details.push(__(field.choices[value] || value));
	}
	const isHero = block.id === props.layout.heroId;
	return {
		id: block.id,
		icon: ICONS[block.type] || "layout",
		title: isHero ? __("Immersive hero") : (!titleHidden && block.titles.en) || label,
		detail: details.join(" · "),
	};
}
</script>

<template>
	<section class="dmh-panel dmh-phone-panel">
		<header class="dmh-panel__head">
			<h3>{{ __("Phone preview") }}</h3>
		</header>
		<div class="dmh-phone">
			<ol v-if="shown.length" class="dmh-phone__screen">
				<li v-for="block in shown" :key="block.id" class="dmh-phone__block">
					<AppIcon :name="block.icon" :size="22" />
					<div>
						<strong>{{ block.title }}</strong>
						<span v-if="block.detail">{{ block.detail }}</span>
					</div>
				</li>
			</ol>
			<p v-else class="dmh-phone__empty">{{ __("Nothing is shown in the app") }}</p>
		</div>
		<p v-if="hiddenCount" class="dmh-field__help dmh-phone__note">{{ __("Hidden blocks not shown here: {0}", [hiddenCount]) }}</p>
	</section>
</template>

<style>
.dmh-phone {
	padding: 12px;
	background: #f1f4f3;
	border: 8px solid #1f332d;
	border-radius: 28px;
}

.dmh-phone__screen {
	display: grid;
	gap: 10px;
	margin: 0;
	padding: 0;
	list-style: none;
}

.dmh-phone__block {
	display: flex;
	align-items: center;
	gap: 12px;
	padding: 12px 14px;
	background: #fff;
	border-radius: 14px;
	box-shadow: 0 2px 6px rgba(16, 24, 40, 0.06);
}

.dmh-phone__block div {
	display: grid;
	min-width: 0;
}

.dmh-phone__block strong {
	font-size: 13.5px;
	font-weight: 600;
}

.dmh-phone__block span {
	font-size: 12px;
	color: var(--dmh-muted);
	overflow-wrap: anywhere;
}

.dmh-phone__empty {
	margin: 0;
	padding: 40px 12px;
	font-size: 13px;
	color: var(--dmh-muted);
	text-align: center;
}

.dmh-phone__note {
	margin: 0;
}
</style>
