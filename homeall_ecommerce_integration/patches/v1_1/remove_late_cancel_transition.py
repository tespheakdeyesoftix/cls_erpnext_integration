import frappe

from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.homeall_market_order.homeall_market_order import (
	WORKFLOW_STATES,
)
from homeall_ecommerce_integration.patches.v1_1.create_market_order_workflow import WORKFLOW


def execute():
	"""Remove Cancel from orders that are out for delivery, because Supabase refuses that change."""
	if not frappe.db.exists("Workflow", WORKFLOW):
		return

	late_cancel = (WORKFLOW_STATES["out_for_delivery"], WORKFLOW_STATES["cancelled"])
	workflow = frappe.get_doc("Workflow", WORKFLOW)
	transitions = [row for row in workflow.transitions if (row.state, row.next_state) != late_cancel]
	if len(transitions) == len(workflow.transitions):
		return

	workflow.set("transitions", transitions)
	workflow.save(ignore_permissions=True)
