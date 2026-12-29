"""Cache keys and invalidation for the customer-facing catalog APIs."""

import frappe

from homeall_ecommerce_integration.api.setting import get_cache_prefixes


def category_tree_key(prefix: str, root: str) -> str:
	return f"{prefix}:category:tree:{root}"


def category_groups_key(prefix: str) -> str:
	return f"{prefix}:category:groups"


def clear_category_cache(doc=None, method=None):
	"""doc_events handler for Item Group: drop every channel's category cache."""
	for prefix in get_cache_prefixes():
		frappe.cache.delete_keys(f"{prefix}:category:*")
