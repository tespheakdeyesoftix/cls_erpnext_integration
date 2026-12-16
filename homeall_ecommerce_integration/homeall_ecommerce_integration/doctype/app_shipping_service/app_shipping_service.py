# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingService(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		business_profile: DF.Link
		is_enabled: DF.Check
		is_synced: DF.Check
		lead_time_description: DF.Data | None
		max_package_weight_kg: DF.Float
		minimum_billable_weight_kg: DF.Float
		photo: DF.AttachImage | None
		provider: DF.Link
		service_code: DF.Data
		service_name: DF.Data
		supports_sold_chain: DF.Check
		uses_volumetric_weight: DF.Check
		volumetric_divisor_override: DF.Float
		weight_rounding_increment_kg: DF.Float
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Service"

	def on_update(self):
		self.is_synced = 0

