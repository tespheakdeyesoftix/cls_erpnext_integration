<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import AppIcon from "./AppIcon.vue";
import { ASPECT_RATIOS } from "../data";
import { imageStyle } from "../utils";

const props = defineProps({
	banner: { type: Object, required: true },
});

const slides = computed(() => props.banner.items.filter((item) => item.published));
const ratio = computed(
	() => ASPECT_RATIOS.find((a) => a.value === props.banner.aspect)?.ratio || "16 / 9"
);
const isCarousel = computed(() => props.banner.display === "Carousel");
const isCards = computed(() => props.banner.display === "Horizontal Cards");
const visible = computed(() => (props.banner.display === "Single" ? slides.value.slice(0, 1) : slides.value));

const current = ref(0);
let timer = null;

function go(delta) {
	const n = slides.value.length;
	if (n) current.value = (current.value + delta + n) % n;
}

function restartTimer() {
	clearInterval(timer);
	timer = null;
	if (isCarousel.value && props.banner.autoplay && slides.value.length > 1) {
		const seconds = Math.min(Math.max(Number(props.banner.interval) || 5, 2), 30);
		timer = setInterval(() => go(1), seconds * 1000);
	}
}

watch(
	() => [props.banner.display, props.banner.autoplay, props.banner.interval, slides.value.length],
	() => {
		if (current.value >= slides.value.length) current.value = 0;
		restartTimer();
	},
	{ immediate: true }
);

onUnmounted(() => clearInterval(timer));

// The phone shows the English content.
function slideStyle(item) {
	const loc = item.localizations.en;
	return imageStyle(loc.image_url, loc, props.banner.backgroundColor);
}

function slideText(item) {
	if (props.banner.contentStyle === "image_only") return null;
	const { title, subtitle, cta_label } = item.localizations.en;
	const text = { title: item.showTitle ? title : "", subtitle, cta: cta_label };
	return text.title || text.subtitle || text.cta ? text : null;
}
</script>

<template>
	<div class="dmh-preview">
		<div class="dmh-preview__head">
			<span>{{ __("Preview") }}</span>
			<span class="dmh-preview__hint">{{ __("Published items only") }}</span>
		</div>

		<div class="dmh-phone">
			<div class="dmh-phone__bar">
				<span class="dmh-phone__notch"></span>
			</div>
			<div class="dmh-phone__search">
				<AppIcon name="search" :size="14" />
				<span>{{ __("Search products") }}</span>
			</div>

			<strong v-if="banner.showTitle && banner.titles.en" class="dmh-phone__title">{{ banner.titles.en }}</strong>

			<div v-if="!visible.length" class="dmh-preview__empty" :style="{ aspectRatio: ratio }">
				{{ __("No published banners") }}
			</div>

			<!-- Carousel: one slide at a time -->
			<div v-else-if="isCarousel" class="dmh-carousel">
				<div class="dmh-carousel__track" :style="{ transform: `translateX(-${current * 100}%)` }">
					<div
						v-for="item in visible"
						:key="item.id"
						class="dmh-slide"
						:style="[slideStyle(item), { aspectRatio: ratio }]"
					>
						<div v-if="slideText(item)" class="dmh-slide__text">
							<strong v-if="slideText(item).title">{{ slideText(item).title }}</strong>
							<span v-if="slideText(item).subtitle">{{ slideText(item).subtitle }}</span>
							<em v-if="slideText(item).cta">{{ slideText(item).cta }}</em>
						</div>
					</div>
				</div>
				<template v-if="visible.length > 1">
					<button type="button" class="dmh-carousel__nav is-prev" :aria-label="__('Previous')" @click="go(-1)">‹</button>
					<button type="button" class="dmh-carousel__nav is-next" :aria-label="__('Next')" @click="go(1)">›</button>
				</template>
				<div v-if="banner.showIndicators && visible.length > 1" class="dmh-carousel__dots">
					<button
						v-for="(item, i) in visible"
						:key="item.id"
						type="button"
						:class="{ 'is-active': i === current }"
						:aria-label="__('Go to slide {0}', [i + 1])"
						@click="current = i"
					></button>
				</div>
			</div>

			<!-- Horizontal cards / single -->
			<div v-else class="dmh-strip" :class="{ 'is-cards': isCards }">
				<div
					v-for="item in visible"
					:key="item.id"
					class="dmh-slide"
					:style="[slideStyle(item), { aspectRatio: ratio }]"
				>
					<div v-if="slideText(item)" class="dmh-slide__text">
						<strong v-if="slideText(item).title">{{ slideText(item).title }}</strong>
						<span v-if="slideText(item).subtitle">{{ slideText(item).subtitle }}</span>
						<em v-if="slideText(item).cta">{{ slideText(item).cta }}</em>
					</div>
				</div>
			</div>

			<div class="dmh-phone__placeholder">
				<span v-for="n in 8" :key="n"></span>
			</div>
		</div>
	</div>
