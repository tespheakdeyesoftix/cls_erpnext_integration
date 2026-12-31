# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class HomeallMarketOrderItem(Document):
	"""Read-only row of a Homeall Market Order. The parent loads and fills these rows."""

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		base_unit_price: DF.Currency
		cart_discount_amount: DF.Currency
		discount_amount: DF.Currency
		erp_item_code: DF.Data | None
		line_total: DF.Currency
		line_type: DF.Literal["purchased", "free"]
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		product_discount_amount: DF.Currency
		product_name: DF.Data | None
		quantity: DF.Float
		shipping_warehouse: DF.Data | None
		tax_amount: DF.Currency
		unit_price: DF.Currency
		uom: DF.Data | None
	# end: auto-generated types

	def db_insert(self, *args, **kwargs):
		raise NotImplementedError

	def load_from_db(self, *args, **kwargs):
		raise NotImplementedError

	def db_update(self, *args, **kwargs):
		raise NotImplementedError

	def delete(self, *args, **kwargs):
		raise NotImplementedError

	@staticmethod
	def get_list(**kwargs):
		return []

	@staticmethod
	def get_count(**kwargs):
		return 0

	@staticmethod
	def get_stats(**kwargs):
		return {}
