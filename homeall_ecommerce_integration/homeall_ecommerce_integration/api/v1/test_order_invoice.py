from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import order_invoice, orders

ORDER_ID = "00000000-0000-4000-8000-000000001010"
ADMIN_ID = "00000000-0000-4000-8000-000000002020"


def raise_error(message):
	raise ValueError(message)


class FakeInvoice:
	"""Record what is set on the invoice, with a fixed total after insert."""

	def __init__(self, grand_total):
		self.name = "SINV-0001"
		self.currency = "USD"
		self.posting_date = "2026-12-29"
		self.meta = MagicMock()
		self.expected_total = grand_total
		self.grand_total = 0
		self.flags = SimpleNamespace()
		self.values = {}
		self.items = []
		self.payments = []
		self.is_pos = 0
		self.taxes = None
		self.inserted = False

	def update(self, values):
		self.values.update(values)

	def append(self, table, row):
		getattr(self, table).append(row)

	def set(self, field, value):
		setattr(self, field, value)

	def set_missing_values(self):
		self.is_pos_for_defaults = self.is_pos
		self.taxes = ["default tax"]
		self.taxes_and_charges = "Default Template"

	def calculate_taxes_and_totals(self):
		self.grand_total = self.expected_total

	def insert(self):
		self.total_at_insert = self.grand_total
		self.inserted = True


def make_order(**values):
	return {
		"id": ORDER_ID, "user_id": "user", "erp_customer": "CUST-1", "currency": "USD",
		"cart_discount_amount": 2, "tax_amount": 0, "shipping_amount": 1.5, "total_amount": 17.5,
		"payment_method": "cash_on_delivery", "note": None,
		"delivery_address_snapshot": {"recipient_name": "Dara", "phone": "+85512000000"},
		"items": [
			{"erp_item_code": "A", "line_type": "purchased", "uom": "Box", "quantity": 2,
			 "base_unit_price": 10, "unit_price": 9, "shipping_warehouse": "Main - H"},
			{"erp_item_code": "B", "line_type": "free", "uom": "Unit", "quantity": 1,
			 "base_unit_price": 5, "unit_price": 0, "shipping_warehouse": None},
		],
		**values,
	}


class InvoiceTestCase(TestCase):
	def setUp(self):
		self.frappe = MagicMock()
		self.frappe.throw.side_effect = lambda message, *args, **kwargs: (_ for _ in ()).throw(ValueError(message))
		for mock in (
			patch.object(order_invoice, "frappe", self.frappe),
			patch.object(order_invoice, "_", side_effect=lambda text: text),
		):
			mock.start()
			self.addCleanup(mock.stop)


class TestResolveCustomer(InvoiceTestCase):
	def customers(self, *names):
		self.frappe.db.exists.side_effect = lambda doctype, name: name if name in names else None

	def test_order_customer_wins(self):
		self.customers("CUST-1")
		self.assertEqual(order_invoice.resolve_customer(make_order()), "CUST-1")
		self.frappe.db.get_value.assert_not_called()

	def test_app_user_customer_is_used_when_order_customer_is_empty_or_missing(self):
		self.customers("CUST-2")
		self.frappe.db.get_value.return_value = "CUST-2"
		for saved in (None, "DELETED"):
			with self.subTest(saved=saved):
				self.assertEqual(order_invoice.resolve_customer(make_order(erp_customer=saved)), "CUST-2")
				self.frappe.db.get_value.assert_called_with("App User", "user", "party")

	def test_stale_order_and_app_user_customers_use_general_customer(self):
		self.customers("App General Customer")
		self.frappe.db.get_value.return_value = "DELETED"
		order = make_order(erp_customer="DELETED")
		self.assertEqual(order_invoice.resolve_customer(order), "App General Customer")
		self.assertIn(
			"Order customer not found in ERPNext: DELETED",
			order_invoice._build_remarks(order, "App General Customer"),
		)

	def test_general_customer_by_id_then_by_name(self):
		self.frappe.db.get_value.return_value = None
		self.frappe.db.exists.return_value = "App General Customer"
		self.assertEqual(order_invoice.resolve_customer(make_order(erp_customer=None)), "App General Customer")

		self.frappe.db.exists.return_value = None
		self.frappe.db.get_value.side_effect = [None, "CUST-GENERAL"]
		self.assertEqual(order_invoice.resolve_customer(make_order(erp_customer=None)), "CUST-GENERAL")

	def test_missing_general_customer_is_reported(self):
		self.frappe.db.get_value.return_value = None
		self.frappe.db.exists.return_value = None
		with self.assertRaisesRegex(ValueError, "App General Customer"):
			order_invoice.resolve_customer(make_order(erp_customer=None))


