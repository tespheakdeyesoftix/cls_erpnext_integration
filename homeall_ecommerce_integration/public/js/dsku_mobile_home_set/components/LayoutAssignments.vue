<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import AppIcon from "./AppIcon.vue";

// `store` is the object returned by useLayoutAssignments().
const props = defineProps({
	store: { type: Object, required: true },
});
const emit = defineEmits(["changed"]);

const audience = ref("global");
const layoutId = ref("");
const user = ref(null); // {id, label}
const userText = ref("");
const results = ref(null); // null until a search has finished
let searchTimer = null;
let searchId = 0;

const assignments = computed(() => props.store.assignments.value);
const layouts = computed(() => props.store.layouts.value);
const audienceLabel = (value) => __(props.store.audiences.value[value] || value);

// What the chosen audience has now.
const current = computed(() =>
	assignments.value.find(
		(a) =>
			a.thisScreen &&
			a.audience === audience.value &&
			(audience.value !== "user" || a.userId === user.value?.id)
	)
);
const canAssign = computed(
	() =>
		!!layoutId.value &&
		(audience.value !== "user" || !!user.value) &&
		current.value?.layoutId !== layoutId.value &&
		!props.store.busy.value
);

onMounted(() => {
	if (!props.store.loaded.value) props.store.load();
});
onUnmounted(() => {
	clearTimeout(searchTimer);
	searchId++;
});

watch(
	layouts,
	(list) => {
		if (!list.some((l) => l.id === layoutId.value)) layoutId.value = list[0]?.id || "";
	},
	{ immediate: true }
);

function onUserInput() {
	user.value = null;
	results.value = null;
	clearTimeout(searchTimer);
	const id = ++searchId; // an older search that answers late is ignored
	const text = userText.value.trim();
	if (text.length < 2) return;
	searchTimer = setTimeout(async () => {
		try {
			const found = await props.store.searchUsers(text);
			if (id === searchId) results.value = found;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
		}
	}, 300);
}

function chooseUser(found) {
	searchId++;
	user.value = found;
	userText.value = found.label;
	results.value = null;
}

function describe(value, userLabel) {
	const label = value === "user" ? userLabel : audienceLabel(value);
	return frappe.utils.escape_html(label);
}

function confirmAssign() {
	const layout = layouts.value.find((l) => l.id === layoutId.value);
	const args = [audience.value, layout.id, user.value?.id];
	frappe.confirm(
		__("Show “{0}” to {1}? This changes the mobile app straight away.", [
			frappe.utils.escape_html(layout.name),
			describe(audience.value, user.value?.label),
		]),
		async () => {
			if (await props.store.assign(...args)) emit("changed", __("Layout assigned"));
		}
	);
}

function confirmRemove(assignment) {
	frappe.confirm(
		__("Remove the assignment for {0}? This changes the mobile app straight away.", [
			describe(assignment.audience, assignment.userLabel),
		]),
		async () => {
			if (await props.store.remove(assignment.id)) emit("changed", __("Assignment removed"));
		}
	);
}
</script>

