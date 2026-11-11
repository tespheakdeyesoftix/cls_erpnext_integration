# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppShippingZone(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF
		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_shipping_zone_location.app_shipping_zone_location import AppShippingZoneLocation

		business_profile: DF.Link
		code: DF.Data
		is_enabled: DF.Check
		is_group: DF.Check
		is_synced: DF.Check
		level: DF.Literal["Country", "Province", "District", "Commune", "Village"]
		lft: DF.Int
		locations: DF.Table[AppShippingZoneLocation]
		old_parent: DF.Link | None
		parent_app_shipping_zone: DF.Link | None
		rgt: DF.Int
		zone_name: DF.Data
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Zone"


	def on_update(self):
		self.is_synced = 0