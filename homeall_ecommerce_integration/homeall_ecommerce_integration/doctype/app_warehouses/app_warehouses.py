# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AppWarehouses(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		business_profile: DF.Link | None
		is_enabled: DF.Check
		is_synced: DF.Check
		warehouse_name: DF.Data | None
	# end: auto-generated types

	_DOCTYPE_NAME = "App Warehouses"


	def on_update(self):
		self.is_synced = 0