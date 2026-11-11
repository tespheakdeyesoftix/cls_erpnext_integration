# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppItemShippingProfile(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		gross_weight_kg: DF.Float
		height_cm: DF.Float
		length_cm: DF.Float
		packing_mode: DF.Literal["Needs Outer Package", "Ships As Is"]
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		preferred_package_type: DF.Link | None
		shipping_class: DF.Link | None
		unit: DF.Link
		units_per_package: DF.Float
		width_cm: DF.Float
	# end: auto-generated types

	_DOCTYPE_NAME = "App Item Shipping Profile"