class TestResolveUom(InvoiceTestCase):
	def resolve(self, renamed_to, item_uoms, exists=None):
		self.frappe.db.exists.return_value = exists
		self.frappe.get_all.side_effect = lambda doctype, **kwargs: (
			renamed_to if doctype == "Comment" else item_uoms
		)
		return order_invoice._resolve_uom("A", "Glass")

	def test_existing_uom_is_kept_without_a_lookup(self):
		self.assertEqual(self.resolve([], [], exists="Glass"), "Glass")
		self.frappe.get_all.assert_not_called()

	def test_renamed_uom_returns_its_current_name(self):
		self.assertEqual(self.resolve(["gls", "gls"], ["gls", "box"]), "gls")

	def test_only_a_uom_of_the_item_is_used(self):
		self.assertEqual(self.resolve(["gls", "jug"], ["jug"]), "jug")

	def test_no_single_match_is_reported(self):
		for renamed_to, item_uoms in (([], ["gls"]), (["gls"], ["box"]), (["gls", "jug"], ["gls", "jug"])):
			with self.subTest(renamed_to=renamed_to), self.assertRaisesRegex(ValueError, "UOM Glass of Item A"):
				self.resolve(renamed_to, item_uoms)

	def test_invoice_row_uses_the_current_name(self):
		self.frappe.db.exists.side_effect = lambda doctype, name: None if doctype == "UOM" else name
		self.frappe.get_all.side_effect = lambda doctype, **kwargs: ["gls"]
		item = {**make_order()["items"][0], "uom": "Glass"}
		with patch(
			"erpnext.stock.get_item_details.get_conversion_factor", return_value={"conversion_factor": 1}
		) as get_factor:
			self.assertEqual(order_invoice._build_item(item)["uom"], "gls")
		get_factor.assert_called_once_with("A", "gls", throw_if_missing=True)


