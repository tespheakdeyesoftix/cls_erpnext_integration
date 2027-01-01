# Copyright (c) 2027, Tes Pheakdey and contributors
# For license information, please see license.txt

"""Read-only virtual DocType that shows the Supabase `profiles` table.

The amounts are shown as Supabase stores them. App User is the place to edit a profile.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import islice
from typing import Any

import frappe
import httpx
from frappe import _
from frappe.model.document import Document
from frappe.types.filter import Filters
from frappe.utils import cint, cstr, flt
from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)
from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.homeall_market_order.homeall_market_order import (
	COMPARISONS,
	_apply_datetime_filter,
	_fieldname,
	_matches_like,
	_parse_uuid,
	_quote,
	_to_local,
)

DOCTYPE = "App Profile"
TABLE = "profiles"
SOURCE = "Supabase"
ACTIVE_STATUS = "Active"
FETCH_BATCH_SIZE = 500

# DocType field -> Supabase column, by column type.
# Internal Name is not listed: `profiles` has no column for it.
UUID_FIELDS = {
	"name": "id",
	"user_type": "user_type_id",
	"default_price_list_id": "default_price_list_id",
	"referred_by": "dsku_referred_by",
}
DATETIME_FIELDS = {"creation": "created_at", "modified": "updated_at"}
NUMBER_FIELDS = {
	"mtd_sales_revenue": "mtd_sales_revenue",
	"receivable": "receivable_amount",
	"total_earned_cashback": "total_earned_cashback",
	"cashback_balance": "cashback_balance",
	"cashback_percentage": "cashback_percentage",
}
CHECK_FIELDS = {
	"is_admin": "is_admin",
	"is_customer": "is_customer",
	"is_vendor": "is_vendor",
	"is_employee": "is_employee",
	"is_dsku_user": "is_dsku_user",
	"profile_email_edited": "profile_email_edited",
	"profile_phone_edited": "profile_phone_edited",
}
TEXT_FIELDS = {
	"full_name": "full_name",
	"username": "username",
	"phone": "phone",
	"email": "email",
	"avatar_url": "avatar_url",
	"party": "erp_customer",
	"erp_customer": "erp_customer",
	"erp_suppliers": "erp_supplier",
	"erp_employee_number": "employee_number",
	"department": "department",
	"referral_number": "dsku_referral_number",
	"currency": "currency",
	"cashback_currency": "cashback_currency",
}
# `active` is a checkbox in ERPNext and the text `status` in Supabase.
FIELDS = UUID_FIELDS | DATETIME_FIELDS | NUMBER_FIELDS | CHECK_FIELDS | TEXT_FIELDS | {"active": "status"}
COLUMNS = ",".join(sorted(set(FIELDS.values())))


class AppProfile(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		active: DF.Check
		avatar_url: DF.Data | None
		cashback_balance: DF.Currency
		cashback_currency: DF.Link | None
		cashback_percentage: DF.Float
		default_price_list: DF.Link | None
		default_price_list_id: DF.Data | None
		department: DF.Link | None
		email: DF.Data | None
		erp_customer: DF.Data | None
		erp_employee_number: DF.Data | None
		erp_suppliers: DF.Data | None
		full_name: DF.Data | None
		internal_name: DF.Data | None
		is_admin: DF.Check
		is_customer: DF.Check
		is_dsku_user: DF.Check
		is_employee: DF.Check
		is_vendor: DF.Check
		mtd_sales_revenue: DF.Currency
		party: DF.Link | None
		phone: DF.Data | None
		profile_email_edited: DF.Check
		profile_phone_edited: DF.Check
		receivable: DF.Currency
		referral_number: DF.Data | None
		referred_by: DF.Data | None
		total_earned_cashback: DF.Currency
		user_type: DF.Link | None
		username: DF.Data | None
	# end: auto-generated types

	def load_from_db(self, *args, **kwargs):
		profile_id = _parse_uuid(self.name)
		row = referrer = None
		if profile_id:
			with _supabase_errors():
				client = init_supabase()
				row = _fetch_one(client, profile_id, COLUMNS)
				if row and row.get("dsku_referred_by"):
					referrer = _fetch_one(client, row["dsku_referred_by"], "full_name,username")
		if not row:
			frappe.throw(_("App Profile {0} not found").format(self.name), frappe.DoesNotExistError)

		doc = _to_doc(row)
		if referrer:
			doc.referred_by = referrer.get("full_name") or referrer.get("username") or doc.referred_by
		if doc.default_price_list_id:
			doc.default_price_list = frappe.db.get_value(
				"Price List", {"custom_supabase_id": doc.default_price_list_id}, "name"
			)
		self.init_from_dict(doc)

	@staticmethod
	def get_list(
		filters=None,
		or_filters=None,
		start=0,
		page_length=20,
		order_by=None,
		fields=None,
		group_by=None,
		as_list=False,
		pluck=None,
		**kwargs,
	):
		if group_by:
			# Used only for sidebar and dashboard counts, which Supabase is not asked to aggregate.
			return []

		_reject_or_filters(or_filters)
		filters, search = _split_id_search(_normalize_filters(filters))
		order = _parse_order_by(order_by)
		start, limit = cint(start), cint(page_length) or None  # 0 means no limit
		with _supabase_errors():
			client = init_supabase()
			if search:
				rows = _iter_rows(client, COLUMNS, filters, order)
				rows = (row for row in rows if _matches_search(row, search))
				rows = list(islice(rows, start, start + limit if limit else None))
			else:
				rows = list(islice(_iter_rows(client, COLUMNS, filters, order, start, limit), limit))

		docs = [_to_doc(row) for row in rows]
		names = [_fieldname(field) for field in ([pluck] if pluck else fields or ["name"])]
		if pluck:
			return [doc.get(names[0]) for doc in docs]
		if as_list:
			return [[doc.get(name) for name in names] for doc in docs]
		return docs

	@staticmethod
	def get_count(filters=None, or_filters=None, **kwargs) -> int:
		_reject_or_filters(or_filters)
		filters, search = _split_id_search(_normalize_filters(filters))
		with _supabase_errors():
			client = init_supabase()
			if search:
				rows = _iter_rows(client, "id", filters, [("id", False)])
				return sum(_matches_search(row, search) for row in rows)
			query = _apply_filters(client.table(TABLE).select("id", count="exact"), filters)
			return query.limit(1).execute().count or 0

	@staticmethod
	def get_stats(**kwargs):
		return {}

	def db_insert(self, *args, **kwargs):
		_throw_read_only()

	def db_update(self, *args, **kwargs):
		_throw_read_only()

	def delete(self, *args, **kwargs):
		_throw_read_only()


def _throw_read_only():
	frappe.throw(_("App Profile is read-only."), frappe.PermissionError)


@contextmanager
def _supabase_errors() -> Iterator[None]:
	"""Log a failed Supabase request and show the user a message without its details."""
	try:
		yield
	except APIError, httpx.HTTPError:
		frappe.log_error(title="App Profile: Supabase request failed")
		frappe.throw(_("Could not load profiles from Supabase. Please try again later."))


def _to_doc(row: dict[str, Any]) -> frappe._dict:
	# No Frappe user owns these profiles. With an empty owner, the form names the viewer as the creator.
	doc = frappe._dict(doctype=DOCTYPE, docstatus=0, owner=SOURCE, modified_by=SOURCE)
	for fieldname, column in FIELDS.items():
		value = row.get(column)
		if fieldname in DATETIME_FIELDS:
			value = _to_local(value)
		elif fieldname in CHECK_FIELDS:
			value = cint(value)
		doc[fieldname] = value
	doc.active = cint(row.get("status") == ACTIVE_STATUS)
	# Empty until the first wallet entry. The wallet starts in the profile currency.
	doc.cashback_currency = doc.cashback_currency or doc.currency
	return doc


# Queries


def _fetch_one(client, profile_id: str, columns: str) -> dict[str, Any] | None:
	rows = client.table(TABLE).select(columns).eq("id", profile_id).limit(1).execute().data
	return rows[0] if rows else None


def _iter_rows(client, columns: str, filters, order, start: int = 0, limit: int | None = None):
	"""Yield the matching rows from position `start`, fetched in batches."""
	size = min(limit or FETCH_BATCH_SIZE, FETCH_BATCH_SIZE)
	while True:
		query = _apply_filters(client.table(TABLE).select(columns), filters)
		for column, desc in order:
			query = query.order(column, desc=desc, nullsfirst=not desc)  # as in MariaDB
		batch = query.range(start, start + size - 1).execute().data or []
		yield from batch
		if len(batch) < size:
			return
		start += size


def _get_column(fieldname: str) -> str:
	if fieldname not in FIELDS:
		frappe.throw(_("Profiles cannot be filtered or sorted by {0}").format(fieldname))
	return FIELDS[fieldname]


def _parse_order_by(order_by: str | None) -> list[tuple[str, bool]]:
	"""Return (column, descending) pairs that always end with the unique ID, so pages never overlap."""
	order = {}
	for part in cstr(order_by or "creation desc").split(","):
		match = re.fullmatch(r"\s*(.+?)(?:\s+(asc|desc))?\s*", part, re.IGNORECASE)
		if match:
			order.setdefault(_get_column(_fieldname(match[1])), cstr(match[2]).lower() == "desc")
	order.setdefault("id", next(iter(order.values()), True))
	return list(order.items())


# Filters


def _normalize_filters(filters) -> Filters:
	filters = frappe.parse_json(filters) if isinstance(filters, str) else filters
	return filters if isinstance(filters, Filters) else Filters(filters or [], doctype=DOCTYPE)


def _reject_or_filters(or_filters):
	if or_filters:
		frappe.throw(_("Profiles do not support OR filters"))


def _split_id_search(filters) -> tuple[list, list[tuple[str, bool]]]:
	"""Separate the LIKE filters on the ID, because Supabase cannot run LIKE on UUIDs."""
	rest, search = [], []
	for condition in filters:
		operator = condition.operator.lower()
		if condition.fieldname == "name" and operator in ("like", "not like"):
			search.append((cstr(condition.value).strip(), operator == "like"))
		else:
			rest.append(condition)
	return rest, search


def _matches_search(row: dict[str, Any], search: list[tuple[str, bool]]) -> bool:
	return all(_matches_like(row["id"], pattern) == wanted for pattern, wanted in search)


def _apply_filters(query, filters):
	for condition in filters:
		query = _apply_filter(query, condition.fieldname, condition.operator.lower(), condition.value)
	return query


def _apply_filter(query, fieldname: str, operator: str, value: Any):
	column = _get_column(fieldname)
	is_empty = value in (None, "")
	result = None

	if fieldname == "active" or fieldname in CHECK_FIELDS:
		if operator in ("=", "!="):
			checked = bool(cint(value)) == (operator == "=")
			if fieldname == "active":
				result = query.eq(column, ACTIVE_STATUS) if checked else query.neq(column, ACTIVE_STATUS)
			else:
				result = query.eq(column, "true" if checked else "false")
	elif operator == "is" or (operator in ("=", "!=") and is_empty):
		is_set = cstr(value).lower() == "set" if operator == "is" else operator == "!="
		result = _apply_is_set(query, fieldname, column, is_set)
	elif fieldname in DATETIME_FIELDS:
		result = _apply_datetime_filter(query, column, operator, value)
	elif operator in ("=", "!=", "in", "not in"):
		values = value if isinstance(value, list | tuple) else [value]
		result = _apply_membership(query, fieldname, column, values, operator in ("!=", "not in"))
	elif fieldname in NUMBER_FIELDS and operator in COMPARISONS:
		result = query.filter(column, COMPARISONS[operator], flt(value))
	elif fieldname in NUMBER_FIELDS and operator == "between" and len(value) == 2:
		result = query.gte(column, flt(value[0])).lte(column, flt(value[1]))
	elif fieldname in TEXT_FIELDS and operator == "like":
		result = query.ilike(column, cstr(value))
	elif fieldname in TEXT_FIELDS and operator == "not like":
		result = query.or_(f"{column}.not.ilike.{_quote(value)},{column}.is.null")

	if result is None:
		frappe.throw(_("Filter {0} is not supported for {1}").format(operator, fieldname))
	return result


def _apply_is_set(query, fieldname: str, column: str, is_set: bool):
	# Frappe treats an empty string as "not set"
	if fieldname in TEXT_FIELDS:
		return query.neq(column, "") if is_set else query.or_(f'{column}.is.null,{column}.eq.""')
	return query.not_.is_(column, "null") if is_set else query.is_(column, "null")


def _apply_membership(query, fieldname: str, column: str, values, negate: bool):
	if fieldname in UUID_FIELDS:
		# Supabase rejects a malformed UUID, but it simply matches no profile.
		values = [parsed for value in values if (parsed := _parse_uuid(value))]
	elif fieldname in NUMBER_FIELDS:
		values = [flt(value) for value in values]

	criteria = f"({','.join(_quote(value) for value in values)})"
	if not negate:
		return query.filter(column, "in", criteria)
	if not values:
		return query
	# Frappe counts empty values as different, SQL does not
	return query.or_(f"{column}.not.in.{criteria},{column}.is.null")
