"""Single place for wholesale catalog visibility rules.

The final rules (which categories / products wholesale customers may see) are
still to be agreed. Only this module should change when they are.
Each function returns ``(sql_fragment, params)`` to be AND-ed into a query.
"""


def item_conditions(alias: str = "i") -> tuple[str, dict]:
	"""Items eligible for the wholesale catalog."""
	return (
		f"{alias}.disabled = 0 AND {alias}.is_sales_item = 1 AND {alias}.has_variants = 0",
		{},
	)


def group_conditions(alias: str = "g") -> tuple[str, dict]:
	"""Item Groups eligible for the wholesale category tree (beyond being under the root)."""
	return ("1 = 1", {})
