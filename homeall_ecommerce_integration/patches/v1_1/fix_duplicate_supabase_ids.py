import uuid

import frappe
from frappe.query_builder.functions import Count


def execute():
	"""Keep a shared Supabase ID on the oldest record and give the others a new one."""
	for doctype in ("Price List", "Item Price", "Item"):
		for old_id in get_shared_ids(doctype):
			names = frappe.get_all(
				doctype,
				filters={"custom_supabase_id": old_id},
				pluck="name",
				order_by="creation asc, name asc",
			)
			for name in names[1:]:
				assign_new_id(doctype, name, old_id)
			resend(doctype, names[0])


def get_shared_ids(doctype: str) -> list[str]:
	table = frappe.qb.DocType(doctype)
	return (
		frappe.qb.from_(table)
		.select(table.custom_supabase_id)
		.where(table.custom_supabase_id.isnotnull() & (table.custom_supabase_id != ""))
		.groupby(table.custom_supabase_id)
		.having(Count("*") > 1)
	).run(pluck=True)


def resend(doctype: str, name: str):
	"""Sync the record that keeps the ID again: the others may have overwritten its Supabase row."""
	frappe.db.set_value(doctype, name, "custom_is_synced", 0, update_modified=False)
	if doctype == "Item":
		frappe.db.set_value(
			"App Translations", {"parenttype": "Item", "parent": name}, "is_synced", 0, update_modified=False
		)


def assign_new_id(doctype: str, name: str, old_id: str):
	new_id = str(uuid.uuid4())
	# Only sync fields change, so set_value is used to skip validation and hooks.
	frappe.db.set_value(
		doctype,
		name,
		{"custom_supabase_id": new_id, "custom_is_synced": 0},
		update_modified=False,
	)

	# Update records that store or send the old ID.
	if doctype == "Price List":
		frappe.db.set_value(
			"Item Price", {"price_list": name}, "custom_is_synced", 0, update_modified=False
		)
		frappe.db.set_value(
			"Address",
			{"custom_price_list": name},
			"custom_price_list_id",
			new_id,
			update_modified=False,
		)
	elif doctype == "Item":
		frappe.db.set_value("Item Price", {"item_code": name}, "custom_is_synced", 0, update_modified=False)
		frappe.db.set_value(
			"App Translations",
			{"parenttype": "Item", "parent": name},
			{"parent_id": new_id, "is_synced": 0},
			update_modified=False,
		)

	# Keep this output: the old and new IDs are needed to undo the change.
	print(f"{doctype} | {name} | {old_id} -> {new_id}")
