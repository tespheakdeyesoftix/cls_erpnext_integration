// Run with: node --test test_homeall_market_order.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const read = (name) => readFileSync(new URL(name, import.meta.url), "utf8");
const render = (name) =>
	read(name).replace(/{% include ".*\/([^/]+)" %}/, (_match, file) => read(file));

function setup(doc) {
	const state = { alerts: [], dialogs: [], options: {}, frozen: 1, can_read: true, requests: [] };
	const context = vm.createContext({ __: (text, args = []) => args.reduce((t, a, i) => t.replace(`{${i}}`, a), text) });
	context.frappe = {
		listview_settings: {},
		provide: (path) =>
			path.split(".").reduce((parent, key) => (parent[key] ??= {}), context),
		ui: {
			form: { on: (_doctype, events) => (state.events = events) },
			Dialog: class {
				constructor(options) {
					Object.assign(this, options);
					state.dialogs.push(this);
				}
				show() {}
				hide() {
					this.onhide();
				}
			},
		},
		form: {
			formatters: {
				Code: (value) => `<pre>${value}</pre>`,
				Datetime: (value) => `at ${value}`,
			},
		},
		xcall: (...args) =>
			new Promise((resolve, reject) => state.requests.push({ args, resolve, reject })),
		model: { can_read: () => state.can_read },
		utils: {
			escape_html: (text) => text.replaceAll("<", "&lt;"),
			get_form_link: (doctype, name) => `<a href="${doctype}/${name}">${name}</a>`,
		},
		dom: { freeze: () => state.frozen++, unfreeze: () => state.frozen-- },
		show_alert: (options) => state.alerts.push(options),
	};
	const meta = JSON.parse(read("homeall_market_order.json"));
	const fields = Object.fromEntries(meta.fields.map((df) => [df.fieldname, df]));
	const frm = {
		doc: { name: "order-1", ...doc },
		page: {
			set_indicator: (...args) => (state.indicator = args),
		},
		disable_save: () => (state.save_disabled = true),
		get_docfield: (name) => fields[name],
		get_field: (name) => fields[name] && { html: (html) => (state.timeline = html) },
		set_df_property: (name, property, value) => {
			fields[name][property] = value;
			if (property === "options") state.options[name] = value;
		},
	};
	return { context, state, frm, fields };
}

function open(doc) {
	const form = setup(doc);
	vm.runInContext(render("homeall_market_order.js"), form.context);
	form.state.events.refresh(form.frm);
	form.act = (status) => {
		form.frm.selected_workflow_action = form.context.homeall.market_order.status_label(status);
		const result = form.state.events.before_workflow_action(form.frm);
		return { result, dialog: form.state.dialogs.at(-1) };
	};
	return form;
}

test("the form disables save and shows the Khmer status", () => {
	const { state, context } = open({ status: "pending" });
	assert.ok(state.save_disabled);
	assert.deepEqual(state.indicator, [context.homeall.market_order.status_labels.pending, "orange"]);
});

test("accept asks first, sends the reason and announces the new invoice", async () => {
	const { state, frm, act } = open({ status: "pending" });
	const { result, dialog } = act("accepted");
	assert.match(dialog.fields[0].options, /draft Sales Invoice/);
	assert.equal(state.frozen, 0); // the dialog is usable

	dialog.primary_action({ reason: "Paid by phone" });
	await result;
	assert.equal(frm.doc.status_reason, "Paid by phone");
	assert.equal(state.frozen, 1); // frozen again while Frappe applies the action

	frm.doc.erp_order_number = "SINV-1";
	state.events.after_workflow_action(frm);
	assert.match(state.alerts[0].message, /SINV-1/);
});

test("closing the dialog stops the action", async () => {
	const { state, frm, act } = open({ status: "pending" });
	const { result, dialog } = act("rejected");
	dialog.hide();
	await assert.rejects(result, /cancelled/);
	assert.equal(frm.doc.status_reason, undefined);
	assert.equal(state.frozen, 1); // Frappe unfreezes once more itself
});

