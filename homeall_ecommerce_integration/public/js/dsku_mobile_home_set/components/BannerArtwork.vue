<script setup>
import AppIcon from "./AppIcon.vue";

// One artwork in the shape its template has in the app. The parent sets --u, the size of one unit of the
// 390-wide reference screen.
defineProps({
	// An entry of BANNER_STYLES
	template: { type: Object, required: true },
	src: { type: String, default: "" },
	ads: { type: Boolean, default: false },
	// Shows an icon while there is no image.
	placeholder: { type: Boolean, default: false },
});
const emit = defineEmits(["size"]);

const onLoad = ({ target }) => emit("size", { width: target.naturalWidth, height: target.naturalHeight });
</script>

<template>
	<span
		class="dmh-art"
		:class="`dmh-art--${template.value}`"
		:style="{ width: `calc(${template.width} * var(--u))`, height: `calc(${template.height} * var(--u))` }"
	>
		<img v-if="src" :src="src" alt="" @load="onLoad" />
		<AppIcon v-else-if="placeholder" name="image" :size="32" />
		<span v-if="ads" class="dmh-art__ads">{{ __("Ads") }}</span>
	</span>
</template>

<style>
.dmh-art {
	position: relative;
	display: flex;
	flex-shrink: 0;
	align-items: center;
	justify-content: center;
	overflow: hidden;
	color: #9ca3af;
	background: #dfe3e6;
}

/* The whole image, as in the app: a wrong shape shows as empty space. */
.dmh-art img {
	width: 100%;
	height: 100%;
	object-fit: contain;
}

.dmh-art--classic_banner,
.dmh-art--slim_strip,
.dmh-art--two_offers,
.dmh-art--voucher_ticket {
	border-radius: calc(12 * var(--u));
}

/* Cutouts at 63% of the ticket's width, at the top and bottom edge. */
.dmh-art--voucher_ticket {
	mask-image: radial-gradient(circle calc(9 * var(--u)) at 63% 0, transparent 97%, #000),
		radial-gradient(circle calc(9 * var(--u)) at 63% 100%, transparent 97%, #000);
	mask-composite: intersect;
}

.dmh-art__ads {
	position: absolute;
	top: calc(8 * var(--u));
	left: calc(8 * var(--u));
	padding: 1px 5px;
	font-size: 9px;
	font-weight: 600;
	line-height: 1.4;
	color: #fff;
	background: rgba(0, 0, 0, 0.55);
	border-radius: 3px;
}
</style>
