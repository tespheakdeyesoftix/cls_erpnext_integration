# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

import json
import frappe
from frappe.model.document import Document


class AppShippingRateRule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amount: DF.Currency
		business_profile: DF.Link
		calculation_json: DF.JSON | None
		condictions_json: DF.JSON | None
		fee_family: DF.Literal["Base Delivery", "Weight", "Fragile Handling"]
		is_enabled: DF.Check
		is_synced: DF.Check
		method: DF.Literal["Fixed", "Per Kg", "Per Km", "Per Package", "Weight Tier", "Order Value Tier"]
		package_group: DF.Link | None
		package_type: DF.Link | None
		priority: DF.Int
		rate: DF.Currency
		rule_code: DF.Data | None
		rule_name: DF.Data | None
		scope: DF.Literal["Order", "Shipment", "Package Group", "Shipping Class", "Package"]
		service: DF.Link | None
		shipping_class: DF.Link | None
		stack_mode: DF.Literal["Exclusive", "Add", "Discount"]
		stage: DF.Literal["Base", "Surcharge", "Discount"]
		valid_from: DF.Date | None
		valid_to: DF.Date | None
		zone: DF.Link | None
	# end: auto-generated types

	_DOCTYPE_NAME = "App Shipping Rate Rule"


	def validate(self):
		calculation_json = json.loads(self.calculation_json )
		if self.rate:
			
			if not calculation_json.get("rate"):
				calculation_json["rate"] = self.rate
				self.calculation_json = calculation_json
		
		# auto add amount to json
		if self.amount:
			if not calculation_json.get("amount"):
				calculation_json["amount"] = self.amount
				self.calculation_json= calculation_json

	def on_update(self):
		self.is_synced = 0