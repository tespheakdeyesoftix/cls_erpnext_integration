# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingProvider(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		business_profile: DF.Link
		is_enable: DF.Check
		is_synced: DF.Check
		photo: DF.AttachImage | None
		provider_name: DF.Data | None
		provider_type: DF.Literal["Own Fleet", "Third Party"]
		volumetric_divisor: DF.Float
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Provider"

	def on_update(self):
		self.is_synced = 0
		