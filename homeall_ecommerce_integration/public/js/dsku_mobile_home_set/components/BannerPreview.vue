<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import AppIcon from "./AppIcon.vue";
import BannerArtwork from "./BannerArtwork.vue";
import { TITLE_LANGUAGES } from "../data";

// `banner` is the unsaved draft, so every edit shows here at once.
const props = defineProps({
	banner: { type: Object, required: true },
	// The banner's entry of BANNER_STYLES
	template: { type: Object, required: true },
});

const lang = ref("en");
const title = computed(() => props.banner.titles[lang.value] || props.banner.titles.en);

// Like the app, a language without its own artwork shows the English one.
const pages = computed(() => {
	const artworks = props.banner.items
		.filter((item) => item.published)
		.map((item) => ({
			id: item.id,
			ads: item.showAds,
			src: item.localizations[lang.value].image_url || item.localizations.en.image_url,
		}));
	const out = [];
	const { perPage } = props.template;
	for (let i = 0; i < artworks.length; i += perPage) out.push(artworks.slice(i, i + perPage));
	return out;
});

const current = ref(0);
const last = computed(() => pages.value.length - 1);
const canGo = (delta) => props.banner.loop || (current.value + delta >= 0 && current.value + delta <= last.value);

function go(delta) {
	const n = pages.value.length;
	if (n && canGo(delta)) current.value = (current.value + delta + n) % n;
}

let timer = null;
watch(
	() => [props.banner.autoplay, props.banner.interval, pages.value.length],
	([autoplay, interval, count]) => {
		if (current.value >= count) current.value = 0;
		clearInterval(timer);
		// An interval being typed can be empty or invalid for a moment.
		if (autoplay && count > 1 && interval >= 3) timer = setInterval(() => go(1), interval * 1000);
	},
	{ immediate: true }
);
onUnmounted(() => clearInterval(timer));
</script>

<template>
	<div class="dmh-preview">
		<div class="dmh-preview__head">
			<span>{{ __("Preview") }}</span>
			<div class="dmh-preview__langs" role="group" :aria-label="__('Preview language')">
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
		</div>

		<div class="dmh-phone">
			<div class="dmh-phone__bar">
				<span class="dmh-phone__notch"></span>
			</div>
			<div class="dmh-phone__search">
				<AppIcon name="search" :size="14" />
				<span>{{ __("Search products") }}</span>
			</div>

			<strong v-if="banner.showTitle && title" class="dmh-phone__title" :lang="lang">{{ title }}</strong>

			<p v-if="!pages.length" class="dmh-preview__empty">{{ __("No published items") }}</p>
			<div v-else class="dmh-carousel">
				<div class="dmh-carousel__window">
					<div class="dmh-carousel__track" :style="{ transform: `translateX(-${current * 100}%)` }">
						<div v-for="(page, i) in pages" :key="i" class="dmh-carousel__page">
							<BannerArtwork
								v-for="art in page"
								:key="art.id"
								:template="template"
								:src="art.src"
								:ads="art.ads"
								placeholder
							/>
						</div>
					</div>
					<template v-if="pages.length > 1">
						<button type="button" class="dmh-carousel__nav is-prev" :disabled="!canGo(-1)" :aria-label="__('Previous')" @click="go(-1)">‹</button>
						<button type="button" class="dmh-carousel__nav is-next" :disabled="!canGo(1)" :aria-label="__('Next')" @click="go(1)">›</button>
					</template>
				</div>
				<div v-if="banner.showIndicators && pages.length > 1" class="dmh-carousel__dots">
					<button
						v-for="(page, i) in pages"
						:key="i"
						type="button"
						:class="{ 'is-active': i === current }"
						:aria-label="__('Go to page {0}', [i + 1])"
						@click="current = i"
					></button>
				</div>
			</div>

			<div class="dmh-phone__placeholder">
				<span v-for="n in 8" :key="n"></span>
			</div>
		</div>

		<p class="dmh-preview__hint">{{ __("Shows published items only. The schedule is not applied here.") }}</p>
	</div>
</template>

<style>
.dmh-preview {
	display: grid;
	gap: 10px;
}

.dmh-preview__head {
	display: flex;
	align-items: center;
	justify-content: space-between;
	font-size: 13px;
	font-weight: 600;
}

.dmh-preview__hint {
	margin: 0;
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
	margin: 0;
	padding: 18px 8px;
	font-size: 12px;
	color: var(--dmh-muted);
	text-align: center;
	border: 1px dashed #cfd3d8;
	border-radius: 10px;
}

.dmh-preview__langs {
	display: flex;
	gap: 2px;
}

.dmh-preview__langs button {
	height: 26px;
	padding: 0 8px;
	font-size: 11.5px;
	font-weight: 600;
	color: var(--dmh-muted);
	background: transparent;
	border: 0;
	border-radius: 6px;
	cursor: pointer;
}

.dmh-preview__langs button.is-active {
	color: var(--dmh-primary);
	background: var(--dmh-primary-soft);
}

.dmh-preview__langs button:focus-visible {
	outline: 2px solid var(--dmh-primary);
}

/* Reaches the edges of the phone screen: some styles are full width. */
.dmh-carousel {
	margin: 0 -12px;
	overflow: hidden;
	container-type: inline-size;
}

.dmh-carousel__window {
	position: relative;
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

.dmh-carousel__nav:disabled {
	opacity: 0.35;
	cursor: default;
}

.dmh-carousel__nav.is-prev {
	left: 6px;
}

.dmh-carousel__nav.is-next {
	right: 6px;
}

.dmh-carousel__dots {
	display: flex;
	justify-content: center;
	gap: 4px;
	margin-top: 8px;
}

.dmh-carousel__dots button {
	width: 6px;
	height: 6px;
	padding: 0;
	background: #c3c9ce;
	border: 0;
	border-radius: 3px;
	cursor: pointer;
	transition: width 0.2s ease;
}

.dmh-carousel__dots button.is-active {
	width: 14px;
	background: var(--dmh-primary);
}

.dmh-carousel__page {
	--u: calc(100cqw / 390);

	display: flex;
	flex: 0 0 100%;
	justify-content: center;
	gap: calc(10 * var(--u));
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
