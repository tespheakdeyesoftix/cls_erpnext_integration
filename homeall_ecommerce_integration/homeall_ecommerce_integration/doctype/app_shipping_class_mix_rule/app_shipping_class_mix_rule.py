# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingClassMixRule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		allow_mix: DF.Check
		business_profile: DF.Link
		class_a: DF.Link | None
		class_b: DF.Link | None
		is_enabled: DF.Check
		is_synced: DF.Check
		max_combined_weight_kg: DF.Float
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Class Mix Rule"


	def on_update(self):
		self.is_synced = 0