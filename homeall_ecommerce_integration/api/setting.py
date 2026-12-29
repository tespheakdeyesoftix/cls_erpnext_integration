"""Channel configuration for the customer-facing APIs (wholesales, sale_forces, ...).

Defaults live in ``CHANNELS`` below. Any site can override any key without a
deploy by adding ``homeall_channels`` to its ``site_config.json``; the override
is deep-merged over the defaults, e.g.::

    "homeall_channels": {
        "wholesales": {
            "price_list": {"default": "Retail Price"},
            "catalog": {"root_item_group": "All Item Groups"}
        }
    }

Price list resolution
---------------------
``price_list.resolvers`` is an ordered list of resolver names registered in
``homeall_ecommerce_integration.api.pricing.RESOLVERS``. The first resolver that
returns an enabled *selling* Price List wins; otherwise ``price_list.default``
is used. To add a rule, register a resolver there and list its name here.
"""

import copy

import frappe

FALLBACK_PRICE_LIST = "Standard Selling"

# Kept for backwards compatibility with earlier drafts; not used by wholesales.
ALLOW_CATEGORYIES = []
EXCLUDE_CATEGORIES = []

_DEFAULT_CATALOG = {
	# Levels are counted below this group: its children are level 1.
	"root_item_group": "All Item Groups",
	"max_depth": 3,
	"level_names": ["super_category", "sub_category", "category"],
	"page_size": 20,
	"max_page_size": 100,
}

CHANNELS = {
	"wholesales": {
		"price_list": {
			# Wholesale customers: Customer.default_price_list (e.g. "Wholesale Price").
			# Everyone else (no Customer / no price list on it): the default below.
			"resolvers": ["customer_default_price_list"],
			"default": "Homeall Retail Price",
		},
		"catalog": copy.deepcopy(_DEFAULT_CATALOG),
		"cache": {"prefix": "wholesales", "ttl": 3600},
	},
	# Placeholder for the sales-team app; mirrors its current behaviour.
	"sale_forces": {
		"price_list": {
			"resolvers": ["user_custom_price_list"],
			"default": FALLBACK_PRICE_LIST,
		},
		"catalog": copy.deepcopy(_DEFAULT_CATALOG),
		"cache": {"prefix": "sale_forces", "ttl": 3600},
	},
}


def _deep_merge(base: dict, override: dict) -> dict:
	for key, value in (override or {}).items():
		if isinstance(value, dict) and isinstance(base.get(key), dict):
			_deep_merge(base[key], value)
		else:
			base[key] = value
	return base


def get_channel_config(channel: str) -> dict:
	"""Return the effective config for ``channel`` (defaults + site_config override)."""
	if channel not in CHANNELS:
		frappe.throw(f"Unknown channel: {channel}")

	config = copy.deepcopy(CHANNELS[channel])
	site_overrides = frappe.conf.get("homeall_channels") or {}
	return _deep_merge(config, site_overrides.get(channel) or {})


def get_cache_prefixes() -> list[str]:
	return [get_channel_config(channel)["cache"]["prefix"] for channel in CHANNELS]