</template>

<style>
.dmh-preview {
	display: grid;
	gap: 10px;
}

.dmh-preview__head {
	display: flex;
	align-items: baseline;
	justify-content: space-between;
	font-size: 13px;
	font-weight: 600;
}

.dmh-preview__hint {
	font-size: 12px;
	font-weight: 400;
	color: var(--dmh-muted);
}

.dmh-phone {
	display: grid;
	gap: 12px;
	padding: 10px 12px 18px;
	overflow: hidden;
	background: #f6f7f8;
	border: 8px solid #1f2328;
	border-radius: 30px;
	box-shadow: 0 10px 30px rgba(16, 24, 40, 0.15);
}

.dmh-phone__bar {
	display: flex;
	justify-content: center;
	height: 14px;
}

.dmh-phone__notch {
	width: 80px;
	height: 14px;
	margin-top: -10px;
	background: #1f2328;
	border-radius: 0 0 10px 10px;
}

.dmh-phone__search {
	display: flex;
	align-items: center;
	gap: 6px;
	height: 30px;
	padding: 0 10px;
	font-size: 11px;
	color: #9ca3af;
	background: #fff;
	border-radius: 15px;
}

.dmh-phone__title {
	font-size: 13px;
}

.dmh-preview__empty {
	display: grid;
	place-items: center;
	font-size: 12px;
	color: var(--dmh-muted);
	border: 1px dashed #cfd3d8;
	border-radius: 10px;
}

.dmh-slide {
	position: relative;
	display: flex;
	align-items: flex-end;
	flex: 0 0 100%;
	overflow: hidden;
	color: #fff;
	background-position: center;
	background-size: cover;
	border-radius: 10px;
}

.dmh-slide__text {
	display: grid;
	gap: 2px;
	width: 100%;
	padding: 10px 12px;
	background: linear-gradient(transparent, rgba(0, 0, 0, 0.45));
}

.dmh-slide__text strong {
	font-size: 13px;
	line-height: 1.25;
}

.dmh-slide__text span {
	font-size: 11px;
	opacity: 0.9;
}

.dmh-slide__text em {
	justify-self: start;
	margin-top: 4px;
	padding: 3px 9px;
	font-size: 10.5px;
	font-style: normal;
	font-weight: 600;
	color: #1f2328;
	background: #fff;
	border-radius: 10px;
}

.dmh-carousel {
	position: relative;
	overflow: hidden;
	border-radius: 10px;
}

.dmh-carousel__track {
	display: flex;
	transition: transform 0.35s ease;
}

.dmh-carousel__nav {
	position: absolute;
	top: 50%;
	width: 24px;
	height: 24px;
	padding: 0;
	font-size: 16px;
	line-height: 1;
	color: #fff;
	background: rgba(0, 0, 0, 0.3);
	border: 0;
	border-radius: 50%;
	transform: translateY(-50%);
	cursor: pointer;
}

.dmh-carousel__nav.is-prev {
	left: 6px;
}

.dmh-carousel__nav.is-next {
	right: 6px;
}

.dmh-carousel__dots {
	position: absolute;
	top: 8px;
	right: 10px;
	display: flex;
	gap: 4px;
}

.dmh-carousel__dots button {
	width: 6px;
	height: 6px;
	padding: 0;
	background: rgba(255, 255, 255, 0.5);
	border: 0;
	border-radius: 3px;
	cursor: pointer;
	transition: width 0.2s ease;
}

.dmh-carousel__dots button.is-active {
	width: 14px;
	background: #fff;
}

.dmh-strip {
	display: flex;
	gap: 8px;
	overflow-x: auto;
	scrollbar-width: none;
}

.dmh-strip.is-cards .dmh-slide {
	flex-basis: 82%;
}

.dmh-phone__placeholder {
	display: grid;
	grid-template-columns: repeat(4, 1fr);
	gap: 10px;
}

.dmh-phone__placeholder span {
	aspect-ratio: 1;
	background: #e5e7eb;
	border-radius: 10px;
}
</style>
