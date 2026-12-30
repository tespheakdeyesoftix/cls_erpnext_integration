import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import (
	sync_app_translation as translation,
)

GROUP_ID = "00000000-0000-4000-8000-000000000001"


def translation_row(name, **values):
	row = {
		"name": name,
		"parenttype": "Item Group",
		"parent": "Food",
		"parent_id": None,
		"language": "km",
		"title": "Title",
	}
	return translation.frappe._dict(row | values)


class TestSyncAppTranslation(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	def setUp(self):
		self.rows = {}
		self.calls = MagicMock()
		self.db = self.calls.db
		self.db.get_value.return_value = GROUP_ID
		self.log_error = self.calls.log_error
		self.supabase = MagicMock()
		self.upsert = self.supabase.table.return_value.upsert
		for mocked in (
			patch.object(translation.frappe, "db", self.db),
			patch.object(translation.frappe, "get_all", side_effect=lambda *a, **k: list(self.rows)),
			patch.object(translation.frappe, "get_doc", side_effect=lambda doctype, name: self.rows[name]),
			patch.object(translation.frappe, "log_error", self.log_error),
			patch.object(translation, "init_supabase", return_value=self.supabase),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def sync(self, *rows):
		self.rows = {row.name: row for row in rows}
		# Call past the whitelist/type-validation wrapper when there is one.
		method = getattr(translation.sync_to_supabase, "__wrapped__", translation.sync_to_supabase)
		return method(parenttype="Item Group", parent="Food")

	def test_uses_item_group_supabase_id_when_row_has_none(self):
		result = self.sync(translation_row("a"))

		self.db.get_value.assert_called_once_with("Item Group", "Food", "custom_supabase_id")
		self.assertEqual(
			self.upsert.call_args.args[0],
			[{"doctype": "Item Group", "lang": "km", "parent_id": GROUP_ID, "title": "Title"}],
		)
		self.db.set_value.assert_called_once_with(
			"App Translations", "a", {"is_synced": 1, "parent_id": GROUP_ID}, update_modified=False
		)
		self.assertTrue(result["success"])

	def test_skips_invalid_rows_and_syncs_the_rest(self):
		result = self.sync(translation_row("bad", title=" "), translation_row("good"))

		self.assertEqual(len(self.upsert.call_args.args[0]), 1)
		self.assertEqual([call.args[1] for call in self.db.set_value.call_args_list], ["good"])
		self.assertEqual((result["synced_count"], result["skipped_count"]), (1, 1))
		self.assertFalse(result["success"])
		logged = json.loads(self.log_error.call_args.kwargs["message"])
		self.assertEqual((logged[0]["name"], logged[0]["missing_or_invalid"]), ("bad", ["title"]))

	def test_does_not_call_supabase_when_parent_has_no_id(self):
		self.db.get_value.return_value = None
		result = self.sync(translation_row("a"))

		self.upsert.assert_not_called()
		self.db.set_value.assert_not_called()
		self.assertEqual(result["skipped_count"], 1)

	def test_api_error_log_is_committed_before_reraising(self):
		self.upsert.return_value.execute.side_effect = APIError(
			{"message": "VALIDATION_ERROR", "code": "P0001", "hint": None, "details": None}
		)
		with self.assertRaises(APIError):
			self.sync(translation_row("a"))

		names = [call[0] for call in self.calls.mock_calls]
		self.assertEqual(names[-3:], ["db.rollback", "log_error", "db.commit"])
		self.db.set_value.assert_not_called()
