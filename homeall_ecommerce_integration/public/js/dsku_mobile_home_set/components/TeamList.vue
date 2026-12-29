<script setup>
import { formatDateTime, initials } from "../utils";

defineProps({
	members: { type: Array, required: true },
});
</script>

<template>
	<div class="dmh-team">
		<div class="dmh-team__row dmh-team__row--head" role="row">
			<span>{{ __("Member") }}</span>
			<span>{{ __("Role") }}</span>
			<span>{{ __("Status") }}</span>
			<span class="dmh-team__right">{{ __("Last active") }}</span>
		</div>
		<div v-for="member in members" :key="member.id" class="dmh-team__row" role="row">
			<span class="dmh-team__person">
				<span class="dmh-team__avatar">{{ initials(member.title) }}</span>
				<span class="dmh-team__names">
					<span class="dmh-team__name">{{ member.title }}</span>
					<span class="dmh-team__email">{{ member.key }}</span>
				</span>
			</span>
			<span><span class="dmh-chip">{{ __(member.role) }}</span></span>
			<span>
				<span
					class="dmh-status"
					:class="member.status === 'Active' ? 'dmh-status--published' : 'dmh-status--draft'"
				>
					{{ __(member.status) }}
				</span>
			</span>
			<span class="dmh-team__right dmh-team__date">{{ formatDateTime(member.lastActive) }}</span>
		</div>
	</div>
</template>

<style>
.dmh-team {
	overflow: hidden;
	background: #fff;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
	box-shadow: 0 1px 3px rgba(16, 24, 40, 0.06);
}

.dmh-team__row {
	display: grid;
	grid-template-columns: minmax(0, 2.4fr) 1fr 1fr 1.2fr;
	align-items: center;
	gap: 16px;
	padding: 12px 20px;
	border-top: 1px solid var(--dmh-border);
}

.dmh-team__row--head {
	padding-block: 10px;
	font-size: 12px;
	font-weight: 600;
	letter-spacing: 0.04em;
	text-transform: uppercase;
	color: var(--dmh-muted);
	background: #fafafa;
	border-top: 0;
}

.dmh-team__row .dmh-status {
	margin-top: 0;
}

.dmh-team__person {
	display: flex;
	align-items: center;
	gap: 12px;
	min-width: 0;
}

.dmh-team__avatar {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	flex-shrink: 0;
	width: 36px;
	height: 36px;
	font-size: 13px;
	font-weight: 600;
	color: #fff;
	background: var(--dmh-primary);
	border-radius: 50%;
}

.dmh-team__names {
	display: grid;
	min-width: 0;
}

.dmh-team__name {
	font-size: 14px;
	font-weight: 500;
	color: var(--dmh-text);
}

.dmh-team__email {
	overflow: hidden;
	font-size: 12.5px;
	color: var(--dmh-muted);
	white-space: nowrap;
	text-overflow: ellipsis;
}

.dmh-team__right {
	text-align: right;
}

.dmh-team__date {
	font-size: 12.5px;
	color: #4b5563;
}

@media (max-width: 640px) {
	.dmh-team__row {
		grid-template-columns: minmax(0, 1fr) auto;
	}

	.dmh-team__row > :nth-child(3),
	.dmh-team__row > :nth-child(4) {
		display: none;
	}
}
</style>
