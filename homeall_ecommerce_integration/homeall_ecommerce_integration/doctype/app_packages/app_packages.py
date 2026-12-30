# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

import frappe
from erpnext.selling.doctype.product_bundle.product_bundle import get_active_product_bundle
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from homeall_ecommerce_integration.controller import is_valid_uuid
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)

SUPABASE_TABLE = "app_promotion_package"
PRICE_LIST = "Standard Selling"
MEDIA_BASE_URL = "https://cloudsvr01.homeall.asia"


class AppPackages(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF
		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_promotion_applicable_for.app_promotion_applicable_for import AppPromotionApplicableFor

		applicable_for: DF.Table[AppPromotionApplicableFor]
		business_profile: DF.Link
		date: DF.Date | None
		description: DF.MarkdownEditor | None
		item_code: DF.Link
		package_name: DF.Data
	# end: auto-generated types

	_DOCTYPE_NAME = "App Item Packages"


@frappe.whitelist(methods=["POST"])
def sync_to_supabase(name: str):
	doc = frappe.get_doc("App Packages", name)
	doc.check_permission("write")
	payload = prepare_record(doc)

	try:
		init_supabase().table(SUPABASE_TABLE).upsert(payload, on_conflict="id").execute()
	except Exception:
		frappe.log_error(
			title="App Packages Supabase sync failed",
			message=f"App Packages: {doc.name}\n\n{frappe.get_traceback()}",
		)
		raise

	return {"success": True, "id": doc.name}


def prepare_record(doc):
	"""Map an App Package to the app schema.

	Columns with no ERP field (sort_order, start_time, max_quantity_per_order, ...) are left out
	on purpose: the upsert then keeps their current value, or the table default on first insert.
	"""
	if not is_valid_uuid(doc.name):
		frappe.throw(_("The App Packages name must be a valid UUID."))

	item = _get_product(doc.item_code)
	bundle_items = _bundle_items(doc.item_code)

	# A price set on the package itself wins; otherwise the package costs the sum of its items.
	selling_price = _item_price(doc.item_code, item.stock_uom)
	if selling_price is None:
		selling_price = flt(sum(row["qty"] * row["price"] for row in bundle_items), 6)

	return {
		"id": doc.name,
		"business_id": doc.business_profile,
		"campaign_name": doc.package_name,
		"promotion_date": getdate(doc.date).isoformat() if doc.date else None,
		"product_id": item.custom_supabase_id,
		"product_name": item.custom_app_product_name or item.item_name,
		"photo_url": _photo_url(item.image),
		"description": doc.description or None,
		"uom": item.stock_uom,
		"selling_price": selling_price,
		"currency": frappe.defaults.get_global_default("currency"),
		"bundle_items": bundle_items,
		"applicable_for": [_applicable_for(row) for row in doc.applicable_for],
	}


def _bundle_items(item_code):
	bundle = get_active_product_bundle(item_code)
	if not bundle:
		frappe.throw(_("Item {0} has no active, submitted Product Bundle.").format(item_code))

	rows = []
	for row in frappe.get_doc("Product Bundle", bundle).items:
		item = _get_product(row.item_code)
		uom = row.uom or item.stock_uom
		price = _item_price(row.item_code, uom)
		if price is None:
			frappe.throw(
				_("Item {0} has no {1} price for UOM {2}.").format(row.item_code, PRICE_LIST, uom)
			)

		qty = flt(row.qty)
		rows.append(
			{
				"product_id": item.custom_supabase_id,
				"erp_item_code": row.item_code,
				"product_name": item.custom_app_product_name or item.item_name,
				"photo_url": _photo_url(item.image),
				"qty": int(qty) if qty.is_integer() else qty,
				"uom": uom,
				"price": price,
			}
		)
	return rows


def _get_product(item_code):
	item = frappe.db.get_value(
		"Item",
		item_code,
		["item_name", "custom_app_product_name", "image", "stock_uom", "custom_supabase_id"],
		as_dict=True,
	)
	if not item:
		frappe.throw(_("Item {0} does not exist.").format(item_code))
	if not is_valid_uuid(item.custom_supabase_id):
		frappe.throw(_("Item {0} has no Supabase ID. Sync the item first.").format(item_code))
	return item


def _item_price(item_code, uom):
	"""Highest Standard Selling price, the same rule sync_products uses."""
	price = frappe.db.get_value(
		"Item Price",
		{"item_code": item_code, "uom": uom, "price_list": PRICE_LIST},
		"price_list_rate",
		order_by="price_list_rate desc",
	)
	return flt(price) if price else None


def _applicable_for(row):
	if row.applicable_for_type == "App User Type":
		supabase_id = row.applicable_for
	elif row.applicable_for_type == "Price List":
		supabase_id = frappe.db.get_value("Price List", row.applicable_for, "custom_supabase_id")
	else:
		frappe.throw(_("Applicable For row {0} has an unsupported type.").format(row.idx))

	if not is_valid_uuid(supabase_id):
		frappe.throw(
			_("{0} {1} has no valid Supabase ID.").format(row.applicable_for_type, row.applicable_for)
		)
	return {"applicable_for_type": row.applicable_for_type, "applicable_for": supabase_id}


def _photo_url(image):
	if image and image.startswith(("/files/", "/private/files/")):
		return f"{MEDIA_BASE_URL}{image}"
	return image or None
