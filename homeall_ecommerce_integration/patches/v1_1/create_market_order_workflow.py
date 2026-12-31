import frappe

from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.homeall_market_order.homeall_market_order import (
	WORKFLOW_STATES,
)

WORKFLOW = "Homeall Market Order Workflow"
ROLE = "Sales User"
STYLES = {
	"pending": "Warning",
	"accepted": "Primary",
	"rejected": "Danger",
	"processing": "Info",
	"out_for_delivery": "Info",
	"delivered": "Success",
	"completed": "Success",
	"cancelled": "Inverse",
}
TRANSITIONS = {
	"pending": ("accepted", "rejected", "cancelled"),
	"accepted": ("processing", "cancelled"),
	"processing": ("out_for_delivery", "cancelled"),
	"out_for_delivery": ("delivered", "cancelled"),
	"delivered": ("completed",),
}


def execute():
	"""Create the order workflow. An existing one is kept, because users may have changed it."""
	if frappe.db.exists("Workflow", WORKFLOW):
		return

	for status, state in WORKFLOW_STATES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": STYLES[status]}
			).insert(ignore_permissions=True)
		# Each action is named after the state it leads to
		if not frappe.db.exists("Workflow Action Master", state):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": state}).insert(
				ignore_permissions=True
			)

	frappe.get_doc(get_workflow()).insert(ignore_permissions=True)


def get_workflow() -> dict:
	return {
		"doctype": "Workflow",
		"workflow_name": WORKFLOW,
		"document_type": "Homeall Market Order",
		"workflow_state_field": "workflow_state",
		"is_active": 1,
		"override_status": 1,  # the list keeps its own status labels and colours
		"send_email_alert": 0,
		"states": [
			{"state": state, "doc_status": "0", "allow_edit": ROLE} for state in WORKFLOW_STATES.values()
		],
		"transitions": [
			{
				"state": WORKFLOW_STATES[status],
				"action": WORKFLOW_STATES[next_status],
				"next_state": WORKFLOW_STATES[next_status],
				"allowed": ROLE,
				"allow_self_approval": 1,
			}
			for status, next_statuses in TRANSITIONS.items()
			for next_status in next_statuses
		],
	}
