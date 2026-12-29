<script setup>
import { computed, ref, watch } from "vue";
import AppIcon from "./AppIcon.vue";
import { TITLE_LANGUAGES } from "../data";

// `shortcut` is the unsaved draft, so every edit shows here at once.
const props = defineProps({
	shortcut: { type: Object, required: true },
	fontSize: { type: Number, required: true },
});

const lang = ref("en");
const style = computed(() => props.shortcut.style || {});
const px = (value, fallback = 0) => `${value ?? fallback}px`;

// A number being typed can be empty or invalid for a moment.
const count = (value, max) => (Number.isInteger(value) && value >= 1 ? Math.min(value, max) : 1);
const columns = computed(() => count(props.shortcut.columnCount, 12));
const rows = computed(() => count(props.shortcut.rowCount, 50));

const title = computed(() => props.shortcut.titles[lang.value] || props.shortcut.titles.en);

// Only the stored value icon_with_text is confirmed; others are read from their name.
const showIcon = computed(() => {
	const value = props.shortcut.contentStyle || "";
	return value.includes("icon") || value.includes("image") || !value.includes("text");
});
const showText = computed(() => {
	const value = props.shortcut.contentStyle || "";
	return value.includes("text") || !showIcon.value || !/icon|image/.test(value);
});

const tiles = computed(() => {
	const published = props.shortcut.items.filter((item) => item.published);
	return published.slice(0, style.value.maxItems || undefined).map((item) => {
		const { en } = item.localizations;
		const loc = item.localizations[lang.value];
		return { id: item.id, label: loc.label || en.label, image: loc.image_url || en.image_url };
	});
});
// Each page holds rows × columns tiles; the rest is reached by scrolling sideways.
const pages = computed(() => {
	const size = rows.value * columns.value;
	const out = [];
	for (let i = 0; i < tiles.value.length; i += size) out.push(tiles.value.slice(i, i + size));
	return out;
});

const current = ref(0);
const onScroll = (e) => (current.value = Math.round(e.target.scrollLeft / (e.target.clientWidth || 1)));
watch(
	() => pages.value.length,
	(n) => (current.value = Math.min(current.value, Math.max(n - 1, 0)))
);

const gridStyle = computed(() => ({
	gridTemplateColumns: `repeat(${columns.value}, minmax(0, 1fr))`,
	gap: `${px(style.value.rowSpacing)} ${px(style.value.columnSpacing)}`,
}));
const ALIGN = { start: "flex-start", left: "flex-start", end: "flex-end", right: "flex-end" };
const tileStyle = computed(() => {
	const horizontal = props.shortcut.contentLayout === "horizontal";
	const align = ALIGN[style.value.contentAlignment] || "center";
	return {
		flexDirection: horizontal ? "row" : "column",
		alignItems: horizontal ? "center" : align,
		justifyContent: horizontal ? align : "center",
		gap: px(style.value.iconTitleSpacing),
		maxWidth: px(props.shortcut.tileWidth || null, 200),
		minHeight: px(props.shortcut.tileHeight || null),
		padding: px(style.value.tilePadding),
		fontSize: px(props.fontSize),
		textAlign: horizontal || align === "flex-start" ? "left" : align === "flex-end" ? "right" : "center",
	};
});
</script>

