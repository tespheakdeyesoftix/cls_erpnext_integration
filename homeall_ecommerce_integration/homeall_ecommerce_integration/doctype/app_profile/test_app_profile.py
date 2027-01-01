# Copyright (c) 2027, Tes Pheakdey and Contributors
# See license.txt

import json
import re
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe
import httpx
from postgrest import SyncPostgrestClient

from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_profile import app_profile
from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_profile.app_profile import (
	AppProfile,
)

PROFILE_ID = "00000000-0000-4000-8000-000000000001"
REFERRER_ID = "00000000-0000-4000-8000-000000000002"
PRICE_LIST_ID = "00000000-0000-4000-8000-000000000003"


def profile(**values):
	row = dict.fromkeys(app_profile.FIELDS.values())
	row |= {
		"id": PROFILE_ID,
		"full_name": "Test Shop",
		"status": "Active",
		"is_customer": True,
		"is_vendor": False,
		"erp_customer": "CUST-1",
		"erp_supplier": "SUP-1",
		"employee_number": "EMP-1",
		"dsku_referral_number": "R-1",
		"mtd_sales_revenue": 120.5,
		"receivable_amount": 30,
		"total_earned_cashback": 8,
		"cashback_balance": 5,
		"currency": "USD",
	}
	return row | values


