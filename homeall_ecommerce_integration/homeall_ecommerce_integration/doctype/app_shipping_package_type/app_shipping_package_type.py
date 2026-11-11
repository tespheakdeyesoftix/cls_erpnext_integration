# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingPackageType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		business_profile: DF.Link
		inner_height_cm: DF.Float
		inner_length_cm: DF.Float
		inner_width_cm: DF.Float
		is_enabled: DF.Check
		is_synced: DF.Check
		max_weight_kg: DF.Float
		package_name: DF.Data
		packaging_cost: DF.Currency
		shipment_parcel_template: DF.Link | None
		tare_weight_kg: DF.Float
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Package Type"


	def on_update(self):
		self.is_synced = 0