<template>
	<section class="dmh-panel dmh-shortcut-preview">
		<header class="dmh-panel__head">
			<h3>{{ __("Live preview") }}</h3>
			<div class="dmh-shortcut-preview__langs" role="group" :aria-label="__('Preview language')">
				<button
					v-for="l in TITLE_LANGUAGES"
					:key="l.code"
					type="button"
					:aria-label="__(l.label)"
					:aria-pressed="lang === l.code"
					:class="{ 'is-active': lang === l.code }"
					@click="lang = l.code"
				>
					{{ l.code.toUpperCase() }}
				</button>
			</div>
		</header>

		<div class="dmh-shortcut-preview__surface" :style="{ padding: px(style.containerPadding, 12) }" :lang="lang">
			<strong v-if="shortcut.showTitle && title" class="dmh-shortcut-preview__title">{{ title }}</strong>

			<p v-if="!tiles.length" class="dmh-shortcut-preview__empty">{{ __("No published items") }}</p>
			<div
				v-else
				class="dmh-shortcut-preview__pages"
				:tabindex="pages.length > 1 ? 0 : undefined"
				@scroll="onScroll"
			>
				<div v-for="(page, i) in pages" :key="i" class="dmh-shortcut-preview__grid" :style="gridStyle">
					<div v-for="tile in page" :key="tile.id" class="dmh-shortcut-tile" :style="tileStyle">
						<span v-if="showIcon" class="dmh-shortcut-tile__icon" :style="{ width: px(style.iconSize, 48) }">
							<img v-if="tile.image" :src="tile.image" alt="" />
							<AppIcon v-else name="image" :size="24" />
						</span>
						<span v-if="showText" class="dmh-shortcut-tile__label">{{ tile.label }}</span>
					</div>
				</div>
			</div>

			<div v-if="shortcut.presentation === 'carousel' && style.showIndicators && pages.length > 1" class="dmh-shortcut-preview__dots">
				<span v-for="(page, i) in pages" :key="i" :class="{ 'is-active': i === current }"></span>
			</div>
		</div>

		<p class="dmh-field__help dmh-shortcut-preview__note">
			{{ __("Tiles shrink when needed to keep {0} columns visible on narrow screens.", [columns]) }}
			<template v-if="pages.length > 1">{{ __("Scroll sideways to see the rest.") }}</template>
		</p>
	</section>
</template>

<style>
.dmh-shortcut-preview {
	gap: 14px;
	min-width: 0;
}

.dmh-shortcut-preview__langs {
	display: flex;
}

.dmh-shortcut-preview__langs button {
	height: 32px;
	padding: 0 14px;
	font-size: 13px;
	font-weight: 500;
	letter-spacing: 0.06em;
	color: var(--dmh-text);
	background: transparent;
	border: 0;
	border-radius: 6px;
	cursor: pointer;
}

.dmh-shortcut-preview__langs button.is-active {
	background: #e3e4e6;
}

.dmh-shortcut-preview__langs button:focus-visible,
.dmh-shortcut-preview__pages:focus-visible {
	outline: 2px solid var(--dmh-primary);
}

.dmh-shortcut-preview__surface {
	display: grid;
	gap: 12px;
	min-width: 0;
	background: #eef1f0;
	border-radius: 16px;
}

.dmh-shortcut-preview__title {
	font-size: 17px;
	font-weight: 700;
	line-height: 1.3;
	color: var(--dmh-text);
}

.dmh-shortcut-preview__empty {
	margin: 0;
	padding: 28px 0;
	font-size: 13px;
	color: var(--dmh-muted);
	text-align: center;
}

.dmh-shortcut-preview__pages {
	display: flex;
	min-width: 0;
	overflow-x: auto;
	scroll-snap-type: x mandatory;
}

.dmh-shortcut-preview__grid {
	display: grid;
	flex: 0 0 100%;
	align-content: start;
	min-width: 0;
	scroll-snap-align: start;
}

.dmh-shortcut-tile {
	display: flex;
	justify-self: center;
	width: 100%;
	min-width: 0;
	line-height: 1.25;
	color: var(--dmh-text);
}

.dmh-shortcut-tile__icon {
	display: flex;
	align-items: center;
	justify-content: center;
	flex-shrink: 0;
	max-width: 100%;
	aspect-ratio: 1;
	color: var(--dmh-muted);
}

.dmh-shortcut-tile__icon img {
	width: 100%;
	height: 100%;
	object-fit: contain;
}

.dmh-shortcut-tile__label {
	max-width: 100%;
	font-weight: 500;
	overflow-wrap: anywhere;
}

.dmh-shortcut-preview__dots {
	display: flex;
	justify-content: center;
	gap: 5px;
}

.dmh-shortcut-preview__dots span {
	width: 6px;
	height: 6px;
	background: #c5cac8;
	border-radius: 3px;
}

.dmh-shortcut-preview__dots .is-active {
	width: 14px;
	background: var(--dmh-primary);
}

.dmh-shortcut-preview__note {
	margin: 0;
}
</style>
