<script setup>
import { onMounted } from "vue";
import { useHost } from "@framework/ui/island";

// Desk hands these down and updates them in place. `route` is the URL segments
// after the page name, and `query` its parameters. A route change re-renders
// this component instead of re-mounting the island.
defineProps({
	route: { type: Array, default: () => [] },
	query: { type: Object, default: () => ({}) },
});

// The page header belongs to the host, and the island reports what it should
// say. Desk writes `title` into the breadcrumb and the browser tab, and turns
// each action into a page menu row. An action is { label, icon? } plus either
// an onClick or an href.
// See ui/island/decisions/0010-a-page-island-reports-title-and-actions.md
const emit = defineEmits(["title", "actions"]);

// Desk's ambient context: locale, timezone, user, theme, and `navigate` for a
// desk route. Every field is optional, so this component still renders where
// nothing provides it, such as in a unit test.
const host = useHost();

// The page's title when it was created. It is a plain string, and `{{ }}` below
// renders it as text, so it stays data wherever it is used.
const title = "test vue page";

onMounted(() => {
	emit("title", title);
	emit("actions", []);
});

// Data needs no bootstrapping. frappe-ui resources work here as long as each is
// given the fetcher, the way every @framework/ui component does it:
//
//   import { createResource, frappeRequest } from "frappe-ui";
//
//   const users = createResource({
//       url: "frappe.client.get_list",
//       params: { doctype: "User", fields: ["name"] },
//       resourceFetcher: frappeRequest,
//       auto: true,
//   });
</script>

<template>
	<div class="h-full overflow-y-auto p-5">
		<h1 class="text-lg font-semibold text-ink-gray-9">{{ title }}</h1>
		<p class="mt-2 text-sm text-ink-gray-7">
			This page is drawn by an island. Edit this file, save, and it reloads.
		</p>
		<p v-if="route.length" class="mt-2 text-sm text-ink-gray-6">
			Route below the page: {{ route.join("/") }}
		</p>
		<p v-if="host.user" class="mt-2 text-sm text-ink-gray-6">Signed in as {{ host }}</p>
		<p>Hello Vue</p>
		<p>Hello Vue</p>
		<p>Hello Vue</p>
		<p>Hello Vue</p>
		<p>Hello Vue</p>
		<p>Hello Vue</p>
	</div>
</template>
