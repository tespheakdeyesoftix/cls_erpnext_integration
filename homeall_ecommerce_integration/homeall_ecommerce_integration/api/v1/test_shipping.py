import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import UUID

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import shipping


BUSINESS = "00000000-0000-4000-8000-000000000001"
WAREHOUSE = "00000000-0000-4000-8000-000000000002"
SHIPPING_CLASS = "00000000-0000-4000-8000-000000000003"
ZONE = "00000000-0000-4000-8000-000000000004"
LOCATION = "00000000-0000-4000-8000-000000000005"


def throw_validation_error(message):
	raise ValueError(message)


class TestShippingSnapshot(TestCase):
	def setUp(self):
		self.location_code = " 120101 "
		self.erp_warehouse = None
		self.db = MagicMock()
		self.db.get_value.side_effect = self.get_value
		self.meta = MagicMock()
		self.meta.has_field.return_value = False
		for mocked in (
			patch.object(shipping.frappe, "get_all", side_effect=self.get_all),
			patch.object(shipping.frappe, "get_meta", return_value=self.meta),
			patch.object(shipping.frappe, "db", self.db),
			patch.object(shipping.frappe, "throw", side_effect=throw_validation_error),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def get_all(self, doctype, *, fields, **kwargs):
		if doctype == "Item":
			return []
		# Reject queries for fields absent from the current DocType definitions.
		slug = doctype.lower().replace(" ", "_")
		path = Path(shipping.__file__).parents[2] / "doctype" / slug / f"{slug}.json"
		schema = json.loads(path.read_text())
		allowed = {"name", "parent", *(field["fieldname"] for field in schema["fields"])}
		self.assertFalse(set(fields) - allowed, f"Unknown fields queried on {doctype}")
		rows = {
			"App Warehouses": [{"name": WAREHOUSE, "warehouse_name": "Main Store", "is_enabled": 1}],
			"App Shipping Class": [{"name": SHIPPING_CLASS, "requires_cold_chain": 1}],
			"App Shipping Zone": [{"name": ZONE}],
			"App Shipping Zone Location": [{"name": LOCATION, "parent": ZONE, "location": "Example Territory"}],
		}
		return [shipping.frappe._dict(row) for row in rows.get(doctype, [])]

	def get_value(self, doctype, filters, field):
		if doctype == "Warehouse":
			self.assertEqual(filters, {"name": "Main Store", "disabled": 0, "is_group": 0})
			self.assertEqual(field, "name")
			return self.erp_warehouse
		self.assertEqual((doctype, filters, field), ("Territory", "Example Territory", "custom_location_code"))
		return self.location_code

	def test_snapshot_uses_current_fields_and_optional_warehouse_name_mapping(self):
		for erp_warehouse in (None, "Main Store"):
			with self.subTest(erp_warehouse=erp_warehouse):
				self.erp_warehouse = erp_warehouse
				snapshot = shipping.build_catalog_snapshot(BUSINESS)
				self.assertEqual(snapshot["warehouses"][0]["erp_warehouse"], erp_warehouse)
				self.assertIs(snapshot["shipping_classes"][0]["requires_cold_chain"], True)
				self.assertEqual(snapshot["shipping_zone_locations"][0]["location"], "120101")
		self.db.set_value.assert_not_called()

	def test_blank_location_codes_block_publication(self):
		for code in (None, "", "   "):
			with self.subTest(code=code):
				self.location_code = code
				with self.assertRaisesRegex(ValueError, "Example Territory needs"):
					shipping.build_catalog_snapshot(BUSINESS)


class TestParcelTemplateIdentity(TestCase):
	def test_ids_are_stable_and_templates_deduplicated_without_custom_field(self):
		meta = MagicMock()
		meta.has_field.return_value = False
		db = MagicMock()
		db.get_value.side_effect = lambda *args, **kwargs: {"parcel_template_name": "Box", "length": 10}
		with (
			patch.object(shipping.frappe, "get_meta", return_value=meta),
			patch.object(shipping.frappe, "local", SimpleNamespace(site="shipping.test")),
			patch.object(shipping.frappe, "db", db),
		):
			packages = [{"shipment_parcel_template": "Box"}, {"shipment_parcel_template": "Box"}]
			first = shipping._parcel_templates(packages)
			self.assertEqual(len(first), 1)
			db.get_value.assert_called_once()
			self.assertNotIn("custom_dsku_shipping_id", db.get_value.call_args.args[2])
			second = shipping._parcel_templates([{"shipment_parcel_template": "Box"}])
		self.assertEqual(first, second)
		self.assertEqual(str(UUID(first[0]["id"])), first[0]["id"])
		self.assertEqual([package["shipment_parcel_template"] for package in packages], [first[0]["id"]] * 2)
		db.set_value.assert_not_called()

	def test_existing_saved_id_is_preserved(self):
		meta = MagicMock()
		meta.has_field.return_value = True
		db = MagicMock()
		db.get_value.return_value = {"custom_dsku_shipping_id": LOCATION, "parcel_template_name": "Box"}
		with (
			patch.object(shipping.frappe, "get_meta", return_value=meta),
			patch.object(shipping.frappe, "db", db),
		):
			result = shipping._parcel_templates([{"shipment_parcel_template": "Box"}])
		self.assertEqual(result[0]["id"], LOCATION)
		db.set_value.assert_not_called()


class TestShippingPublication(TestCase):
	def setUp(self):
		self.meta = MagicMock()
		self.meta.has_field.return_value = False
		self.db = MagicMock()
		self.client = MagicMock()
		self.client.rpc.return_value.execute.return_value.data = {"published": True}
		self.snapshot = {"warehouses": []}
		self.default_currency = MagicMock(return_value="USD")
		for mocked in (
			patch.object(shipping.frappe, "only_for"),
			patch.object(shipping.frappe, "get_meta", return_value=self.meta),
			patch.object(shipping.frappe, "db", self.db),
			patch.object(shipping.frappe, "cache", MagicMock()),
			patch.object(shipping.frappe.defaults, "get_global_default", self.default_currency),
			patch.object(shipping.frappe, "throw", side_effect=throw_validation_error),
			patch.object(shipping, "build_catalog_snapshot", return_value=self.snapshot),
			patch.object(shipping, "init_supabase", return_value=self.client),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def test_publication_uses_product_currency_when_shipping_field_is_absent(self):
		result = shipping.publish_shipping_catalog(BUSINESS, source_revision=123)
		self.db.get_value.assert_not_called()
		self.default_currency.assert_called_once_with("currency")
		self.client.rpc.assert_called_once_with("api_publish_shipping_catalog", {
			"p_business": BUSINESS, "p_currency": "USD", "p_source_revision": 123, "p_snapshot": self.snapshot,
		})
		self.assertEqual(result, {"published": True})

	def test_existing_business_currency_is_preserved(self):
		self.meta.has_field.return_value = True
		self.db.get_value.return_value = "KHR"
		shipping.publish_shipping_catalog(BUSINESS, source_revision=123)
		self.assertEqual(self.client.rpc.call_args.args[1]["p_currency"], "KHR")
		self.default_currency.assert_not_called()

	def test_missing_currency_blocks_the_remote_call(self):
		self.default_currency.return_value = None
		with self.assertRaisesRegex(ValueError, "Default Currency"):
			shipping.publish_shipping_catalog(BUSINESS, source_revision=123)
		self.client.rpc.assert_not_called()
