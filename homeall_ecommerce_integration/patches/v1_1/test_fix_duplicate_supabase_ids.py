import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, call, patch

from homeall_ecommerce_integration.patches.v1_1 import fix_duplicate_supabase_ids as fix

OLD_ID = "00000000-0000-4000-8000-000000000001"
NEW_ID = "00000000-0000-4000-8000-000000000002"
CUSTOM_FIELDS = Path(__file__).parents[2] / "fixtures" / "custom_field.json"


class TestFixDuplicateSupabaseIds(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	def run_patch(self, doctype, names):
		db = MagicMock()
		with (
			patch.object(fix, "get_shared_ids", side_effect=lambda dt: [OLD_ID] if dt == doctype else []),
			patch.object(fix.frappe, "get_all", return_value=names),
			patch.object(fix.frappe, "db", db),
			patch.object(fix.uuid, "uuid4", return_value=NEW_ID),
			patch("builtins.print"),
		):
			fix.execute()
		return db.set_value.call_args_list

	def new_id_call(self, doctype, name):
		values = {"custom_supabase_id": NEW_ID, "custom_is_synced": 0}
		return call(doctype, name, values, update_modified=False)

	def resend_call(self, doctype, name):
		return call(doctype, name, "custom_is_synced", 0, update_modified=False)

	def test_price_list_keeps_oldest_and_updates_references(self):
		self.assertEqual(
			self.run_patch("Price List", ["Old", "New"]),
			[
				self.new_id_call("Price List", "New"),
				call("Item Price", {"price_list": "New"}, "custom_is_synced", 0, update_modified=False),
				call(
					"Address",
					{"custom_price_list": "New"},
					"custom_price_list_id",
					NEW_ID,
					update_modified=False,
				),
				self.resend_call("Price List", "Old"),
			],
		)

	def test_item_resends_prices_and_translations(self):
		self.assertEqual(
			self.run_patch("Item", ["Old", "New"]),
			[
				self.new_id_call("Item", "New"),
				call("Item Price", {"item_code": "New"}, "custom_is_synced", 0, update_modified=False),
				call(
					"App Translations",
					{"parenttype": "Item", "parent": "New"},
					{"parent_id": NEW_ID, "is_synced": 0},
					update_modified=False,
				),
				self.resend_call("Item", "Old"),
				call(
					"App Translations",
					{"parenttype": "Item", "parent": "Old"},
					"is_synced",
					0,
					update_modified=False,
				),
			],
		)

	def test_every_later_item_price_is_corrected(self):
		self.assertEqual(
			self.run_patch("Item Price", ["a", "b", "c"]),
			[
				self.new_id_call("Item Price", "b"),
				self.new_id_call("Item Price", "c"),
				self.resend_call("Item Price", "a"),
			],
		)

	def test_nothing_changes_without_duplicates(self):
		self.assertEqual(self.run_patch(None, []), [])

	def test_duplicate_button_does_not_copy_the_id(self):
		fields = {row["name"]: row for row in json.loads(CUSTOM_FIELDS.read_text())}
		for doctype in ("Price List", "Item Price", "Item"):
			with self.subTest(doctype=doctype):
				self.assertEqual(fields[f"{doctype}-custom_supabase_id"]["no_copy"], 1)
