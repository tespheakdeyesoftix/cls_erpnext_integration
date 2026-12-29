"""Assignments tab of the App Screen Layouts section: who sees which published layout.

A row of Supabase `app_screen_layout_assignments` gives one audience of an app screen its layout. Changes take
effect in the app straight away; there is no draft.
"""

from datetime import UTC, datetime

import frappe
from frappe import _

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)
from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.layouts import (
	TABLE as LAYOUTS_TABLE,
)

TABLE = "app_screen_layout_assignments"
SCREEN_KEY = "dsku-home"  # the app screen this page assigns; other screens are only listed
AUDIENCES = {"global": "Global", "customer": "Customer", "vendor": "Vendor", "user": "User"}
USER_FIELDS = ["name", "full_name", "username", "phone_number"]


def _user_label(user: dict) -> str:
	return user.get("full_name") or user.get("username") or user.get("phone_number") or user["name"]


def _user_labels(ids: list[str]) -> dict:
	"""An App User has the same id as its Supabase profile."""
	if not ids:
		return {}
	users = frappe.get_list("App User", filters={"name": ["in", ids]}, fields=USER_FIELDS)
	return {user["name"]: _user_label(user) for user in users}


def _load(client) -> dict:
	rows = client.table(TABLE).select("id, target_type, user_id, layout_id, screen_key").execute().data
	layouts = client.table(LAYOUTS_TABLE).select("id, name, screen_key, published_version").execute().data
	names = {layout["id"]: layout["name"] for layout in layouts}
	users = _user_labels([row["user_id"] for row in rows if row.get("user_id")])
	order = list(AUDIENCES)
	assignments = [
		{
			"id": row["id"],
			"audience": row["target_type"],
			"userId": row.get("user_id"),
			"userLabel": users.get(row.get("user_id")) or row.get("user_id") or "",
			"layoutId": row.get("layout_id"),
			"layoutName": names.get(row.get("layout_id")) or "",
			"screen": row["screen_key"],
			"thisScreen": row["screen_key"] == SCREEN_KEY,
		}
		for row in rows
	]
	assignments.sort(
		key=lambda a: (
			not a["thisScreen"],
			a["screen"],
			order.index(a["audience"]) if a["audience"] in order else len(order),
			a["userLabel"].lower(),
		)
	)
	return {
		"assignments": assignments,
		"audiences": AUDIENCES,
		"layouts": [
			{"id": layout["id"], "name": layout["name"]}
			for layout in layouts
			if layout["screen_key"] == SCREEN_KEY and layout.get("published_version")
		],
	}


@frappe.whitelist(methods=["GET"])
def get_assignments() -> dict:
	frappe.only_for("System Manager")
	return _load(init_supabase())


@frappe.whitelist(methods=["GET"])
def search_users(text: str) -> list[dict]:
	"""Active DSKU app users whose name, username or phone number contains `text`."""
	frappe.only_for("System Manager")
	text = text.strip()
	if len(text) < 2:
		return []
	users = frappe.get_list(
		"App User",
		filters={"is_dsku_user": 1, "status": "Active"},
		or_filters=[[field, "like", f"%{text}%"] for field in USER_FIELDS[1:]],
		fields=USER_FIELDS,
		order_by="full_name asc",
		limit=10,
	)
	return [
		{
			"id": user["name"],
			"label": _user_label(user),
			"detail": user.get("phone_number") or user.get("username") or "",
		}
		for user in users
	]


@frappe.whitelist(methods=["POST"])
def set_assignment(audience: str, layout_id: str, user_id: str | None = None) -> dict:
	"""Give an audience of this screen a published layout, replacing the one it has."""
	frappe.only_for("System Manager")
	if audience not in AUDIENCES:
		frappe.throw(_("Unknown audience {0}").format(audience))
	if audience != "user":
		user_id = None
	elif not user_id or not frappe.db.exists("App User", user_id):
		frappe.throw(_("Choose a user"))

	client = init_supabase()
	layouts = (
		client.table(LAYOUTS_TABLE)
		.select("id, published_version")
		.eq("id", layout_id)
		.eq("screen_key", SCREEN_KEY)
		.limit(1)
		.execute()
		.data
	)
	if not layouts or not layouts[0].get("published_version"):
		frappe.throw(_("Choose a published layout of this screen"))

	table = client.table(TABLE)
	values = {"layout_id": layout_id, "updated_at": datetime.now(UTC).isoformat()}
	query = table.update(values).eq("screen_key", SCREEN_KEY).eq("target_type", audience)
	query = query.eq("user_id", user_id) if user_id else query.is_("user_id", "null")
	if not query.execute().data:
		client.table(TABLE).insert(
			{**values, "screen_key": SCREEN_KEY, "target_type": audience, "user_id": user_id}
		).execute()
	return _load(client)


@frappe.whitelist(methods=["POST"])
def remove_assignment(id: str) -> dict:
	"""Remove a customer, vendor or user assignment of this screen. The global one can only be replaced."""
	frappe.only_for("System Manager")
	client = init_supabase()
	removed = (
		client.table(TABLE)
		.delete()
		.eq("id", id)
		.eq("screen_key", SCREEN_KEY)
		.neq("target_type", "global")
		.execute()
		.data
	)
	if not removed:
		frappe.throw(_("This assignment cannot be removed. Refresh to load the latest list."))
	return _load(client)