test("cancelling an invoiced order warns that the invoice stays and announces none", async () => {
	const { state, frm, act } = open({ status: "accepted", erp_order_number: "SINV-<1" });
	const { result, dialog } = act("cancelled");
	assert.match(dialog.fields[0].options, /SINV-&lt;1 will not be changed/);
	dialog.primary_action({ reason: "Out of stock" });
	await result;
	assert.equal(frm.doc.status_reason, "Out of stock");
	state.events.after_workflow_action(frm);
	assert.equal(state.alerts[0].message, "Order status updated");
	const next = act("processing");
	assert.equal(next.dialog.fields.length, 1);
	next.dialog.primary_action({});
	await next.result;
	assert.equal(frm.doc.status_reason, null);
});

test("only reject and cancel need a reason", async () => {
	const { context, act } = open({ status: "pending" });
	const required = [];
	for (const status of Object.keys(context.homeall.market_order.status_colors)) {
		const { result, dialog } = act(status);
		if (dialog.fields.find((df) => df.fieldname === "reason").reqd) required.push(status);
		dialog.hide();
		await assert.rejects(result, /cancelled/);
	}
	assert.deepEqual(required, ["rejected", "cancelled"]);
});

const format = ({ fields, frm }, fieldname) =>
	fields[fieldname].formatter(frm.doc[fieldname], fields[fieldname], {}, frm.doc);

const format_address = (address) =>
	format(open({ delivery_address_snapshot: JSON.stringify(address) }), "delivery_address_snapshot");

test("the invoice number links to the Sales Invoice for users who can read it", () => {
	const form = open({ erp_order_number: "SINV-<1" });
	assert.match(format(form, "erp_order_number"), /^<a href="Sales Invoice\/SINV-<1">/);
	form.state.can_read = false;
	assert.equal(format(form, "erp_order_number"), "SINV-&lt;1");
	assert.equal(format(open({}), "erp_order_number"), "");
});

