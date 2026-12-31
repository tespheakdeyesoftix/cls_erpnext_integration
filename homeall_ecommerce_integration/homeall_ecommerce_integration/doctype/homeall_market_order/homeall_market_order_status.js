// Shared by the form and list scripts through an include. Same labels as public/js/online_order/utils.js.
frappe.provide("homeall.market_order");

homeall.market_order.status_labels = {
	order_placed: "បានដាក់ការបញ្ជាទិញ",
	pending: "កំពុងរង់ចាំ",
	accepted: "ទទួលការកុម្ម៉ង",
	rejected: "បដិសេធការកុម្ម៉ង",
	processing: "កំពុងរៀបចំ",
	out_for_delivery: "កំពុងដឹកជញ្ជូន",
	delivered: "បានប្រគល់",
	completed: "បានបញ្ចប់",
	cancelled: "បានលុបចោល",
	paid: "បានបង់ប្រាក់",
	unpaid: "មិនទាន់បង់",
	failed: "បរាជ័យ",
	expired: "ផុតកំណត់",
	refunded: "បានសងប្រាក់",
	pay_on_delivery: "បង់ពេលទទួលទំនិញ",
	synced: "បានធ្វើសមកាលកម្ម",
};

homeall.market_order.status_colors = {
	pending: "orange",
	accepted: "blue",
	rejected: "red",
	processing: "purple",
	out_for_delivery: "cyan",
	delivered: "green",
	completed: "green",
	cancelled: "gray",
};

homeall.market_order.status_fields = ["status", "payment_status", "erp_sync_status"];

homeall.market_order.status_label = (status) =>
	homeall.market_order.status_labels[status] || status || "";

// Turn the "a\nb" options of a Select field into options that show their labels.
homeall.market_order.labelled_options = (options) =>
	(typeof options === "string" ? options.split("\n") : options).map((option) =>
		typeof option === "string"
			? { value: option, label: homeall.market_order.status_label(option) }
			: option
	);
