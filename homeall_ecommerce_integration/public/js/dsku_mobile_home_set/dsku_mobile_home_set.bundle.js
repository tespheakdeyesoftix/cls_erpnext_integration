import { createApp } from "vue";
import App from "./App.vue";

class DskuMobileHomeSetPage {
	constructor({ wrapper, page = null }) {
		this.wrapper = wrapper;
		this.page = page;
		this.app = null;
		this.mount();
	}

	mount() {
		this.app = createApp(App, { page: this.page });
		this.app.config.globalProperties.frappe = window.frappe;
		this.app.config.globalProperties.__ = window.__;
		this.app.mount(this.wrapper.get ? this.wrapper.get(0) : this.wrapper);
	}

	destroy() {
		this.app?.unmount();
		this.app = null;
	}
}

frappe.provide("frappe.ui");
frappe.ui.DskuMobileHomeSetPage = DskuMobileHomeSetPage;

export default DskuMobileHomeSetPage;
