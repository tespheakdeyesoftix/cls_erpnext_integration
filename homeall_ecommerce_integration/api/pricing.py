from collections.abc import Callable

import frappe
from frappe import _

from homeall_ecommerce_integration.api.setting import get_channel_config


def _customer_default_price_list(user: str, customer: dict | None) -> str | None:
	return customer.default_price_list if customer else None


def _user_custom_price_list(user: str, customer: dict | None) -> str | None:
	price_lists = parse_user_price_lists(user)
	return price_lists[0] if price_lists else None


# name -> fn(user, customer) -> price list name | None
# Add a resolver here and reference its name in api/setting.py CHANNELS.
RESOLVERS: dict[str, Callable[[str, dict | None], str | None]] = {
	"customer_default_price_list": _customer_default_price_list,
	"user_custom_price_list": _user_custom_price_list,
}


def parse_user_price_lists(user: str) -> list[str]:
	"""User.custom_price_list stores price list names as comma-separated values."""
	value = frappe.db.get_value("User", user, "custom_price_list") or ""
	return [name.strip() for name in value.split(",") if name.strip()]


def get_user_customer(user: str) -> dict | None:
	"""The Customer linked to ``user`` through User.custom_customer, if any."""
	customer_name = frappe.db.get_value("User", user, "custom_customer")
	if not customer_name:
		return None

	customer = frappe.db.get_value(
		"Customer",
		customer_name,
		["name", "customer_name", "customer_group", "default_price_list", "disabled"],
		as_dict=True,
	)
	if not customer:
		return None
	if customer.disabled:
		frappe.throw(_("Your customer account is disabled."), frappe.PermissionError)
	return customer


def _valid_selling_price_list(name: str | None) -> dict | None:
	if not name:
		return None
	price_list = frappe.db.get_value(
		"Price List", name, ["name", "currency", "enabled", "selling"], as_dict=True
	)
	if price_list and price_list.enabled and price_list.selling:
		return price_list
	return None


def get_pricing_context(channel: str) -> frappe._dict:
	"""Resolve ``{user, customer, customer_name, price_list, currency}`` for the session user."""
	user = frappe.session.user
	if not user or user == "Guest":
		frappe.throw(_("Please log in to continue."), frappe.PermissionError)

	config = get_channel_config(channel)["price_list"]
	customer = get_user_customer(user)

	price_list = None
	for resolver_name in config.get("resolvers") or []:
		resolver = RESOLVERS.get(resolver_name)
		if not resolver:
			frappe.log_error(
				title="Unknown price list resolver",
				message=f"Channel {channel}: resolver '{resolver_name}' is not registered.",
			)
			continue
		price_list = _valid_selling_price_list(resolver(user, customer))
		if price_list:
			break

	if not price_list:
		default = config.get("default")
		price_list = _valid_selling_price_list(default)
		if not price_list:
			frappe.throw(
				_("Default price list {0} for {1} is missing, disabled or not a selling price list.").format(
					frappe.bold(default), channel
				)
			)

	return frappe._dict(
		user=user,
		customer=customer.name if customer else None,
		customer_name=customer.customer_name if customer else None,
		price_list=price_list.name,
		currency=price_list.currency,
	)
