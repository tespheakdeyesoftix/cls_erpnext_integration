from frappe.model.utils import is_virtual_doctype


class VirtualDocTypeWorkflowMixin:
	"""Let a Workflow govern a virtual DocType, such as Homeall Market Order."""

	def update_default_workflow_status(self):
		# Frappe fills empty states with an UPDATE on the DocType's table. A virtual DocType has none.
		if is_virtual_doctype(self.document_type):
			return
		super().update_default_workflow_status()
