from unittest import TestCase
from unittest.mock import MagicMock, patch

from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import sync_item_price as item_price

PRICE_LIST_ID = "00000000-0000-4000-8000-000000000001"
PRODUCT_IDS = {
	"ENABLED": "00000000-0000-4000-8000-000000000011",
	"ENABLED-2": "00000000-0000-4000-8000-000000000012",
	"DISABLED": "00000000-0000-4000-8000-000000000013",
	"UNSYNCED": "00000000-0000-4000-8000-000000000014",
}


class TestSyncItemPrice(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	def setUp(self):
		self.tables = {
			"Item": {},
			"Item Price": {},
			"Price List": {
				"Retail": item_price.frappe._dict(name="Retail", custom_supabase_id=PRICE_LIST_ID),
			},
		}
		self.add_item("ENABLED")
		self.add_item("ENABLED-2")
		# What sync_per_product() leaves behind after deleting a disabled product.
		self.add_item("DISABLED", disabled=1)
		self.add_item("UNSYNCED", custom_is_synced=0)

		self.db = MagicMock()
		self.db.get_value.side_effect = self.get_value
		self.db.set_value.side_effect = self.set_value
		self.log_error = MagicMock()
		self.supabase = MagicMock()
		self.upsert = self.supabase.table.return_value.upsert
		self.init_supabase = MagicMock(return_value=self.supabase)
		for mocked in (
			patch.object(item_price.frappe, "db", self.db),
			patch.object(item_price.frappe, "get_all", side_effect=self.get_all),
			patch.object(item_price.frappe, "get_doc", side_effect=self.get_doc),
			patch.object(item_price.frappe, "log_error", self.log_error),
			patch.object(item_price, "init_supabase", self.init_supabase),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def add_item(self, name, disabled=0, custom_is_synced=1):
		self.tables["Item"][name] = item_price.frappe._dict(
			name=name,
			disabled=disabled,
			custom_is_synced=custom_is_synced,
			custom_supabase_id=PRODUCT_IDS[name],
		)

	def add_prices(self, *item_codes):
		"""Add one unsynced selling price per item, named PRICE-<item code>."""
		for index, item_code in enumerate(item_codes, start=101):
			name = f"PRICE-{item_code}"
			self.tables["Item Price"][name] = item_price.frappe._dict(
				name=name,
				item_code=item_code,
				price_list="Retail",
				selling=1,
				custom_is_synced=0,
				custom_supabase_id=f"00000000-0000-4000-8000-{index:012d}",
				valid_from=None,
				valid_upto=None,
				uom="Nos",
				price_list_rate=10,
			)

	def find(self, doctype, filters):
		"""Apply the received filters, so a missing filter changes the result."""
		if isinstance(filters, str):
			filters = {"name": filters}
		return [
			row
			for row in self.tables[doctype].values()
			if all(row[field] == value for field, value in filters.items())
		]

	def get_value(self, doctype, filters, fieldname, as_dict=False):
		rows = self.find(doctype, filters)
		if not rows:
			return None
		if as_dict:
			return item_price.frappe._dict({field: rows[0][field] for field in fieldname})
		return rows[0][fieldname]

	def set_value(self, doctype, name, fieldname, value, update_modified=True):
		self.tables[doctype][name][fieldname] = value

	def get_all(self, doctype, filters, pluck):
		return [row[pluck] for row in self.find(doctype, filters)]

	def get_doc(self, doctype, name):
		return item_price.frappe._dict(self.tables[doctype][name])

	def sync(self, **kwargs):
		# Call past the whitelist/type-validation wrapper when there is one.
		method = getattr(item_price.sync_to_supabase, "__wrapped__", item_price.sync_to_supabase)
		return method(**kwargs)

	def uploaded_products(self):
		"""Product IDs sent to Supabase, one list per request."""
		return [[row["product_id"] for row in call.args[0]] for call in self.upsert.call_args_list]

	def marked_prices(self):
		return [name for name, row in self.tables["Item Price"].items() if row.custom_is_synced]

	def assert_nothing_sent_or_marked(self):
		self.init_supabase.assert_not_called()
		self.upsert.assert_not_called()
		self.assertEqual(self.marked_prices(), [])

	def test_bulk_skips_price_of_disabled_item(self):
		self.add_prices("ENABLED", "DISABLED")
		result = self.sync()

		self.assertEqual(self.uploaded_products(), [[PRODUCT_IDS["ENABLED"]]])
		self.assertEqual(self.marked_prices(), ["PRICE-ENABLED"])
		self.assertEqual(result, {"success": False, "synced_count": 1, "total_records": 2})

	def test_bulk_keeps_price_of_unsynced_item_unsynced(self):
		self.add_prices("ENABLED", "UNSYNCED")
		result = self.sync()

		self.assertEqual(self.uploaded_products(), [[PRODUCT_IDS["ENABLED"]]])
		self.assertEqual(self.tables["Item Price"]["PRICE-UNSYNCED"].custom_is_synced, 0)
		self.assertEqual(self.marked_prices(), ["PRICE-ENABLED"])
		self.assertEqual(result, {"success": False, "synced_count": 1, "total_records": 2})

	def test_bulk_makes_no_request_when_every_price_is_skipped(self):
		self.add_prices("DISABLED", "UNSYNCED")
		result = self.sync()

		self.assert_nothing_sent_or_marked()
		self.assertEqual(result, {"success": False, "synced_count": 0, "total_records": 2})

	def test_bulk_continues_after_a_batch_of_skipped_prices(self):
		self.add_prices("DISABLED", "UNSYNCED", "ENABLED", "ENABLED-2")
		result = self.sync(batch_size=2)

		self.assertEqual(self.uploaded_products(), [[PRODUCT_IDS["ENABLED"], PRODUCT_IDS["ENABLED-2"]]])
		self.assertEqual(self.marked_prices(), ["PRICE-ENABLED", "PRICE-ENABLED-2"])
		self.assertEqual(result, {"success": False, "synced_count": 2, "total_records": 4})

	def test_single_disabled_item_makes_no_request(self):
		self.add_prices("DISABLED")
		result = self.sync(name="DISABLED")

		self.assertFalse(result["success"])
		self.assertEqual(result["synced_count"], 0)
		self.assert_nothing_sent_or_marked()

	def test_api_error_is_raised_again_and_nothing_is_marked(self):
		self.add_prices("ENABLED", "ENABLED-2")
		self.upsert.return_value.execute.side_effect = APIError(
			{"message": "foreign key violation", "code": "23503", "hint": None, "details": None}
		)
		with patch("builtins.print"), self.assertRaises(APIError):
			self.sync()

		self.upsert.assert_called_once()
		self.assertEqual(self.marked_prices(), [])
		self.db.rollback.assert_called_once_with()
		self.db.commit.assert_not_called()
		self.log_error.assert_called_once()
