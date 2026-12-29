import { ref } from "vue";

const MODULE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.layout_assignments";

// Which audience sees which published layout. Unlike the blocks these have no draft: each change is live.
export function useLayoutAssignments() {
	const assignments = ref([]);
	const audiences = ref({}); // {value: label}
	const layouts = ref([]); // the published layouts of this screen
	const busy = ref(false);
	const loaded = ref(false);
	const failed = ref(false);

	// Every endpoint here returns the whole tab. Resolves true when the server accepted the call.
	async function call(method, type, args) {
		if (busy.value) return false;
		busy.value = true;
		try {
			const { message } = await frappe.call({ method: `${MODULE}.${method}`, type, args });
			assignments.value = message.assignments;
			audiences.value = message.audiences;
			layouts.value = message.layouts;
			loaded.value = true;
			failed.value = false;
			return true;
		} catch (e) {
			// frappe.call has already shown the server's error message.
			console.error(e);
			failed.value = true;
			return false;
		} finally {
			busy.value = false;
		}
	}

	async function searchUsers(text) {
		const { message } = await frappe.call({ method: `${MODULE}.search_users`, type: "GET", args: { text } });
		return message;
	}

	return {
		assignments,
		audiences,
		layouts,
		busy,
		loaded,
		failed,
		load: () => call("get_assignments", "GET"),
		assign: (audience, layoutId, userId) =>
			call("set_assignment", "POST", { audience, layout_id: layoutId, user_id: userId }),
		remove: (id) => call("remove_assignment", "POST", { id }),
		searchUsers,
	};
}
