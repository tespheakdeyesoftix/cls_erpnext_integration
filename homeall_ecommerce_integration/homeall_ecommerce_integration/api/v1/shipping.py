"""Publish the shipping catalog for a single Supabase business."""
from __future__ import annotations

import json
import time
from datetime import date
from decimal import Decimal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import frappe
from frappe.utils import cint

from .fn_sync_to_supabase import init_supabase


# Source keys are explicit so layout and unsynced bookkeeping fields never reach Supabase.
MASTER_TABLES = (
    ("shipping_package_groups", "App Shipping Group", "group_name handling_family is_enabled"),
    ("shipping_package_types", "App Shipping Package Type",
     "package_name shipment_parcel_template inner_length_cm inner_width_cm inner_height_cm "
     "max_weight_kg tare_weight_kg packaging_cost is_enabled"),
    ("shipping_classes", "App Shipping Class",
     "class_name package_group allow_same_class_mix is_fragile handling_notes is_enabled requires_cold_chain"),
    ("shipping_providers", "App Shipping Provider", "is_enable provider_name provider_type volumetric_divisor"),
    ("shipping_services", "App Shipping Service",
     "provider service_code service_name lead_time_description supports_sold_chain max_package_weight_kg "
     "uses_volumetric_weight volumetric_divisor_override weight_rounding_increment_kg minimum_billable_weight_kg is_enabled"),
    ("shipping_zones", "App Shipping Zone", "code zone_name level parent_app_shipping_zone is_enabled"),
    ("shipping_rate_rules", "App Shipping Rate Rule",
     "rule_code rule_name service zone package_group shipping_class package_type scope stage method fee_family priority "
     "stack_mode is_enabled valid_from valid_to calculation_json rate amount condictions_json"),
    ("shipping_class_mix_rules", "App Shipping Class Mix Rule",
     "is_enabled class_a class_b allow_mix max_combined_weight_kg"),
    ("warehouses", "App Warehouses", "is_enabled warehouse_name"),
)
RENAMED = {
    "is_enable": "is_enabled",
    "supports_sold_chain": "supports_cold_chain",
    "condictions_json": "conditions_json",
}
FLAGS = {
    "is_enabled", "allow_same_class_mix", "is_fragile", "requires_cold_chain",
    "supports_cold_chain", "uses_volumetric_weight", "allow_mix",
}
OPTIONAL_POSITIVE = {
    "volumetric_divisor", "volumetric_divisor_override", "weight_rounding_increment_kg",
    "max_package_weight_kg", "max_combined_weight_kg", "units_per_package",
    "inner_length_cm", "inner_width_cm", "inner_height_cm", "max_weight_kg",
    "gross_weight_kg", "length_cm", "width_cm", "height_cm", "length", "width", "height",
}
ITEM_PROFILE_FIELDS = (
    "unit", "shipping_class", "gross_weight_kg", "length_cm", "width_cm", "height_cm",
    "preferred_package_type", "packing_mode", "units_per_package",
)


def _uuid(value, label):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        frappe.throw(f"{label} must have a valid synchronized UUID.")


def _field(field, value):
    if field in FLAGS:
        return bool(cint(value))
    if field in OPTIONAL_POSITIVE and value == 0:
        return None
    if field in {"conditions_json", "calculation_json"}:
        return json.loads(value) if isinstance(value, str) and value.strip() else value or {}
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return None if value == "" else value


def _child_rows(doctype, parents, parenttype, parentfield, fields):
    if not parents:
        return []
    return frappe.get_all(
        doctype,
        filters={"parent": ["in", parents], "parenttype": parenttype, "parentfield": parentfield},
        fields=["name", "parent", *fields],
        order_by="name asc",
    )


def _parcel_templates(package_types):
    templates = {}
    has_stored_id = frappe.get_meta("Shipment Parcel Template").has_field("custom_dsku_shipping_id")
    fields = ["parcel_template_name", "length", "width", "height", "weight"]
    if has_stored_id:
        fields.append("custom_dsku_shipping_id")
    for package in package_types:
        name = package["shipment_parcel_template"]
        if not name:
            continue
        if name not in templates:
            template = frappe.db.get_value(
                "Shipment Parcel Template", name,
                fields,
                as_dict=True,
            )
            if not template:
                frappe.throw(f"Shipment Parcel Template {name} does not exist.")
            template_id = template.pop("custom_dsku_shipping_id", None)
            if not template_id:
                if has_stored_id:
                    template_id = str(uuid4())
                    frappe.db.set_value("Shipment Parcel Template", name, "custom_dsku_shipping_id",
                                        template_id, update_modified=False)
                else:
                    # Shared across businesses, stable on retries without a custom field.
                    template_id = str(uuid5(NAMESPACE_URL, f"dsku:{frappe.local.site}:Shipment Parcel Template:{name}"))
            templates[name] = {"id": _uuid(template_id, name), **{key: _field(key, value) for key, value in template.items()}}
        package["shipment_parcel_template"] = templates[name]["id"]
    return list(templates.values())


