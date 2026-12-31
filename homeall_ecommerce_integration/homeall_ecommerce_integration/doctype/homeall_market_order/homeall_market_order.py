# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

"""Virtual DocType that shows the Supabase `orders` table, the way RQ Job shows Redis jobs.

The fields are read-only. Only a Workflow action changes an order, through `api.v1.orders`.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import frappe
import httpx
from frappe import _
from frappe.model.document import Document
from frappe.model.workflow import get_workflow_name
from frappe.types.filter import Filters
from frappe.utils import cint, cstr, flt, get_datetime, get_timespan_date_range
from frappe.utils.data import convert_utc_to_timezone, get_system_timezone
from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import orders
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)

DOCTYPE = "Homeall Market Order"
TABLE = "orders"
SOURCE = "Supabase"
FETCH_BATCH_SIZE = 500
ID_BATCH_SIZE = 100  # IDs travel in the URL, so keep each request short

# Supabase status -> Workflow State. MariaDB ignores case in names, so a state called "pending" would
# clash with Frappe's own "Pending". The labels are the ones in homeall_market_order_status.js.
WORKFLOW_STATES = {
	"pending": "កំពុងរង់ចាំ",
	"accepted": "ទទួលការកុម្ម៉ង",
	"rejected": "បដិសេធការកុម្ម៉ង",
	"processing": "កំពុងរៀបចំ",
	"out_for_delivery": "កំពុងដឹកជញ្ជូន",
	"delivered": "បានប្រគល់",
	"completed": "បានបញ្ចប់",
	"cancelled": "បានលុបចោល",
}
STATUS_BY_STATE = {state: status for status, state in WORKFLOW_STATES.items()}

# DocType field -> Supabase column, where the names differ
STANDARD_COLUMNS = {
	"name": "id",
	"creation": "created_at",
	"modified": "updated_at",
	"workflow_state": "status",
}
UUID_COLUMNS = frozenset(
	{
		"id",
		"user_id",
		"idempotency_key",
		"delivery_address_id",
		"pricing_user_type_id",
		"shipping_quote_id",
	}
)
DATETIME_COLUMNS = frozenset({"created_at", "updated_at", "payment_expires_at"})
NUMBER_COLUMNS = frozenset(
	{
		"total_quantity",
		"subtotal",
		"product_discount_amount",
		"cart_discount_amount",
		"discount_amount",
		"tax_amount",
		"shipping_amount",
		"total_amount",
	}
)
TEXT_COLUMNS = frozenset(
	{
		"status",
		"erp_customer",
		"pricing_user_type_name",
		"erp_order_number",
		"erp_sync_status",
		"currency",
		"note",
		"payment_method",
		"payment_status",
		"payment_transaction_id",
		"payment_reference",
		"payment_qr_image_url",
	}
)
JSON_COLUMNS = frozenset({"delivery_address_snapshot", "shipping_snapshot"})
SEARCHABLE_COLUMNS = UUID_COLUMNS | DATETIME_COLUMNS | NUMBER_COLUMNS | TEXT_COLUMNS
ORDER_COLUMNS = SEARCHABLE_COLUMNS | JSON_COLUMNS
# Always returned: the list needs them to build the name, the timestamps and the currency format.
REQUIRED_COLUMNS = frozenset({"id", "created_at", "updated_at", "status", "currency"})

ITEM_FIELDS = (
	"erp_item_code",
	"product_name",
	"line_type",
	"shipping_warehouse",
	"uom",
	"quantity",
	"base_unit_price",
	"unit_price",
	"product_discount_amount",
	"cart_discount_amount",
	"discount_amount",
	"tax_amount",
	"line_total",
)
COMPARISONS = {">": "gt", "<": "lt", ">=": "gte", "<=": "lte"}


class HomeallMarketOrder(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.homeall_market_order_item.homeall_market_order_item import (
			HomeallMarketOrderItem,
		)

		cart_discount_amount: DF.Currency
		created_at: DF.Datetime | None
		currency: DF.Link | None
		delivery_address_id: DF.Data | None
		delivery_address_snapshot: DF.Code | None
		discount_amount: DF.Currency
		erp_customer: DF.Data | None
		erp_order_number: DF.Data | None
		erp_sync_status: DF.Literal["pending", "processing", "synced", "failed", "cancelled"]
		idempotency_key: DF.Data | None
		items: DF.Table[HomeallMarketOrderItem]
		note: DF.Text | None
		payment_expires_at: DF.Datetime | None
		payment_method: DF.Literal["cash_on_delivery", "aba_qr_pay"]
		payment_qr_image_url: DF.Data | None
		payment_reference: DF.Data | None
		payment_status: DF.Literal[
			"pay_on_delivery", "pending", "paid", "failed", "expired", "cancelled", "refunded"
		]
		payment_transaction_id: DF.Data | None
		pricing_user_type_id: DF.Data | None
		pricing_user_type_name: DF.Data | None
		product_discount_amount: DF.Currency
		shipping_amount: DF.Currency
		shipping_quote_id: DF.Data | None
		shipping_snapshot: DF.Code | None
		status: DF.Literal[
			"pending",
			"accepted",
			"rejected",
			"processing",
			"out_for_delivery",
			"delivered",
			"completed",
			"cancelled",
		]
		subtotal: DF.Currency
		tax_amount: DF.Currency
		total_amount: DF.Currency
		total_quantity: DF.Float
		updated_at: DF.Datetime | None
		user_id: DF.Data | None
		workflow_state: DF.Link | None
	# end: auto-generated types

	def load_from_db(self, *args, **kwargs):
		order_id = _parse_uuid(self.name)
		rows = []
		if order_id:
			with _supabase_errors():
				query = init_supabase().table(TABLE).select("*,items:order_items(*)")
				rows = query.eq("id", order_id).limit(1).execute().data or []
		if not rows:
			frappe.throw(_("Order {0} not found").format(self.name), frappe.DoesNotExistError)

		order = _to_doc(rows[0])
		order["items"] = _to_items(rows[0])
		self.init_from_dict(order)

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
		names = [_fieldname(field) for field in ([pluck] if pluck else fields or ["name"])]
		order = _parse_order_by(order_by)
		with _supabase_errors():
			rows = _fetch_rows(
				_normalize_filters(filters), _columns_for(names), order, cint(start), cint(page_length)
			)

		docs = [_to_doc(row) for row in rows]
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
				return sum(1 for _id in _iter_matching_ids(client, filters, search, [("created_at", True)]))
			query = _apply_filters(client.table(TABLE).select("id", count="exact"), filters)
			return query.limit(1).execute().count or 0

	@staticmethod
	def get_stats(**kwargs):
		return {}

	def db_insert(self, *args, **kwargs):
		_throw_read_only()

	def db_update(self, *args, **kwargs):
		"""Send a Workflow action to Supabase. Any other change is refused.

		Frappe has already checked the user's Write permission and the transition at this point.
		"""
		previous = self.get_doc_before_save()
		status = STATUS_BY_STATE.get(self.workflow_state)
		if (
			not previous
			or not status
			or self.workflow_state == previous.workflow_state
			or not get_workflow_name(self.doctype, self)
		):
			_throw_read_only()

		orders.update_order_status(self.name, status, self.get("status_reason"))
		self.status_reason = None
		self.load_from_db()

	def delete(self, *args, **kwargs):
		_throw_read_only()


def _throw_read_only():
	frappe.throw(_("Homeall Market Order is read-only."), frappe.PermissionError)


@contextmanager
def _supabase_errors() -> Iterator[None]:
	"""Log a failed Supabase request and show the user a message without its details."""
	try:
		yield
	except (APIError, httpx.HTTPError):
		frappe.log_error(title="Homeall Market Order: Supabase request failed")
		frappe.throw(_("Could not load orders from Supabase. Please try again later."))


# Rows


def _to_local(value: str | None) -> datetime | None:
	"""Convert a Supabase timestamp to a naive datetime in the system time zone, as Frappe stores them."""
	if not value:
		return None
	return convert_utc_to_timezone(datetime.fromisoformat(value), get_system_timezone()).replace(tzinfo=None)


def _to_doc(row: dict[str, Any]) -> frappe._dict:
	# No Frappe user owns these orders. With an empty owner, the form names the viewer as the creator.
	doc = frappe._dict(doctype=DOCTYPE, docstatus=0, owner=SOURCE, modified_by=SOURCE)
	for column in ORDER_COLUMNS & row.keys():
		value = row[column]
		if column in DATETIME_COLUMNS:
			value = _to_local(value)
		elif column in JSON_COLUMNS and value is not None:
			value = frappe.as_json(value)
		if column != "id":
			doc[column] = value

	doc.name = row["id"]
	doc.creation = doc.created_at
	doc.modified = doc.updated_at
	doc.workflow_state = WORKFLOW_STATES.get(row.get("status"), row.get("status"))
	return doc


def _to_items(row: dict[str, Any]) -> list[dict[str, Any]]:
	items = sorted(row.get("items") or [], key=lambda item: (cstr(item.get("created_at")), item["id"]))
	return [
		{"name": item["id"], "idx": idx, **{field: item.get(field) for field in ITEM_FIELDS}}
		for idx, item in enumerate(items, start=1)
	]


# Queries


def _fieldname(field: Any) -> str:
	"""Return the bare name of a field sent as "`tabHomeall Market Order`.`status`"."""
	return cstr(field).rsplit(".", 1)[-1].strip("` ")


def _columns_for(fieldnames: list[str]) -> str:
	if "*" in fieldnames:
		return ",".join(sorted(ORDER_COLUMNS))
	columns = {STANDARD_COLUMNS.get(name, name) for name in fieldnames}
	return ",".join(sorted((columns & ORDER_COLUMNS) | REQUIRED_COLUMNS))


def _get_column(fieldname: str) -> str:
	column = STANDARD_COLUMNS.get(fieldname, fieldname)
	if column not in SEARCHABLE_COLUMNS:
		frappe.throw(_("Orders cannot be filtered or sorted by {0}").format(fieldname))
	return column


def _parse_order_by(order_by: str | None) -> list[tuple[str, bool]]:
	"""Return (column, descending) pairs that always end with the unique ID, so pages never overlap."""
	order = {}
	for part in cstr(order_by or "creation desc").split(","):
		match = re.fullmatch(r"\s*(.+?)(?:\s+(asc|desc))?\s*", part, re.IGNORECASE)
		if match:
			order.setdefault(_get_column(_fieldname(match[1])), cstr(match[2]).lower() == "desc")
	order.setdefault("id", next(iter(order.values()), True))
	return list(order.items())


def _apply_order(query, order: list[tuple[str, bool]]):
	for column, desc in order:
		query = query.order(column, desc=desc, nullsfirst=not desc)  # as in MariaDB
	return query


def _fetch_rows(filters: Filters, columns: str, order, start: int, page_length: int) -> list[dict]:
	filters, search = _split_id_search(filters)
	client = init_supabase()
	if search:
		ids = []
		for position, order_id in enumerate(_iter_matching_ids(client, filters, search, order)):
			if position >= start + page_length:
				break
			if position >= start:
				ids.append(order_id)
		return _fetch_by_ids(client, columns, ids)

	rows = []
	while len(rows) < page_length:
		size = min(FETCH_BATCH_SIZE, page_length - len(rows))
		first = start + len(rows)
		query = _apply_order(_apply_filters(client.table(TABLE).select(columns), filters), order)
		batch = query.range(first, first + size - 1).execute().data or []
		rows.extend(batch)
		if len(batch) < size:
			break
	return rows


def _fetch_by_ids(client, columns: str, ids: list[str]) -> list[dict]:
	rows = {}
	for i in range(0, len(ids), ID_BATCH_SIZE):
		query = client.table(TABLE).select(columns).in_("id", ids[i : i + ID_BATCH_SIZE])
		rows.update({row["id"]: row for row in query.execute().data or []})
	return [rows[order_id] for order_id in ids if order_id in rows]


def _iter_matching_ids(client, filters: Filters, search: list[tuple[str, bool]], order) -> Iterator[str]:
	"""Yield the IDs that match a partial ID search. Supabase cannot run LIKE on UUIDs, so match them here."""
	first = 0
	while True:
		query = _apply_order(_apply_filters(client.table(TABLE).select("id"), filters), order)
		batch = query.range(first, first + FETCH_BATCH_SIZE - 1).execute().data or []
		for row in batch:
			if all(_matches_like(row["id"], pattern) == wanted for pattern, wanted in search):
				yield row["id"]
		if len(batch) < FETCH_BATCH_SIZE:
			return
		first += len(batch)


# Filters


def _normalize_filters(filters) -> Filters:
	filters = frappe.parse_json(filters) if isinstance(filters, str) else filters
	return filters if isinstance(filters, Filters) else Filters(filters or [], doctype=DOCTYPE)


def _reject_or_filters(or_filters):
	if or_filters:
		frappe.throw(_("Orders do not support OR filters"))


def _split_id_search(filters: Filters) -> tuple[list, list[tuple[str, bool]]]:
	"""Separate the LIKE filters on the order ID from the ones Supabase can run."""
	rest, search = [], []
	for condition in filters:
		operator = condition.operator.lower()
		if _get_column(condition.fieldname) == "id" and operator in ("like", "not like"):
			search.append((cstr(condition.value).strip(), operator == "like"))
		else:
			rest.append(condition)
	return rest, search


def _matches_like(value: str, pattern: str) -> bool:
	regex = "".join({"%": ".*", "_": "."}.get(char, re.escape(char)) for char in pattern)
	return re.fullmatch(regex, value, re.IGNORECASE) is not None


def _parse_uuid(value: Any) -> str | None:
	try:
		return str(UUID(cstr(value).strip()))
	except ValueError:
		return None


def _quote(value: Any) -> str:
	"""Quote a value inside a PostgREST list or OR expression."""
	return '"' + cstr(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _is_date_only(value: Any) -> bool:
	if isinstance(value, datetime):
		return False
	return isinstance(value, date) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", cstr(value).strip()) is not None


def _to_utc(value: Any, add_days: int = 0) -> str:
	"""Convert a date or datetime in the system time zone to a UTC timestamp for Supabase."""
	try:
		local = get_datetime(value)
	except (ValueError, TypeError):
		local = None
	if not local:
		frappe.throw(_("{0} is not a valid date").format(value))
	local = (local + timedelta(days=add_days)).replace(tzinfo=ZoneInfo(get_system_timezone()))
	return local.astimezone(UTC).isoformat()


def _apply_filters(query, filters):
	for condition in filters:
		query = _apply_filter(query, condition.fieldname, condition.operator.lower(), condition.value)
	return query


def _apply_filter(query, fieldname: str, operator: str, value: Any):
	column = _get_column(fieldname)
	if fieldname == "workflow_state":
		if isinstance(value, list | tuple):
			value = [STATUS_BY_STATE.get(state, state) for state in value]
		else:
			value = STATUS_BY_STATE.get(value, value)

	if operator == "is":
		return _apply_is_set(query, column, cstr(value).lower() == "set")
	if operator in ("=", "!=") and value in (None, ""):
		return _apply_is_set(query, column, operator == "!=")

	if column in DATETIME_COLUMNS:
		result = _apply_datetime_filter(query, column, operator, value)
	elif operator in ("=", "!=", "in", "not in"):
		values = value if isinstance(value, list | tuple) else [value]
		result = _apply_membership(query, column, values, negate=operator in ("!=", "not in"))
	elif column in NUMBER_COLUMNS and operator in COMPARISONS:
		result = query.filter(column, COMPARISONS[operator], flt(value))
	elif column in NUMBER_COLUMNS and operator == "between" and len(value) == 2:
		result = query.gte(column, flt(value[0])).lte(column, flt(value[1]))
	elif column in TEXT_COLUMNS and operator == "like":
		result = query.ilike(column, cstr(value))
	elif column in TEXT_COLUMNS and operator == "not like":
		result = query.or_(f"{column}.not.ilike.{_quote(value)},{column}.is.null")
	else:
		result = None

	if result is None:
		frappe.throw(_("Filter {0} is not supported for {1}").format(operator, fieldname))
	return result


def _apply_is_set(query, column: str, is_set: bool):
	# Frappe treats an empty string as "not set"
	if column in TEXT_COLUMNS:
		return query.neq(column, "") if is_set else query.or_(f'{column}.is.null,{column}.eq.""')
	return query.not_.is_(column, "null") if is_set else query.is_(column, "null")


def _apply_membership(query, column: str, values, negate: bool):
	if column in UUID_COLUMNS:
		# Supabase rejects a malformed UUID, but it simply matches no order.
		values = [parsed for value in values if (parsed := _parse_uuid(value))]
	elif column in NUMBER_COLUMNS:
		values = [flt(value) for value in values]

	criteria = f"({','.join(_quote(value) for value in values)})"
	if not negate:
		return query.filter(column, "in", criteria)
	if not values:
		return query
	# Frappe counts empty values as different, SQL does not
	return query.or_(f"{column}.not.in.{criteria},{column}.is.null")


def _apply_datetime_filter(query, column: str, operator: str, value: Any):
	if operator == "timespan":
		value = get_timespan_date_range(cstr(value).lower())
		operator = "between"
	elif operator == "=" and _is_date_only(value):
		value = (value, value)
		operator = "between"

	if operator == "between" and value and len(value) == 2:
		start, end = value
		query = query.gte(column, _to_utc(start))
		# A date without a time includes the whole day
		return query.lt(column, _to_utc(end, add_days=1)) if _is_date_only(end) else query.lte(column, _to_utc(end))
	if operator == "=":
		return query.eq(column, _to_utc(value))
	if operator in COMPARISONS:
		return query.filter(column, COMPARISONS[operator], _to_utc(value))
	return None