test("the delivery address is a card without technical IDs", () => {
	const html = format_address({
		id: "address-id",
		price_list_id: "price-list-id",
		village_code: "village-code",
		recipient_name: "Sample Customer",
		label: "Home",
		is_default: true,
		phone: "+855 12 000 000",
		formatted_address: "Sample Commune, Sample District",
		address_line1: "Unused line",
		village: "Sample Village",
		commune: "Sample Commune",
		city: null,
		latitude: 11.5564,
		longitude: 104.9282,
	});
	for (const text of ["Sample Customer", "Home", "Default", "Sample Village", "Sample Commune, Sample"]) {
		assert.ok(html.includes(text), text);
	}
	assert.match(html, /href="tel:\+85512000000"/);
	assert.match(html, /maps\/search\/\?api=1&query=11\.5564,104\.9282" target="_blank" rel="noopener noreferrer"/);
	assert.doesNotMatch(html, /address-id|price-list-id|village-code|Unused line|City|null|undefined/);
	// Frappe's remove_script_and_style rewrites HTML that contains these tags
	assert.doesNotMatch(html, /<\s*(script|style|noscript|title|meta|base|head|link)/i);
});

test("an older address falls back to its address lines", () => {
	const html = format_address({ label: "Home", address_line1: "123 Sample Street", address_line2: "Floor 2" });
	assert.ok(html.includes("123 Sample Street, Floor 2"));
	assert.equal(html.split("Home").length, 2); // the label stands in for the name, once
	assert.doesNotMatch(html, /Village|Commune|Default|tel:|maps/);
});

test("address values are escaped", () => {
	const text = "<img src=x>";
	const html = format_address({
		recipient_name: text,
		label: `${text}2`,
		phone: text,
		formatted_address: text,
		delivery_note: text,
	});
	assert.doesNotMatch(html, /<img|tel:/); // a phone without digits is not a link
	assert.equal(html.split("&lt;img").length, 6);
});

test("the map link needs two numeric coordinates", () => {
	for (const [latitude, longitude] of [[null, 104], [11, undefined], ["", 104], ['1"onclick="x', 104]]) {
		const html = format_address({ recipient_name: "Sample Customer", latitude, longitude });
		assert.match(html, /delivery-address-card/);
		assert.doesNotMatch(html, /maps|onclick/);
	}
	assert.match(format_address({ latitude: 0, longitude: 104 }), /query=0,104"/);
});

test("an address that has nothing to show as a card stays as it is", () => {
	for (const value of ["{broken", "[1]", "null", "{}"]) {
		const form = open({ delivery_address_snapshot: value });
		assert.equal(format(form, "delivery_address_snapshot"), `<pre>${value}</pre>`);
	}
});

const ACCEPTED = {
	from_status: "pending",
	to_status: "accepted",
	changed_at: "2026-12-31T08:00:00+00:00",
	changed_by: "Staff",
	reason: null,
};
// Spread into an array of this context, because deepEqual also compares prototypes
const timeline = (form, status, history) => [
	...form.context.homeall.market_order
		.get_timeline(status, history, "2026-12-31 13:57:09")
		.map((step) => `${step.status}:${step.state}`),
];

test("the timeline shows what happened, the current status and what is left", () => {
	const form = open({ status: "pending" });
	assert.deepEqual(timeline(form, "pending", []), [
		"order_placed:done",
		"pending:current",
		"accepted:next",
		"processing:next",
		"out_for_delivery:next",
		"delivered:next",
		"completed:next",
	]);

	// Newest first, with the first status and a change that was saved twice
	const processing = { from_status: "accepted", to_status: "processing" };
	const history = [processing, ACCEPTED, ACCEPTED, { from_status: null, to_status: "pending" }];
	assert.deepEqual(timeline(form, "processing", history), [
		"order_placed:done",
		"accepted:done",
		"processing:current",
		"out_for_delivery:next",
		"delivered:next",
		"completed:next",
	]);
	assert.equal(history[0], processing); // the caller's list is not reversed
});

test("nothing is left after an order is closed", () => {
	const form = open({ status: "pending" });
	for (const status of ["rejected", "cancelled"]) {
		assert.deepEqual(timeline(form, status, [{ from_status: "pending", to_status: status }]), [
			"order_placed:done",
			`${status}:current`,
		]);
	}
	assert.equal(timeline(form, "completed", []).at(-1), "completed:current");
});

test("the Timeline tab loads the history and escapes it", async () => {
	const { state } = open({ status: "accepted", created_at: "2026-12-31 13:57:09" });
	assert.match(state.timeline, /Loading/);
	const [{ args, resolve }] = state.requests;
	assert.match(args[0], /orders\.get_order_status_history$/);
	assert.equal(args[1].order_id, "order-1");
	assert.equal(args[2], "GET");

	const text = "<img src=x>";
	const user_id = "00000000-0000-4000-8000-000000002020";
	resolve({
		status: "accepted",
		history: [
			{ ...ACCEPTED, changed_by: text, reason: text },
			{ from_status: "x", to_status: "pending", changed_by: user_id },
		],
	});
	await new Promise(setImmediate);
	assert.match(state.timeline, /at 2026-12-31 13:57:09/);
	assert.match(state.timeline, /at 2026-12-31T08:00:00\+00:00 · By &lt;img/);
	assert.equal(state.timeline.split("aria-current").length, 2);
	assert.doesNotMatch(state.timeline, /<img|undefined|null/);
	assert.ok(!state.timeline.includes(user_id));
});

test("a failed or late history request does not show the wrong timeline", async () => {
	const { state, frm } = open({ status: "pending" });
	state.events.refresh(frm); // for example after a Workflow action
	const [late, latest] = state.requests;
	latest.reject(new Error("offline"));
	await new Promise(setImmediate);
	assert.match(state.timeline, /Could not load the timeline/);
	late.resolve({ status: "pending", history: [] });
	await new Promise(setImmediate);
	assert.match(state.timeline, /Could not load the timeline/);
});

test("every status option has a label, in the form and in the list", () => {
	const { state, context } = open({ status: "pending" });
	for (const [name, options] of Object.entries(state.options)) {
		assert.ok(options.length > 1, name);
		assert.ok(options.every((option) => option.label !== option.value), name);
	}

	// The list script can be loaded after the form script
	vm.runInContext(render("homeall_market_order_list.js"), context);
	const settings = context.frappe.listview_settings["Homeall Market Order"];
	const field = { df: { options: "\npending\npaid" }, set_options: () => (field.updated = true) };
	settings.onload({ page: { fields_dict: { payment_status: field } } });
	assert.ok(field.updated);
	assert.equal(field.df.options[0].label, "");
	assert.equal(settings.formatters.payment_status("paid"), "បានបង់ប្រាក់");
	assert.equal(settings.get_indicator({ status: "rejected" })[1], "red");
});
