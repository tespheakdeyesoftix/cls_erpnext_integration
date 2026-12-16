# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingClass(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		allow_same_class_mix: DF.Check
		business_profile: DF.Link
		class_name: DF.Data | None
		handling_notes: DF.SmallText | None
		is_enabled: DF.Check
		is_fragile: DF.Check
		is_synced: DF.Check
		package_group: DF.Link
		requires_cold_chain: DF.Check
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Class"


	def on_update(self):
		self.is_synced = 0
