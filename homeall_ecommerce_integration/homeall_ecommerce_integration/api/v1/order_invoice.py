"""Create ERPNext Sales Invoices from the prices saved on Supabase orders."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import frappe
from frappe import _
from frappe.utils import cstr, flt

ORDER_LINK_FIELD = "custom_online_order_id"
GENERAL_CUSTOMER = "App User"
BUSINESS_UNIT = "Homeall Market"
INVOICE_STATUSES = frozenset({"accepted", "processing", "out_for_delivery", "delivered", "completed"})
# Supabase payment method -> Mode of Payment. It needs a default account for the invoice's company.
PAYMENT_MODES = {"aba_qr_pay": "ABA Bank-USD-000580108"}
INVOICE_ORDER_FIELDS = (
	"id,user_id,erp_customer,currency,cart_discount_amount,tax_amount,shipping_amount,total_amount,"
	"payment_method,payment_status,payment_transaction_id,note,delivery_address_snapshot,"
	"items:order_items(id,erp_item_code,line_type,uom,quantity,base_unit_price,unit_price,shipping_warehouse)"
)


def _decimal(value: Any) -> Decimal:
	return Decimal(str(value or 0))


def get_order_invoice(order_id: str, for_update: bool = False) -> str | None:
	"""Return the draft or submitted invoice of an order. Cancelled invoices do not count."""
	if not frappe.get_meta("Sales Invoice").has_field(ORDER_LINK_FIELD):
		return None
	return frappe.db.get_value(
		"Sales Invoice",
		{ORDER_LINK_FIELD: order_id, "docstatus": ["<", 2]},
		"name",
		for_update=for_update,
	)


def resolve_customer(order: dict[str, Any]) -> str:
	# The saved ID can be stale: the Customer may since have been renamed, merged or deleted.
	
	customer = order.get("erp_customer")
	if customer and frappe.db.exists("Customer", customer):
		return customer
	
	if order.get("user_id"):
		customer = frappe.db.get_value("App User", order["user_id"], "party")
		if customer and frappe.db.exists("Customer", customer):
			return customer
	customer = frappe.db.exists("Customer", GENERAL_CUSTOMER) or frappe.db.get_value(
		"Customer", {"customer_name": GENERAL_CUSTOMER}, "name"
	)
	
	if not customer:
		frappe.throw(
			_("This order has no valid ERP Customer, and the Customer {0} does not exist. Create it first.").format(
				GENERAL_CUSTOMER
			)
		)
	return customer


def _resolve_company(items: list[dict[str, Any]]) -> str:
	import erpnext

	companies = set()
	for warehouse in sorted({item["shipping_warehouse"] for item in items if item.get("shipping_warehouse")}):
		company = frappe.db.get_value("Warehouse", warehouse, "company")
		if not company:
			frappe.throw(_("The order's warehouse {0} does not exist in ERPNext.").format(warehouse))
		companies.add(company)
	if len(companies) > 1:
		frappe.throw(_("The order's warehouses belong to different companies, so one invoice cannot be created."))

	company = companies.pop() if companies else erpnext.get_default_company()
	if not company:
		frappe.throw(_("Set a default Company before creating Sales Invoices from online orders."))
	return company


def _get_dimensions() -> dict[str, str]:
	"""Return the values the Sales Invoice form fills when staff choose the Business Unit."""
	if not frappe.db.exists("Business Unit", BUSINESS_UNIT):
		frappe.throw(_("The Business Unit {0} does not exist. Create it first.").format(BUSINESS_UNIT))
	unit = frappe.get_cached_doc("Business Unit", BUSINESS_UNIT)
	dimensions = {
		"business_unit": BUSINESS_UNIT,
		"business_line": unit.business_line,
		"cost_center": next((row.cost_center for row in unit.cost_center if row.cost_center), None),
		"branch": next((row.branch for row in unit.branch if row.branch), None),
	}
	return {field: value for field, value in dimensions.items() if value}


def _resolve_uom(item_code: str, uom: str) -> str:
	"""Return the current name of a UOM that was renamed after the order was placed."""
	if frappe.db.exists("UOM", uom):
		return uom
	# Frappe notes each rename and merge on the UOM, and keeps the note on its current name.
	names = frappe.get_all(
		"Comment",
		filters={
			"reference_doctype": "UOM",
			"comment_type": "Edit",
			"content": ["like", f"%<strong>{uom}</strong>%"],
		},
		pluck="reference_name",
	)
	item_uoms = frappe.get_all(
		"UOM Conversion Detail", filters={"parenttype": "Item", "parent": item_code}, pluck="uom"
	)
	matches = set(names) & set(item_uoms)
	if len(matches) != 1:
		frappe.throw(_("UOM {0} of Item {1} does not exist in ERPNext.").format(uom, item_code))
	return matches.pop()


def _build_item(item: dict[str, Any]) -> dict[str, Any]:
	from erpnext.stock.get_item_details import get_conversion_factor

	item_code = item["erp_item_code"]
	if not frappe.db.exists("Item", item_code):
		frappe.throw(_("Item {0} does not exist in ERPNext.").format(item_code))

	uom = _resolve_uom(item_code, item["uom"])
	is_free = item.get("line_type") == "free"
	rate = Decimal(0) if is_free else _decimal(item["unit_price"])
	price_list_rate = Decimal(0) if is_free else _decimal(item["base_unit_price"])
	row = {
		"item_code": item_code,
		"qty": flt(item["quantity"]),
		"uom": uom,
		"conversion_factor": get_conversion_factor(item_code, uom, throw_if_missing=True)[
			"conversion_factor"
		],
		"price_list_rate": float(price_list_rate),
		"discount_amount": float(max(price_list_rate - rate, Decimal(0))),
		"rate": float(rate),
		"is_free_item": int(is_free),
	}
	if item.get("shipping_warehouse"):
		row["warehouse"] = item["shipping_warehouse"]
	return row


def _set_khr_exchange_rate(invoice: Any) -> None:
	"""Fill the rate the Sales Invoice form fetches in the browser, from the same source."""
	from erpnext.setup.utils import get_exchange_rate

	if not invoice.meta.has_field("custom_exchange_rate_khr"):
		return
	rate = flt(get_exchange_rate(invoice.currency, "KHR", invoice.posting_date, "for_selling"))
	if not rate:
		frappe.throw(
			_("No selling rate from {0} to KHR for {1}. Add it in Currency Exchange first.").format(
				invoice.currency, invoice.posting_date
			)
		)
	invoice.custom_exchange_rate_khr = rate


def _get_payment_mode(order: dict[str, Any], company: str) -> str | None:
	"""Return the Mode of Payment of an order the customer has already paid, or None."""
	if order.get("payment_status") != "paid":
		return None
	mode = PAYMENT_MODES.get(order.get("payment_method"))
	if mode and not frappe.db.get_value(
		"Mode of Payment Account", {"parent": mode, "company": company}, "default_account"
	):
		frappe.throw(
			_("Set a default account for {0} in Mode of Payment {1} before accepting this paid order.").format(
				company, mode
			)
		)
	return mode


def _add_payment(invoice: Any, mode: str, transaction_id: str | None) -> None:
	"""Pay the invoice in full. The delivery fee is not invoiced, so it is not in the payment either."""
	invoice.is_pos = 1
	invoice.append(
		"payments",
		{"mode_of_payment": mode, "amount": invoice.grand_total, "reference_no": transaction_id},
	)


def ignore_pos_profile(doc: Any, method: str | None = None) -> None:
	"""Keep the checkout prices when staff save or submit the invoice of an online order.

	ERPNext gives every invoice with a payment a POS Profile, which can add taxes and change the price list.
	"""
	if doc.get(ORDER_LINK_FIELD) and not doc.get("pos_profile"):
		doc.flags.ignore_pos_profile = True


def _build_remarks(order: dict[str, Any], customer: str) -> str:
	address = order.get("delivery_address_snapshot") or {}
	lines = [f"Online Order: {order['id']}"]
	for label, value in (
		("Recipient", address.get("recipient_name")),
		("Phone", address.get("phone")),
		("Payment Method", order.get("payment_method")),
		("Note", order.get("note")),
	):
		if value:
			lines.append(f"{label}: {cstr(value)}")
	if order.get("erp_customer") and order["erp_customer"] != customer:
		lines.append(f"Order customer not found in ERPNext: {order['erp_customer']}")
	if _decimal(order.get("shipping_amount")):
		lines.append(f"Delivery fee not invoiced: {order['shipping_amount']} {order['currency']}")
	return "\n".join(lines)


def create_draft_invoice(client: Any, order_id: str) -> str:
	if not frappe.get_meta("Sales Invoice").has_field(ORDER_LINK_FIELD):
		frappe.throw(_("The Sales Invoice online order field is missing. Run bench migrate first."))

	rows = client.table("orders").select(INVOICE_ORDER_FIELDS).eq("id", order_id).limit(1).execute().data or []
	if not rows:
		frappe.throw(_("Order not found."), frappe.DoesNotExistError)
	order = rows[0]
	items = order.get("items") or []
	if not items:
		frappe.throw(_("The order has no items to invoice."))
	if _decimal(order.get("tax_amount")):
		frappe.throw(_("Orders with tax cannot be invoiced automatically. Create the Sales Invoice manually."))

	customer = resolve_customer(order)
	company = _resolve_company(items)
	payment_mode = _get_payment_mode(order, company)
	dimensions = _get_dimensions()
	invoice = frappe.new_doc("Sales Invoice")
	invoice.update(
		{
			"customer": customer,
			"company": company,
			"currency": order["currency"],
			"update_stock": 1,
			"ignore_pricing_rule": 1,
			"disable_rounded_total": 1,
			"apply_discount_on": "Grand Total",
			"discount_amount": float(_decimal(order.get("cart_discount_amount"))),
			"remarks": _build_remarks(order, customer),
			ORDER_LINK_FIELD: order_id,
			**dimensions,
		}
	)
	for item in items:
		invoice.append("items", {**_build_item(item), **dimensions})

	# Checkout prices are final: do not let customer, company or item defaults add tax.
	invoice.flags.dont_auto_add_taxes = True
	invoice.set_missing_values()
	invoice.taxes_and_charges = None
	invoice.set("taxes", [])
	_set_khr_exchange_rate(invoice)
	# A Before Validate script derives the KHR amount from the total, so it must exist before insert.
	invoice.calculate_taxes_and_totals()
	if payment_mode:
		_add_payment(invoice, payment_mode, order.get("payment_transaction_id"))
	invoice.insert()

	expected = _decimal(order["total_amount"]) - _decimal(order.get("shipping_amount"))
	if abs(_decimal(invoice.grand_total) - expected) >= Decimal("0.005"):
		frappe.throw(
			_("The Sales Invoice total {0} does not match the order total without delivery {1}.").format(
				invoice.grand_total, expected
			)
		)
	return invoice.name