def build_catalog_snapshot(business):
    snapshot = {}
    for table, doctype, field_list in MASTER_TABLES:
        fields = field_list.split()
        records = frappe.get_all(doctype, filters={"business_profile": business},
                                 fields=["name", *fields], order_by="name asc")
        snapshot[table] = [
            {
                "id": _uuid(row.name, f"{doctype} {row.name}"),
                "business_profile": business,
                **{RENAMED.get(field, field): _field(RENAMED.get(field, field), row.get(field)) for field in fields},
            }
            for row in records
        ]
    snapshot["shipping_parcel_templates"] = _parcel_templates(snapshot["shipping_package_types"])
    warehouse_ids = [row["id"] for row in snapshot["warehouses"]]
    for warehouse in snapshot["warehouses"]:
        warehouse["erp_warehouse"] = frappe.db.get_value(
            "Warehouse", {"name": warehouse["warehouse_name"], "disabled": 0, "is_group": 0}, "name",
        )

    zone_ids = [row["id"] for row in snapshot["shipping_zones"]]
    locations = _child_rows("App Shipping Zone Location", zone_ids, "App Shipping Zone", "locations", ["location"])
    snapshot["shipping_zone_locations"] = []
    for row in locations:
        code = (frappe.db.get_value("Territory", row.location, "custom_location_code") or "").strip()
        if not code:
            frappe.throw(f"Territory {row.location} needs a DSKU administrative location code.")
        snapshot["shipping_zone_locations"].append({
            "id": _uuid(row.name, row.name), "shipping_zone": row.parent, "location": code,
        })

    items = {
        row.name: row for row in frappe.get_all("Item", filters={"custom_business_profile": business},
            fields=["name", "custom_supabase_id", "custom_shipping_class"], order_by="name asc")
    }
    snapshot["item_shipping_profiles"] = []
    for row in _child_rows("App Item Shipping Profile", list(items), "Item", "custom_shipping_profiles", ITEM_PROFILE_FIELDS):
        item = items[row.parent]
        profile = {field: _field(field, row.get(field)) for field in ITEM_PROFILE_FIELDS}
        profile["shipping_class"] = profile["shipping_class"] or item.custom_shipping_class
        snapshot["item_shipping_profiles"].append(dict(
            profile, id=_uuid(row.name, row.name), product_id=_uuid(item.custom_supabase_id, item.name),
        ))

    snapshot["product_warehouses"] = []
    for row in _child_rows("App Product Warehouses", list(items), "Item", "custom_product_warehouses", ["warehouse"]):
        item = items[row.parent]
        # Legacy child rows may have Frappe hash names. Derive a stable UUID from
        # the document identity without touching the Item during publication.
        assignment_id = uuid5(NAMESPACE_URL, f"dsku:{business}:App Product Warehouses:{row.name}")
        snapshot["product_warehouses"].append({
            "id": str(assignment_id), "product_id": _uuid(item.custom_supabase_id, item.name),
            "warehouse_id": _uuid(row.warehouse, row.name),
        })
    distances = frappe.get_all(
        "App Warehouse Zone Distance", filters={"warehouse": ["in", warehouse_ids]},
        fields=["name", "warehouse", "shipping_zone", "distance_km"], order_by="name asc",
    ) if warehouse_ids else []
    snapshot["warehouse_zone_distances"] = [
        {"id": _uuid(row.name, row.name), "warehouse_id": row.warehouse,
         "shipping_zone": row.shipping_zone, "distance_km": _field("distance_km", row.distance_km)}
        for row in distances
    ]
    return snapshot





@frappe.whitelist(methods=["POST"])
def publish_shipping_catalog(business_profile: str, source_revision: int | None = None) -> dict:
    """Publish a complete snapshot after businesses and Items are synchronized."""
    frappe.only_for("System Manager")
    business = _uuid(business_profile, "Business Profile")
    # Parcel template IDs are shared. Serialize publication within the Frappe site.
    with frappe.cache.lock("dsku-shipping-publication", timeout=300, blocking_timeout=15):
        frappe.db.commit()
        currency = None
        if frappe.get_meta("Business Profile").has_field("custom_shipping_currency"):
            currency = frappe.db.get_value("Business Profile", business, "custom_shipping_currency")
        currency = currency or frappe.defaults.get_global_default("currency")
        if not currency:
            frappe.throw("Set Default Currency in Global Defaults before publishing shipping.")
        revision = source_revision if source_revision is not None else time.time_ns() // 1000
        if revision <= 0:
            frappe.throw("Shipping source revision must be positive.")
        snapshot = build_catalog_snapshot(business)
        # Persist newly allocated template UUIDs before the remote request so
        # a timeout or rejected snapshot cannot change identities on retry.
        frappe.db.commit()
        return init_supabase().rpc("api_publish_shipping_catalog", {
            "p_business": business, "p_currency": currency,
            "p_source_revision": revision, "p_snapshot": snapshot,
        }).execute().data



@frappe.whitelist()
def sync_shipping():
    publish_shipping_catalog("01a11ac3-5211-74ea-8014-26d9198b4284")