class TestCreateDraftInvoice(InvoiceTestCase):
	def setUp(self):
		super().setUp()
		self.unit = SimpleNamespace(
			business_line="E-Commerce",
			cost_center=[SimpleNamespace(cost_center="Sales - H"), SimpleNamespace(cost_center="Other - H")],
			branch=[SimpleNamespace(branch="Siem Reap"), SimpleNamespace(branch="Phnom Penh")],
		)
		self.frappe.get_cached_doc.return_value = self.unit

	def create(self, order, grand_total=16, khr_rate=4000, payment_account="ABA - H"):
		client = MagicMock()
		query = client.table.return_value.select.return_value.eq.return_value.limit.return_value
		query.execute.return_value.data = [order]
		self.invoice = FakeInvoice(grand_total)
		self.frappe.new_doc.return_value = self.invoice
		self.frappe.db.get_value.side_effect = lambda doctype, *args, **kwargs: (
			payment_account if doctype == "Mode of Payment Account" else "Homeall"
		)
		with (
			patch("erpnext.stock.get_item_details.get_conversion_factor", return_value={"conversion_factor": 12}),
			patch("erpnext.setup.utils.get_exchange_rate", return_value=khr_rate) as self.get_rate,
		):
			return order_invoice.create_draft_invoice(client, ORDER_ID)

	def test_builds_draft_from_saved_prices_without_delivery_or_tax(self):
		self.assertEqual(self.create(make_order()), "SINV-0001")
		values = self.invoice.values
		self.assertEqual(values["customer"], "CUST-1")
		self.assertEqual(values["company"], "Homeall")
		self.assertEqual(values["update_stock"], 1)
		self.assertEqual(values["discount_amount"], 2)
		self.assertEqual(values["custom_online_order_id"], ORDER_ID)
		self.assertIn("Delivery fee not invoiced: 1.5 USD", values["remarks"])

		purchased, gift = self.invoice.items
		self.assertEqual((purchased["rate"], purchased["price_list_rate"], purchased["discount_amount"]), (9, 10, 1))
		self.assertEqual((purchased["warehouse"], purchased["conversion_factor"]), ("Main - H", 12))
		self.assertEqual((gift["rate"], gift["price_list_rate"], gift["is_free_item"]), (0, 0, 1))
		self.assertNotIn("warehouse", gift)

		self.assertTrue(self.invoice.flags.dont_auto_add_taxes)
		self.assertEqual(self.invoice.taxes, [])
		self.assertIsNone(self.invoice.taxes_and_charges)
		self.frappe.db.commit.assert_not_called()

	def test_business_unit_and_its_dimensions_are_set_on_the_invoice_and_every_row(self):
		self.create(make_order())
		expected = {
			"business_unit": "Homeall Market", "business_line": "E-Commerce",
			"cost_center": "Sales - H", "branch": "Siem Reap",
		}
		self.frappe.get_cached_doc.assert_called_once_with("Business Unit", "Homeall Market")
		for values in (self.invoice.values, *self.invoice.items):
			self.assertEqual({field: values.get(field) for field in expected}, expected)

	def test_empty_dimensions_are_left_to_the_erpnext_defaults(self):
		self.unit.cost_center, self.unit.branch = [], []
		self.create(make_order())
		for values in (self.invoice.values, *self.invoice.items):
			self.assertEqual(values["business_unit"], "Homeall Market")
			self.assertNotIn("cost_center", values)
			self.assertNotIn("branch", values)

	def test_missing_business_unit_is_reported_before_insert(self):
		self.frappe.db.exists.side_effect = lambda doctype, name: None if doctype == "Business Unit" else name
		with self.assertRaisesRegex(ValueError, "Business Unit Homeall Market"):
			self.create(make_order())
		self.assertFalse(self.invoice.inserted)

	def test_paid_aba_order_is_paid_in_full_without_the_delivery_fee(self):
		self.create(
			make_order(payment_method="aba_qr_pay", payment_status="paid", payment_transaction_id="TXN-1")
		)
		self.assertEqual(self.invoice.is_pos, 1)
		self.assertEqual(
			self.invoice.payments,
			[{"mode_of_payment": "ABA Bank-USD-000580108", "amount": 16, "reference_no": "TXN-1"}],
		)
		self.frappe.db.get_value.assert_any_call(
			"Mode of Payment Account",
			{"parent": "ABA Bank-USD-000580108", "company": "Homeall"},
			"default_account",
		)
		# A POS Profile must not choose the defaults of the items
		self.assertEqual(self.invoice.is_pos_for_defaults, 0)
		self.assertTrue(self.invoice.inserted)

	def test_order_that_is_not_paid_by_aba_gets_no_payment(self):
		for method, status in (
			("cash_on_delivery", "pay_on_delivery"),
			("cash_on_delivery", "paid"),
			("aba_qr_pay", "pending"),
			("aba_qr_pay", "failed"),
			("aba_qr_pay", "refunded"),
		):
			with self.subTest(method=method, status=status):
				# The account is needed only when there is a payment
				self.create(make_order(payment_method=method, payment_status=status), payment_account=None)
				self.assertEqual((self.invoice.is_pos, self.invoice.payments), (0, []))
				self.assertTrue(self.invoice.inserted)

	def test_missing_payment_account_is_reported_before_insert(self):
		with self.assertRaisesRegex(ValueError, "Homeall in Mode of Payment ABA Bank-USD-000580108"):
			self.create(make_order(payment_method="aba_qr_pay", payment_status="paid"), payment_account=None)
		self.assertFalse(self.invoice.inserted)

	def test_khr_rate_and_total_are_ready_before_insert(self):
		self.create(make_order())
		self.get_rate.assert_called_once_with("USD", "KHR", "2026-12-29", "for_selling")
		self.assertEqual(self.invoice.custom_exchange_rate_khr, 4000)
		self.assertEqual(self.invoice.total_at_insert, 16)

	def test_missing_khr_rate_is_reported_before_insert(self):
		with self.assertRaisesRegex(ValueError, "Currency Exchange"):
			self.create(make_order(), khr_rate=0)
		self.assertFalse(self.invoice.inserted)

	def test_total_mismatch_is_rejected(self):
		with self.assertRaisesRegex(ValueError, "does not match"):
			self.create(make_order(), grand_total=15.99)

	def test_taxed_and_empty_orders_are_rejected_before_insert(self):
		for order in (make_order(tax_amount=1), make_order(items=[])):
			with self.subTest(order=order), self.assertRaises(ValueError):
				self.create(order)
			self.assertFalse(self.invoice.inserted)

	def test_warehouses_from_two_companies_are_rejected(self):
		self.frappe.db.get_value.side_effect = ["Company A", "Company B"]
		with self.assertRaisesRegex(ValueError, "different companies"):
			order_invoice._resolve_company([{"shipping_warehouse": "A"}, {"shipping_warehouse": "B"}])


