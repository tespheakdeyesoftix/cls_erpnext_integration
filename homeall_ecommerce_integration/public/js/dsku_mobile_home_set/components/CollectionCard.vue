<script setup>
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";
import { formatDateTime } from "../utils";

const props = defineProps({
	item: { type: Object, required: true },
	icon: { type: String, default: "apps" },
	// "tile": small icon square beside the title (Shortcuts, Layouts, Onboarding)
	// "cover": colored header band with large icon (Banners)
	variant: { type: String, default: "tile" },
	canDuplicate: { type: Boolean, default: true },
});
const emit = defineEmits(["open", "duplicate"]);

const isPublished = computed(() => props.item.status === "Published");
</script>

<template>
	<article
		class="dmh-card"
		:class="`dmh-card--${variant}`"
		tabindex="0"
		@click="emit('open', item)"
		@keydown.enter.self="emit('open', item)"
	>
		<div v-if="variant === 'cover'" class="dmh-card__cover" :style="{ background: item.color || '#14304a' }">
			<AppIcon :name="icon" :size="60" class="dmh-card__cover-icon" />
			<span class="dmh-status dmh-status--solid">{{ __(item.status) }}</span>
		</div>

		<div class="dmh-card__body">
			<header class="dmh-card__head">
				<span v-if="variant === 'tile'" class="dmh-card__tile">
					<AppIcon :name="icon" :size="22" />
				</span>
				<div class="dmh-card__titles">
					<h3 class="dmh-card__title" :title="item.title">{{ item.title }}</h3>
					<p class="dmh-card__key" :title="item.key">{{ item.key }}</p>
				</div>
				<span
					v-if="variant === 'tile'"
					class="dmh-status"
					:class="isPublished ? 'dmh-status--published' : 'dmh-status--draft'"
				>
					{{ __(item.status) }}
				</span>
			</header>

			<ul class="dmh-card__tags">
				<li v-for="tag in item.tags" :key="tag" class="dmh-chip">{{ tag }}</li>
			</ul>

			<footer class="dmh-card__foot">
				<div class="dmh-card__meta">
					<span>{{ __("{0}/{1} published", [item.published, item.total]) }}</span>
					<time class="dmh-card__date" :datetime="item.updatedAt">{{ formatDateTime(item.updatedAt) }}</time>
				</div>
				<button v-if="canDuplicate" type="button" class="dmh-text-btn" @click.stop="emit('duplicate', item)">
					<AppIcon name="copy" :size="16" />
					{{ __("Duplicate") }}
				</button>
			</footer>
		</div>
	</article>
</template>

<style>
.dmh-card {
	display: flex;
	flex-direction: column;
	min-width: 0;
	overflow: hidden;
	background: #fff;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
	box-shadow: 0 1px 3px rgba(16, 24, 40, 0.06);
	cursor: pointer;
	transition: box-shadow 0.15s ease, transform 0.15s ease, border-color 0.15s ease;
}

.dmh-card:hover {
	border-color: #d4d7dc;
	box-shadow: 0 6px 18px rgba(16, 24, 40, 0.1);
	transform: translateY(-1px);
}

.dmh-card:focus-visible {
	outline: 2px solid var(--dmh-primary);
	outline-offset: 2px;
}

/* cover variant */
.dmh-card__cover {
	position: relative;
	display: flex;
	align-items: center;
	height: 150px;
	padding: 0 20px;
	color: #fff;
}

.dmh-card__cover-icon {
	opacity: 0.95;
}

.dmh-card__cover .dmh-status {
	position: absolute;
	right: 20px;
	bottom: 22px;
}

/* body */
.dmh-card__body {
	display: flex;
	flex: 1;
	flex-direction: column;
	gap: 14px;
	padding: 16px 16px 12px;
}

.dmh-card__head {
	display: flex;
	align-items: flex-start;
	gap: 10px;
	min-width: 0;
}

.dmh-card__tile {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	flex-shrink: 0;
	width: 40px;
	height: 40px;
	margin-top: 2px;
	border-radius: 6px;
	background: var(--dmh-primary-soft);
	color: var(--dmh-primary);
}

.dmh-card__titles {
	flex: 1;
	min-width: 0;
}

.dmh-card__title {
	margin: 0;
	overflow: hidden;
	font-size: 20px;
	font-weight: 500;
	line-height: 1.3;
	color: var(--dmh-text);
	white-space: nowrap;
	text-overflow: ellipsis;
}

.dmh-card__key {
	margin: 4px 0 0;
	overflow: hidden;
	font-size: 13.5px;
	color: var(--dmh-muted);
	white-space: nowrap;
	text-overflow: ellipsis;
}

.dmh-card__tags {
	display: flex;
	flex-wrap: wrap;
	gap: 8px;
	margin: 0;
	padding: 0;
	list-style: none;
}

.dmh-card__foot {
	display: grid;
	gap: 4px;
	margin-top: auto;
}

.dmh-card__meta {
	display: flex;
	align-items: baseline;
	justify-content: space-between;
	gap: 8px;
	font-size: 14px;
	color: var(--dmh-muted);
}

.dmh-card__date {
	font-size: 12px;
	color: #4b5563;
	white-space: nowrap;
}

/* shared atoms */
.dmh-chip {
	display: inline-flex;
	align-items: center;
	height: 26px;
	padding: 0 10px;
	font-size: 12px;
	color: #374151;
	background: #e9eaec;
	border-radius: 6px;
	white-space: nowrap;
}

.dmh-status {
	display: inline-flex;
	align-items: center;
	flex-shrink: 0;
	height: 24px;
	margin-top: 8px;
	padding: 0 9px;
	font-size: 12px;
	border-radius: 6px;
	white-space: nowrap;
}

.dmh-status--draft {
	color: #374151;
	background: #eef0f2;
}

.dmh-status--published {
	color: #17805a;
	background: #e3f3ec;
}

.dmh-status--solid {
	margin: 0;
	color: #fff;
	background: #17654f;
}

.dmh-text-btn {
	display: inline-flex;
	align-items: center;
	align-self: flex-start;
	gap: 8px;
	padding: 6px 10px;
	font-size: 12.5px;
	font-weight: 600;
	letter-spacing: 0.08em;
	text-transform: uppercase;
	color: #1f2937;
	background: transparent;
	border: 0;
	border-radius: 6px;
	cursor: pointer;
}

.dmh-text-btn:hover {
	background: #f1f2f4;
}

.dmh-text-btn:focus-visible {
	outline: 2px solid var(--dmh-primary);
}
</style>
