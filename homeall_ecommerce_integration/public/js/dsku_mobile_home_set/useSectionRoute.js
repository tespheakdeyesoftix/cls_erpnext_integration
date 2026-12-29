import { onMounted, onUnmounted, ref } from "vue";

// Keeps the active section in the URL hash (…/dsku-mobile-home-set#shortcut), so a browser refresh,
// a shared link and the back button all open the same section.
export function useSectionRoute(sections) {
	const fromHash = () => sections.find((s) => `#${s.hash}` === window.location.hash);
	const urlFor = (section) => `${window.location.pathname}${window.location.search}#${section.hash}`;

	const activeId = ref((fromHash() || sections[0]).id);

	function select(id) {
		const section = sections.find((s) => s.id === id);
		if (!section || id === activeId.value) return;
		// pushState, unlike setting location.hash, does not make the desk router render the page again.
		window.history.pushState(null, "", urlFor(section));
		activeId.value = id;
	}

	// Back, forward, or a hash typed in the address bar. A missing or unknown hash opens the first section.
	function sync() {
		const section = fromHash() || sections[0];
		activeId.value = section.id;
		if (window.location.hash !== `#${section.hash}`) {
			window.history.replaceState(window.history.state, "", urlFor(section));
		}
	}

	onMounted(() => {
		sync();
		window.addEventListener("hashchange", sync);
	});
	onUnmounted(() => window.removeEventListener("hashchange", sync));

	return { activeId, select };
}