class TestIgnorePosProfile(TestCase):
	def ignored(self, **values):
		doc = MagicMock(flags=SimpleNamespace(ignore_pos_profile=False))
		doc.get.side_effect = values.get
		order_invoice.ignore_pos_profile(doc, "before_validate")
		return doc.flags.ignore_pos_profile

	def test_only_online_orders_without_a_chosen_profile_ignore_it(self):
		self.assertTrue(self.ignored(custom_online_order_id=ORDER_ID))
		self.assertFalse(self.ignored(custom_online_order_id=ORDER_ID, pos_profile="Shop"))
		self.assertFalse(self.ignored())


class TestStatusChangeInvoice(TestCase):
	def setUp(self):
		self.client = MagicMock()
		self.update = self.client.table.return_value.update
		self.execute = self.update.return_value.eq.return_value.eq.return_value.execute
		self.execute.return_value = SimpleNamespace(data=[{"id": ORDER_ID}])
		self.frappe = MagicMock()
		self.frappe.throw.side_effect = lambda message, **kwargs: raise_error(message)
		self.frappe.db.get_value.return_value = "Staff"
		self.frappe.conf = {"supabase_admin_user_id": ADMIN_ID}
		self.rpc = self.client.rpc
		self.create = MagicMock(return_value="SINV-0001")
		self.find = MagicMock(return_value=None)
		for name, mock in (
			("frappe", self.frappe),
			("_", lambda text: text),
			("_require_staff", MagicMock()),
			("filelock", lambda name: nullcontext()),
			("init_supabase", MagicMock(return_value=self.client)),
			("_get_order", MagicMock(return_value={"id": ORDER_ID, "status": "pending"})),
			("_get_status_history", MagicMock(return_value=[])),
			("create_draft_invoice", self.create),
			("get_order_invoice", self.find),
		):
			patcher = patch.object(orders, name, mock)
			patcher.start()
			self.addCleanup(patcher.stop)

	def test_accept_and_later_statuses_create_and_link_an_invoice(self):
		for status in ("accepted", "processing", "out_for_delivery", "delivered", "completed"):
			with self.subTest(status=status):
				self.create.reset_mock()
				self.frappe.db.commit.reset_mock()
				result = orders.update_order_status(ORDER_ID, status)
				self.create.assert_called_once_with(self.client, ORDER_ID)
				self.update.assert_called_with(
					{"status": status, "erp_order_number": "SINV-0001", "erp_sync_status": "synced"}
				)
				self.frappe.db.commit.assert_called_once()
				self.assertEqual((result["sales_invoice"], result["invoice_created"]), ("SINV-0001", True))

	def test_existing_invoice_is_reused(self):
		self.find.return_value = "SINV-OLD"
		result = orders.update_order_status(ORDER_ID, "processing")
		self.create.assert_not_called()
		self.frappe.db.commit.assert_not_called()
		self.assertEqual((result["sales_invoice"], result["invoice_created"]), ("SINV-OLD", False))

	def test_reject_and_cancel_do_not_create_an_invoice(self):
		for status in ("rejected", "cancelled"):
			orders.update_order_status(ORDER_ID, status, "Out of stock")
		self.create.assert_not_called()

	def test_reject_and_cancel_send_the_reason_with_the_status(self):
		for status in ("rejected", "cancelled"):
			with self.subTest(status=status):
				result = orders.update_order_status(ORDER_ID, status, "  Out of stock ")
				self.rpc.assert_called_with(
					"api_change_order_status",
					{
						"p_user": ADMIN_ID,
						"p_order": ORDER_ID,
						"p_from_status": "pending",
						"p_to_status": status,
						"p_reason": "Out of stock",
					},
				)
				self.assertEqual((result["updated"], result["status"]), (True, status))
		self.update.assert_not_called()  # a direct update has no reason, so Supabase refuses it

	def test_staff_name_is_saved_on_the_history_row_that_supabase_adds(self):
		row = {
			"id": "history", "from_status": "pending", "to_status": "cancelled",
			"reason": "Out of stock", "changed_by": ADMIN_ID,
		}
		orders._get_status_history.side_effect = [[], [row], [row]]
		orders.update_order_status(ORDER_ID, "cancelled", "Out of stock")
		self.update.assert_called_once_with({"changed_by": "Staff", "reason": "Out of stock"})
		self.client.table.return_value.insert.assert_not_called()

	def test_reject_and_cancel_need_a_reason_that_supabase_accepts(self):
		for status in ("rejected", "cancelled"):
			for reason in (None, "", "   ", "x" * 501):
				with self.subTest(status=status, reason=reason), self.assertRaises(ValueError):
					orders.update_order_status(ORDER_ID, status, reason)
		self.rpc.assert_not_called()
		orders.update_order_status(ORDER_ID, "cancelled", "x" * 500)
		self.rpc.assert_called_once()

	def test_known_supabase_refusals_are_explained(self):
		for code, message in (
			("ORDER_STATUS_STALE", "ផ្ទុកឡើងវិញ"),
			("ORDER_STATUS_TRANSITION_INVALID", "ស្ថានភាពនេះ"),
			("FORBIDDEN", "supabase_admin_user_id"),
		):
			self.rpc.return_value.execute.side_effect = APIError({"message": code, "code": "P0001"})
			with self.subTest(code=code), self.assertRaisesRegex(ValueError, message):
				orders.update_order_status(ORDER_ID, "cancelled", "Out of stock")

		self.rpc.return_value.execute.side_effect = APIError({"message": "OTHER", "code": "P0001"})
		with self.assertRaises(APIError):
			orders.update_order_status(ORDER_ID, "cancelled", "Out of stock")
		self.client.table.return_value.insert.assert_not_called()

	def test_missing_supabase_admin_is_reported(self):
		for value in (None, "not-a-uuid"):
			self.frappe.conf = {"supabase_admin_user_id": value}
			with self.subTest(value=value), self.assertRaisesRegex(ValueError, "supabase_admin_user_id"):
				orders.update_order_status(ORDER_ID, "cancelled", "Out of stock")
		self.rpc.assert_not_called()

	def test_invoice_error_leaves_supabase_untouched(self):
		self.create.side_effect = ValueError("no stock account")
		with self.assertRaises(ValueError):
			orders.update_order_status(ORDER_ID, "accepted")
		self.update.assert_not_called()

	def test_failed_or_conflicting_supabase_update_does_not_commit(self):
		for outcome in (ConnectionError(), [SimpleNamespace(data=[])]):
			self.execute.side_effect = outcome
			with self.subTest(outcome=outcome), self.assertRaises((ConnectionError, ValueError)):
				orders.update_order_status(ORDER_ID, "accepted")
		self.frappe.db.commit.assert_not_called()