<template>
	<section class="dmh-panel">
		<header class="dmh-panel__head">
			<div>
				<h3>{{ __("Assign a published DSKU Home layout") }}</h3>
				<p>{{ __("Choose who sees which layout. Changes are live straight away.") }}</p>
			</div>
		</header>

		<div v-if="!store.loaded.value" class="dmh-items-empty">
			<template v-if="store.failed.value && !store.busy.value">
				<p>{{ __("Could not load the assignments from Supabase.") }}</p>
				<button type="button" class="dmh-btn dmh-btn--outline dmh-btn--sm" @click="store.load()">{{ __("Try again") }}</button>
			</template>
			<template v-else>{{ __("Loading…") }}</template>
		</div>

		<template v-else>
			<form class="dmh-assign" @submit.prevent="canAssign && confirmAssign()">
				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Audience") }}</span>
					<select v-model="audience" class="dmh-input">
						<option v-for="(label, value) in store.audiences.value" :key="value" :value="value">{{ __(label) }}</option>
					</select>
				</label>

				<div v-if="audience === 'user'" class="dmh-field dmh-assign__user">
					<label class="dmh-field__label" for="dmh-assign-user">{{ __("User") }} <em>*</em></label>
					<input
						id="dmh-assign-user"
						v-model="userText"
						class="dmh-input"
						type="search"
						autocomplete="off"
						:placeholder="__('Search name, username or phone')"
						@input="onUserInput"
						@keydown.esc="results = null"
					/>
					<div v-if="results" class="dmh-assign__results">
						<button v-for="found in results" :key="found.id" type="button" @click="chooseUser(found)">
							{{ found.label }} <span class="dmh-field__help">{{ found.detail }}</span>
						</button>
						<p v-if="!results.length">{{ __("No active DSKU user found") }}</p>
					</div>
				</div>

				<label class="dmh-field">
					<span class="dmh-field__label">{{ __("Layout") }}</span>
					<select v-model="layoutId" class="dmh-input">
						<option v-for="layout in layouts" :key="layout.id" :value="layout.id">{{ layout.name }}</option>
					</select>
				</label>

				<button type="submit" class="dmh-btn dmh-btn--primary" :disabled="!canAssign">{{ __("Assign") }}</button>
			</form>
			<p v-if="current && current.layoutId === layoutId" class="dmh-field__help dmh-assign__note">
				{{ __("This audience already has this layout.") }}
			</p>

			<div class="dmh-assign__scroll">
				<table class="dmh-assign__table">
					<thead>
						<tr>
							<th>{{ __("Audience") }}</th>
							<th>{{ __("User") }}</th>
							<th>{{ __("App screen") }}</th>
							<th>{{ __("Layout") }}</th>
							<th><span class="sr-only">{{ __("Actions") }}</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="a in assignments" :key="a.id" :class="{ 'is-other': !a.thisScreen }">
							<td>{{ audienceLabel(a.audience) }}</td>
							<td>{{ a.userLabel || "—" }}</td>
							<td><code>{{ a.screen }}</code></td>
							<td>{{ a.layoutName || "—" }}</td>
							<td class="dmh-assign__action">
								<button
									v-if="a.thisScreen && a.audience !== 'global'"
									type="button"
									class="dmh-icon-btn is-danger"
									:disabled="store.busy.value"
									:aria-label="__('Remove assignment')"
									:title="__('Remove assignment')"
									@click="confirmRemove(a)"
								>
									<AppIcon name="delete" :size="18" />
								</button>
							</td>
						</tr>
						<tr v-if="!assignments.length">
							<td colspan="5">{{ __("No assignments yet") }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p v-if="assignments.some((a) => !a.thisScreen)" class="dmh-field__help dmh-assign__note">
				{{ __("Greyed rows belong to another app screen and cannot be changed here.") }}
			</p>
		</template>
	</section>
</template>

<style>
.dmh-assign {
	display: grid;
	grid-template-columns: repeat(auto-fit, minmax(200px, 260px));
	align-items: end;
	gap: 14px 16px;
}

.dmh-assign .dmh-btn {
	justify-self: start;
}

.dmh-assign__user {
	position: relative;
}

.dmh-assign__user label {
	margin: 0;
}

.dmh-assign__results {
	position: absolute;
	top: 100%;
	right: 0;
	left: 0;
	z-index: 4; /* below the sticky toolbar (5) */
	display: grid;
	max-height: 260px;
	margin-top: 4px;
	overflow-y: auto;
	background: #fff;
	border: 1px solid var(--dmh-border);
	border-radius: 6px;
	box-shadow: 0 6px 18px rgba(16, 24, 40, 0.12);
}

.dmh-assign__results button {
	padding: 8px 10px;
	font-size: 13px;
	color: var(--dmh-text);
	text-align: left;
	background: transparent;
	border: 0;
	cursor: pointer;
}

.dmh-assign__results button:hover,
.dmh-assign__results button:focus-visible {
	background: var(--dmh-primary-soft);
	outline: none;
}

.dmh-assign__results p {
	margin: 0;
	padding: 10px;
	font-size: 13px;
	color: var(--dmh-muted);
}

.dmh-assign__note {
	margin: 0;
}

.dmh-assign__scroll {
	overflow-x: auto;
}

.dmh-assign__table {
	width: 100%;
	font-size: 13px;
	border-collapse: collapse;
}

.dmh-assign__table th,
.dmh-assign__table td {
	height: 44px;
	padding: 6px 10px;
	text-align: left;
	border-bottom: 1px solid var(--dmh-border);
}

.dmh-assign__table th {
	font-weight: 600;
}

.dmh-assign__table tr.is-other {
	color: var(--dmh-muted);
}

.dmh-assign__table .dmh-assign__action {
	width: 48px;
	text-align: right;
}
</style>
