from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from homeall_ecommerce_integration.api.pricing import get_pricing_context
from homeall_ecommerce_integration.api.wholesales.v1 import catalogs
from homeall_ecommerce_integration.api.wholesales.v1.cache import clear_category_cache

RETAIL = "_Test WS Retail"
WHOLESALE = "_Test WS Wholesale"
DISABLED_PL = "_Test WS Disabled"
ROOT = "_Test WS Root"
LEVELS = ["_Test WS L1", "_Test WS L2", "_Test WS L3", "_Test WS L4"]
UOM_BOX = "_Test WS Box"

TEST_CONFIG = {
	"homeall_channels": {
		"wholesales": {
			"price_list": {"default": RETAIL},
			"catalog": {"root_item_group": ROOT, "page_size": 2},
		}
	}
}


class TestWholesaleCatalogs(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.conf_patch = patch.dict(frappe.conf, TEST_CONFIG)
		cls.conf_patch.start()

		for name, enabled in ((RETAIL, 1), (WHOLESALE, 1), (DISABLED_PL, 0)):
			if not frappe.db.exists("Price List", name):
				frappe.get_doc(
					{"doctype": "Price List", "price_list_name": name, "selling": 1, "enabled": enabled, "currency": "USD"}
				).insert(ignore_permissions=True)

		if not frappe.db.exists("UOM", UOM_BOX):
			frappe.get_doc({"doctype": "UOM", "uom_name": UOM_BOX}).insert(ignore_permissions=True)

		parent = "All Item Groups"
		for name in [ROOT, *LEVELS]:
			if not frappe.db.exists("Item Group", name):
				frappe.get_doc(
					{"doctype": "Item Group", "item_group_name": name, "parent_item_group": parent, "is_group": 1}
				).insert(ignore_permissions=True)
			parent = name

		# Items: two in L3, one in L1, one in L4 (deeper than max_depth but still in the subtree).
		cls.items = {
			"_Test WS Item A": LEVELS[2],
			"_Test WS Item B": LEVELS[2],
			"_Test WS Item C": LEVELS[0],
			"_Test WS Item D": LEVELS[3],
		}
		for code, group in cls.items.items():
			if not frappe.db.exists("Item", code):
				item = frappe.get_doc(
					{
						"doctype": "Item",
						"item_code": code,
						"item_name": code,
						"item_group": group,
						"stock_uom": "Nos",
						"is_stock_item": 0,
						"is_sales_item": 1,
					}
				)
				if code == "_Test WS Item A":
					item.append("uoms", {"uom": UOM_BOX, "conversion_factor": 10, "custom_is_publish": 1})
				item.insert(ignore_permissions=True)

		for code, price_list, rate in (
			("_Test WS Item A", WHOLESALE, 5),
			("_Test WS Item A", RETAIL, 8),
			("_Test WS Item B", RETAIL, 3),
		):
			if not frappe.db.exists("Item Price", {"item_code": code, "price_list": price_list}):
				frappe.get_doc(
					{"doctype": "Item Price", "item_code": code, "price_list": price_list, "uom": "Nos", "price_list_rate": rate}
				).insert(ignore_permissions=True)

		customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
		territory = frappe.db.get_value("Territory", {"is_group": 0}, "name")
		cls.customers = {}
		for key, price_list, disabled in (("wholesale", WHOLESALE, 0), ("plain", None, 0), ("bad_pl", DISABLED_PL, 0), ("disabled", WHOLESALE, 1)):
			name = f"_Test WS Customer {key}"
			if not frappe.db.exists("Customer", name):
				frappe.get_doc(
					{
						"doctype": "Customer",
						"customer_name": name,
						"customer_group": customer_group,
						"territory": territory,
						"default_price_list": price_list,
						"disabled": disabled,
					}
				).insert(ignore_permissions=True)
			cls.customers[key] = frappe.db.get_value("Customer", {"customer_name": name}, "name")

		cls.users = {}
		for key in ("wholesale", "plain", "bad_pl", "disabled", "none"):
			email = f"_test_ws_{key}@example.com"
			if not frappe.db.exists("User", email):
				frappe.get_doc({"doctype": "User", "email": email, "first_name": key, "send_welcome_email": 0}).insert(
					ignore_permissions=True
				)
			frappe.db.set_value("User", email, "custom_customer", cls.customers.get(key))
			cls.users[key] = email

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		cls.conf_patch.stop()
		super().tearDownClass()

	def setUp(self):
		clear_category_cache()

	def tearDown(self):
		frappe.set_user("Administrator")

	# Pricing -----------------------------------------------------------------

	def test_wholesale_customer_gets_customer_price_list(self):
		frappe.set_user(self.users["wholesale"])
		self.assertEqual(get_pricing_context("wholesales").price_list, WHOLESALE)

	def test_users_without_customer_price_list_get_default(self):
		for key in ("plain", "none", "bad_pl"):
			frappe.set_user(self.users[key])
			self.assertEqual(get_pricing_context("wholesales").price_list, RETAIL, key)

	def test_disabled_customer_and_guest_are_rejected(self):
		frappe.set_user(self.users["disabled"])
		self.assertRaises(frappe.PermissionError, get_pricing_context, "wholesales")
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, get_pricing_context, "wholesales")

	def test_site_config_override_of_default(self):
		override = {"homeall_channels": {"wholesales": {"price_list": {"default": WHOLESALE}}}}
		frappe.set_user(self.users["plain"])
		with patch.dict(frappe.conf, override):
			self.assertEqual(get_pricing_context("wholesales").price_list, WHOLESALE)

	def test_prices_follow_resolved_price_list(self):
		frappe.set_user(self.users["wholesale"])
		self.assertEqual(catalogs.get_product("_Test WS Item A")["price"], 5)
		frappe.set_user(self.users["plain"])
		self.assertEqual(catalogs.get_product("_Test WS Item A")["price"], 8)

	# Categories --------------------------------------------------------------

	def test_category_tree_is_cut_at_three_levels(self):
		frappe.set_user(self.users["plain"])
		tree = catalogs.get_categories()["categories"]
		l1 = next(n for n in tree if n["id"] == LEVELS[0])
		l2 = l1["children"][0]
		l3 = l2["children"][0]
		self.assertEqual(
			[l1["level_name"], l2["level_name"], l3["level_name"]], ["super_category", "sub_category", "category"]
		)
		self.assertEqual(l3["children"], [])

		subtree = catalogs.get_categories(parent=LEVELS[1])["categories"]
		self.assertEqual([n["id"] for n in subtree], [LEVELS[2]])

	# Products ----------------------------------------------------------------

	def test_super_category_filter_includes_descendants(self):
		frappe.set_user(self.users["plain"])
		result = catalogs.get_products(category=LEVELS[0], page_size=50)
		self.assertEqual({i["item_code"] for i in result["items"]}, set(self.items))

		result = catalogs.get_products(category=LEVELS[2], page_size=50)
		self.assertEqual(
			{i["item_code"] for i in result["items"]}, {"_Test WS Item A", "_Test WS Item B", "_Test WS Item D"}
		)

	def test_uom_price_falls_back_to_stock_rate_times_factor(self):
		frappe.set_user(self.users["wholesale"])
		product = catalogs.get_product("_Test WS Item A")
		box = next(u for u in product["uoms"] if u["uom"] == UOM_BOX)
		self.assertEqual(box["price"], 50)
		self.assertEqual(product["breadcrumb"][-1]["id"], LEVELS[2])

	def test_pagination_and_missing_price(self):
		frappe.set_user(self.users["plain"])
		first = catalogs.get_products(category=LEVELS[0])
		self.assertEqual((first["total"], len(first["items"]), first["has_more"]), (4, 2, True))
		second = catalogs.get_products(category=LEVELS[0], page=2)
		self.assertFalse(second["has_more"])

		prices = {i["item_code"]: i["price"] for i in first["items"] + second["items"]}
		self.assertIsNone(prices["_Test WS Item C"])

	def test_price_sort(self):
		frappe.set_user(self.users["plain"])
		result = catalogs.get_products(category=LEVELS[0], sort="price_asc", page_size=50)
		codes = [i["item_code"] for i in result["items"]]
		self.assertEqual(codes[:2], ["_Test WS Item B", "_Test WS Item A"])

	def test_unknown_category_and_product(self):
		frappe.set_user(self.users["plain"])
		self.assertRaises(frappe.DoesNotExistError, catalogs.get_products, category="All Item Groups")
		self.assertRaises(frappe.DoesNotExistError, catalogs.get_product, "_Test WS Missing")
