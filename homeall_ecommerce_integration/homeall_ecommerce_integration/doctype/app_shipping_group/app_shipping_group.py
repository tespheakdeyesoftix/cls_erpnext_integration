# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingGroup(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		business_profile: DF.Link
		group_name: DF.Data | None
		handling_family: DF.Literal["General Goods", "Fragile", "Food", "Liquid", "Heavy Goods", "Oversized", "Documents"]
		is_enabled: DF.Check
		is_synced: DF.Check
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Group"

	def on_update(self):
		self.is_synced = 0