class TestAppProfile(TestCase):
	"""No site database or Supabase access: real PostgREST queries go to a fake server."""

	def setUp(self):
		self.requests = []
		self.responses = []
		self.status_code = 200
		self.db = MagicMock()

		def respond(request):
			self.requests.append(request)
			rows = self.responses.pop(0) if self.responses else []
			return httpx.Response(self.status_code, json=rows, headers={"content-range": "0-0/7"})

		http_client = httpx.Client(transport=httpx.MockTransport(respond), base_url="http://supabase.test")
		client = SyncPostgrestClient("http://supabase.test", http_client=http_client)

		def throw(message, exc=frappe.ValidationError, **kwargs):
			raise exc(message)

		for mocked in (
			patch.object(app_profile, "init_supabase", return_value=client),
			patch.object(app_profile, "_", side_effect=lambda text: text),
			patch.object(app_profile, "_to_local", side_effect=lambda value: value),
			patch.object(frappe, "db", self.db),
			patch.object(frappe, "throw", side_effect=throw),
			patch.object(frappe, "log_error"),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def load(self, name=PROFILE_ID):
		doc = MagicMock()
		doc.name = name
		AppProfile.load_from_db(doc)
		return doc.init_from_dict.call_args.args[0]

	def params(self, index=-1):
		return self.requests[index].url.params

	def test_form_shows_the_stored_values(self):
		self.responses = [[profile()]]
		doc = self.load()

		self.assertEqual(self.params()["id"], f"eq.{PROFILE_ID}")
		self.assertEqual(
			[doc.mtd_sales_revenue, doc.receivable, doc.total_earned_cashback, doc.cashback_balance],
			[120.5, 30, 8, 5],
		)
		self.assertEqual([doc.party, doc.erp_customer], ["CUST-1", "CUST-1"])
		self.assertEqual([doc.erp_suppliers, doc.erp_employee_number], ["SUP-1", "EMP-1"])
		self.assertEqual([doc.active, doc.is_customer, doc.is_vendor], [1, 1, 0])
		self.assertEqual(doc.referral_number, "R-1")

	def test_inactive_profile_is_not_active(self):
		self.responses = [[profile(status="Inactive")]]
		self.assertEqual(self.load().active, 0)

	def test_wallet_currency_falls_back_to_the_profile_currency(self):
		self.responses = [[profile()], [profile(cashback_currency="KHR")]]
		self.assertEqual(self.load().cashback_currency, "USD")
		self.assertEqual(self.load().cashback_currency, "KHR")

	def test_form_shows_names_of_linked_records(self):
		self.db.get_value.return_value = "Retail"
		self.responses = [
			[profile(dsku_referred_by=REFERRER_ID, default_price_list_id=PRICE_LIST_ID)],
			[{"full_name": "Referrer", "username": "ref"}],
		]
		doc = self.load()

		self.assertEqual([doc.referred_by, doc.default_price_list], ["Referrer", "Retail"])
		self.db.get_value.assert_called_once_with("Price List", {"custom_supabase_id": PRICE_LIST_ID}, "name")

	def test_unknown_and_malformed_ids_are_not_found(self):
		for name in (PROFILE_ID, "not-a-uuid"):
			with self.subTest(name=name), self.assertRaises(frappe.DoesNotExistError):
				self.load(name)
		self.assertEqual(len(self.requests), 1)

	def test_list_pages_and_sorts_in_supabase(self):
		self.responses = [[profile()]]
		rows = AppProfile.get_list(
			start=20, page_length=20, order_by="`tabApp Profile`.`receivable` desc", fields=["name"]
		)

		self.assertEqual([row.name for row in rows], [PROFILE_ID])
		self.assertEqual(self.params()["order"], "receivable_amount.desc.nullslast,id.desc.nullslast")
		self.assertEqual([self.params()["offset"], self.params()["limit"]], ["20", "20"])

	def test_filters_use_the_supabase_columns(self):
		cases = (
			(["full_name", "like", "%shop%"], "full_name", "ilike.%shop%"),
			(["active", "=", 1], "status", "eq.Active"),
			(["active", "=", 0], "status", "neq.Active"),
			(["is_admin", "=", 1], "is_admin", "eq.true"),
			(["is_admin", "!=", 1], "is_admin", "eq.false"),
			(["party", "=", "CUST-1"], "erp_customer", 'in.("CUST-1")'),
			(["receivable", ">", "10"], "receivable_amount", "gt.10.0"),
			(["name", "=", "not-a-uuid"], "id", "in.()"),
			(["user_type", "is", "not set"], "user_type_id", "is.null"),
		)
		for condition, column, expected in cases:
			with self.subTest(condition=condition):
				AppProfile.get_list(filters=[["App Profile", *condition]])
				self.assertEqual(self.params()[column], expected)

	def test_fields_without_a_column_cannot_be_filtered(self):
		with self.assertRaises(frappe.ValidationError):
			AppProfile.get_list(filters=[["App Profile", "internal_name", "=", "x"]])
		self.assertEqual(self.requests, [])

	def test_partial_id_search(self):
		rows = [profile(), profile(id=REFERRER_ID)]
		self.responses = [rows, rows]
		filters = [["App Profile", "name", "like", "%0002%"]]

		self.assertEqual(AppProfile.get_list(filters=filters, pluck="name"), [REFERRER_ID])
		self.assertEqual(AppProfile.get_count(filters=filters), 1)

	def test_count(self):
		self.assertEqual(AppProfile.get_count(filters=[["App Profile", "active", "=", 1]]), 7)
		self.assertEqual(self.params()["status"], "eq.Active")

	def test_supabase_error_is_logged_and_hidden(self):
		self.status_code = 500
		self.responses = [{"message": "secret detail", "code": "X", "hint": None, "details": None}]
		with self.assertRaises(frappe.ValidationError) as error:
			AppProfile.get_list()

		self.assertNotIn("secret", str(error.exception))
		frappe.log_error.assert_called_once()

	def test_profiles_cannot_be_changed(self):
		for method in (AppProfile.db_insert, AppProfile.db_update, AppProfile.delete):
			with self.subTest(method=method.__name__), self.assertRaises(frappe.PermissionError):
				method(MagicMock())
		self.assertEqual(self.requests, [])

	def test_doctype_is_read_only_and_matches_the_code(self):
		meta = json.loads(Path(app_profile.__file__).with_suffix(".json").read_text())
		fields = {field["fieldname"]: field for field in meta["fields"]}

		self.assertEqual(set(meta["field_order"]), set(fields))
		for permission in meta["permissions"]:
			self.assertFalse(permission.keys() & {"write", "create", "delete"})
		self.assertEqual(
			set(app_profile.FIELDS) - set(fields),
			{"name", "creation", "modified"},
		)
		for field in fields.values():
			if field["fieldtype"] == "Currency":
				self.assertIn(field["options"], fields)
			if match := re.search(r"doc\.(\w+)", field.get("depends_on", "")):
				self.assertIn(match[1], fields)
