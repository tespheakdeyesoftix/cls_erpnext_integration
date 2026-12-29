"""Wholesale catalog API: 3-level category tree, product list and product detail.

Categories are ERPNext Item Groups counted below ``catalog.root_item_group``:
level 1 = Super Category, level 2 = Sub Category, level 3 = Category.
Prices come from the price list resolved server-side by
``homeall_ecommerce_integration.api.pricing.get_pricing_context``.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, get_url, nowdate

from homeall_ecommerce_integration.api.pricing import get_pricing_context
from homeall_ecommerce_integration.api.setting import get_channel_config
from homeall_ecommerce_integration.api.wholesales.v1 import visibility
from homeall_ecommerce_integration.api.wholesales.v1.cache import category_groups_key, category_tree_key

CHANNEL = "wholesales"

SORTS = {
	"name": "display_name ASC, i.name ASC",
	"newest": "i.creation DESC, i.name ASC",
	"price_asc": "sort_price IS NULL, sort_price ASC, i.name ASC",
	"price_desc": "sort_price IS NULL, sort_price DESC, i.name ASC",
}

_ITEM_FIELDS = """
	i.name AS item_code,
	TRIM(IFNULL(NULLIF(TRIM(i.custom_app_product_name), ''), i.item_name)) AS display_name,
	i.brand, i.item_group, i.image, i.stock_uom,
	i.custom_min_order_quantity, i.custom_is_new, i.custom_is_feature
"""


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_categories(parent: str | None = None):
	"""Return the category tree (or the subtree under ``parent``)."""
	config = get_channel_config(CHANNEL)
	catalog = config["catalog"]
	key = category_tree_key(config["cache"]["prefix"], catalog["root_item_group"])

	tree = frappe.cache.get_value(key)
	if tree is None:
		tree = _build_category_tree(catalog)
		frappe.cache.set_value(key, tree, expires_in_sec=cint(config["cache"]["ttl"]) or None)

	if not parent:
		return {"categories": tree}

	node = _find_node(tree, parent)
	if not node:
		frappe.throw(_("Category {0} not found.").format(parent), frappe.DoesNotExistError)
	return {"categories": node["children"], "parent": {k: v for k, v in node.items() if k != "children"}}


def _build_category_tree(catalog: dict) -> list[dict]:
	groups = _get_groups()
	root = _root_name(catalog, groups)
	children = _children_map(groups)
	max_depth = cint(catalog["max_depth"])
	level_names = catalog.get("level_names") or []
	translations = _load_translations("Item Group", _descendants(groups, root, max_depth=max_depth))

	def build(parent: str, level: int, seen: set) -> list[dict]:
		if level > max_depth:
			return []
		nodes = []
		for name in children.get(parent, []):
			if name in seen:  # guard against a cyclic parent_item_group
				continue
			g = groups[name]
			nodes.append(
				{
					"id": name,
					"name": (g["item_group_name"] or name).strip(),
					"image": _public_url(g["image"]),
					"level": level,
					"level_name": level_names[level - 1] if level <= len(level_names) else None,
					"sort_order": cint(g["custom_sort_order"]),
					"background_color": g["custom_background_color"] or None,
					"translations": translations.get(name, []),
					"children": build(name, level + 1, seen | {name}),
				}
			)
		return nodes

	tree = build(root, 1, {root})
	_sort_tree(tree)
	return tree


# Item Group hierarchy -------------------------------------------------------
# parent_item_group is the source of truth (it is what users edit in the desk);
# lft/rgt are not used because the nested set can be stale.


def _get_groups() -> dict[str, dict]:
	"""All visible Item Groups keyed by name. Cached; cleared on Item Group changes."""
	config = get_channel_config(CHANNEL)
	key = category_groups_key(config["cache"]["prefix"])
	groups = frappe.cache.get_value(key)
	if groups is None:
		group_sql, group_params = visibility.group_conditions("g")
		rows = frappe.db.sql(
			f"""
			SELECT g.name, g.item_group_name, g.parent_item_group, g.image,
				g.custom_sort_order, g.custom_background_color
			FROM `tabItem Group` g
			WHERE {group_sql}
			""",
			group_params,
			as_dict=True,
		)
		groups = {r.name: dict(r) for r in rows}
		frappe.cache.set_value(key, groups, expires_in_sec=cint(config["cache"]["ttl"]) or None)
	return groups


def _children_map(groups: dict[str, dict]) -> dict[str, list[str]]:
	children: dict[str, list[str]] = {}
	for name, g in groups.items():
		if g["parent_item_group"]:
			children.setdefault(g["parent_item_group"], []).append(name)
	return children


def _descendants(groups: dict[str, dict], name: str, max_depth: int | None = None) -> list[str]:
	"""``name`` plus every group below it (optionally only ``max_depth`` levels deep)."""
	children = _children_map(groups)
	result, seen, stack = [], {name}, [(name, 0)]
	while stack:
		current, depth = stack.pop()
		result.append(current)
		if max_depth is not None and depth >= max_depth:
			continue
		for child in children.get(current, []):
			if child not in seen:
				seen.add(child)
				stack.append((child, depth + 1))
	return result


def _root_name(catalog: dict, groups: dict[str, dict]) -> str:
	root = catalog["root_item_group"]
	if root not in groups:
		frappe.throw(_("Root Item Group {0} does not exist.").format(root))
	return root


def _scope_groups(catalog: dict, category: str | None) -> list[str]:
	"""Item Groups whose products are listed: the whole root tree, or one category subtree."""
	groups = _get_groups()
	in_root = _descendants(groups, _root_name(catalog, groups))
	if not category:
		return in_root
	if category not in set(in_root):
		frappe.throw(_("Category {0} not found.").format(category), frappe.DoesNotExistError)
	return _descendants(groups, category)


def _sort_tree(nodes: list[dict]):
	nodes.sort(key=lambda n: (n["sort_order"], n["name"]))
	for node in nodes:
		_sort_tree(node["children"])


def _find_node(nodes: list[dict], name: str) -> dict | None:
	for node in nodes:
		if node["id"] == name:
			return node
		found = _find_node(node["children"], name)
		if found:
			return found
	return None


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_products(
	category: str | None = None,
	search: str | None = None,
	brand: str | None = None,
	page: int = 1,
	page_size: int | None = None,
	sort: str = "name",
):
	"""Paginated product list, optionally filtered by category (any level), search and brand."""
	context = get_pricing_context(CHANNEL)
	catalog = get_channel_config(CHANNEL)["catalog"]

	page = max(cint(page), 1)
	page_size = cint(page_size) or cint(catalog["page_size"])
	page_size = min(max(page_size, 1), cint(catalog["max_page_size"]))
	if sort not in SORTS:
		frappe.throw(_("Invalid sort. Use one of: {0}").format(", ".join(SORTS)))

	where, params = _product_conditions(catalog, context, category=category, search=search, brand=brand)

	total = frappe.db.sql(f"SELECT COUNT(*) FROM `tabItem` i WHERE {where}", params)[0][0]

	sort_price_sql = ""
	if sort.startswith("price"):
		sort_price_sql = f", ({_stock_uom_price_subquery()}) AS sort_price"

	rows = frappe.db.sql(
		f"""
		SELECT {_ITEM_FIELDS} {sort_price_sql}
		FROM `tabItem` i
		WHERE {where}
		ORDER BY {SORTS[sort]}
		LIMIT %(limit)s OFFSET %(offset)s
		""",
		{**params, "limit": page_size, "offset": (page - 1) * page_size},
		as_dict=True,
	)

	items = _serialize_items(rows, context)
	return {
		"items": items,
		"page": page,
		"page_size": page_size,
		"total": total,
		"has_more": page * page_size < total,
		"price_list": context.price_list,
		"currency": context.currency,
	}


@frappe.whitelist(methods=["GET"])
def get_product(item_code: str):
	"""Full product detail for one item."""
	context = get_pricing_context(CHANNEL)
	catalog = get_channel_config(CHANNEL)["catalog"]

	where, params = _product_conditions(catalog, context)
	rows = frappe.db.sql(
		f"""
		SELECT {_ITEM_FIELDS}, i.description, i.custom_product_description
		FROM `tabItem` i
		WHERE {where} AND i.name = %(item_code)s
		""",
		{**params, "item_code": item_code},
		as_dict=True,
	)
	if not rows:
		frappe.throw(_("Product {0} not found.").format(item_code), frappe.DoesNotExistError)

	row = rows[0]
	product = _serialize_items([row], context)[0]
	product.update(
		{
			"description": row.custom_product_description or row.description or None,
			"photos": _load_photos(row.item_code, row.image),
			"breadcrumb": _category_breadcrumb(row.item_group, catalog),
			"translations": _load_translations("Item", [row.item_code]).get(row.item_code, []),
		}
	)
	return product


def _product_conditions(catalog: dict, context, category=None, search=None, brand=None):
	item_sql, params = visibility.item_conditions("i")
	conditions = [item_sql]

	# Always restrict to the configured tree; narrow to a category subtree if given.
	conditions.append("i.item_group IN %(scope_groups)s")
	params["scope_groups"] = tuple(_scope_groups(catalog, category))

	if search:
		conditions.append(
			"(i.name LIKE %(search)s OR i.item_name LIKE %(search)s"
			" OR i.custom_app_product_name LIKE %(search)s OR i.custom_search_text LIKE %(search)s)"
		)
		params["search"] = f"%{_escape_like(search.strip())}%"

	if brand:
		conditions.append("i.brand = %(brand)s")
		params["brand"] = brand

	params.update(price_list=context.price_list, customer=context.customer or "", today=nowdate())
	return " AND ".join(conditions), params


def _stock_uom_price_subquery() -> str:
	"""Correlated subquery: the item's stock-UOM rate in the resolved price list (for sorting)."""
	return f"""
		SELECT ip.price_list_rate FROM `tabItem Price` ip
		WHERE ip.item_code = i.name AND {_PRICE_ROW_FILTER}
			AND (ip.uom = i.stock_uom OR IFNULL(ip.uom, '') = '')
		ORDER BY IFNULL(ip.customer, '') = '' ASC, ip.valid_from DESC
		LIMIT 1
	"""


# Valid selling rows of the resolved price list: generic or for this customer,
# not batch-specific, and inside their validity dates.
_PRICE_ROW_FILTER = """
	ip.price_list = %(price_list)s AND ip.selling = 1
	AND IFNULL(ip.batch_no, '') = ''
	AND (IFNULL(ip.customer, '') = '' OR ip.customer = %(customer)s)
	AND (ip.valid_from IS NULL OR ip.valid_from <= %(today)s)
	AND (ip.valid_upto IS NULL OR ip.valid_upto >= %(today)s)
"""


def _serialize_items(rows: list[dict], context) -> list[dict]:
	if not rows:
		return []

	item_codes = [r.item_code for r in rows]
	stock_uoms = {r.item_code: r.stock_uom for r in rows}
	prices = _load_prices(item_codes, stock_uoms, context)
	uoms = _load_uoms(item_codes)
	fallback_images = _load_first_attachments([r.item_code for r in rows if not r.image])

	items = []
	for r in rows:
		stock_price = prices.get((r.item_code, r.stock_uom))
		sell_units = [{"uom": r.stock_uom, "conversion_factor": 1.0, "price": stock_price, "allow_order": True}]
		for u in uoms.get(r.item_code, []):
			if u.uom == r.stock_uom:
				continue
			price = prices.get((r.item_code, u.uom))
			if price is None and stock_price is not None:
				price = flt(stock_price * flt(u.conversion_factor))
			sell_units.append(
				{
					"uom": u.uom,
					"conversion_factor": flt(u.conversion_factor),
					"price": price,
					"allow_order": bool(u.custom_allow_online_order),
				}
			)

		items.append(
			{
				"item_code": r.item_code,
				"name": r.display_name,
				"brand": r.brand or None,
				"item_group": r.item_group,
				"image": _public_url(r.image) or fallback_images.get(r.item_code),
				"min_order_qty": flt(r.custom_min_order_quantity) or 1,
				"is_new": bool(r.custom_is_new),
				"is_feature": bool(r.custom_is_feature),
				"uom": r.stock_uom,
				"price": stock_price,
				"uoms": sell_units,
				"promotion": None,  # reserved for promotions (phase 2)
			}
		)
	return items


def _load_prices(item_codes: list[str], stock_uoms: dict, context) -> dict:
	"""``{(item_code, uom): rate}``; customer-specific rows win, then the latest valid_from."""
	rows = frappe.db.sql(
		f"""
		SELECT ip.item_code, ip.uom, ip.price_list_rate, ip.customer, ip.valid_from
		FROM `tabItem Price` ip
		WHERE ip.item_code IN %(item_codes)s AND {_PRICE_ROW_FILTER}
		""",
		{
			"item_codes": tuple(item_codes),
			"price_list": context.price_list,
			"customer": context.customer or "",
			"today": nowdate(),
		},
		as_dict=True,
	)

	best: dict[tuple, tuple] = {}
	for row in rows:
		# An Item Price without UOM applies to the stock UOM.
		key = (row.item_code, row.uom or stock_uoms.get(row.item_code))
		rank = (1 if row.customer else 0, str(row.valid_from or ""))
		if key not in best or rank > best[key][0]:
			best[key] = (rank, flt(row.price_list_rate))
	return {key: value for key, (_rank, value) in best.items()}


def _load_uoms(item_codes: list[str]) -> dict[str, list]:
	rows = frappe.db.sql(
		"""
		SELECT parent, uom, conversion_factor, custom_allow_online_order
		FROM `tabUOM Conversion Detail`
		WHERE parenttype = 'Item' AND parent IN %(item_codes)s AND custom_is_publish = 1
		ORDER BY idx
		""",
		{"item_codes": tuple(item_codes)},
		as_dict=True,
	)
	result: dict[str, list] = {}
	for row in rows:
		result.setdefault(row.parent, []).append(row)
	return result


def _item_files(item_codes: list[str]) -> list[dict]:
	if not item_codes:
		return []
	return frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": "Item",
			"attached_to_name": ["in", item_codes],
			"is_private": 0,
			"is_folder": 0,
		},
		fields=["attached_to_name", "file_url"],
		order_by="creation asc",
	)


def _load_first_attachments(item_codes: list[str]) -> dict[str, str]:
	result = {}
	for f in _item_files(item_codes):
		if f.file_url and f.attached_to_name not in result:
			result[f.attached_to_name] = _public_url(f.file_url)
	return result


def _load_photos(item_code: str, image: str | None) -> list[str]:
	urls = [_public_url(image)] if image else []
	urls += [_public_url(f.file_url) for f in _item_files([item_code]) if f.file_url]
	return list(dict.fromkeys(u for u in urls if u))


def _category_breadcrumb(item_group: str, catalog: dict) -> list[dict]:
	"""Super → Sub → Category path of ``item_group`` below the root (at most max_depth entries)."""
	groups = _get_groups()
	root = _root_name(catalog, groups)

	path, current = [], item_group
	while current and current != root:
		if current not in groups or current in path:  # outside the tree, or a cycle
			return []
		path.append(current)
		current = groups[current]["parent_item_group"]
	if current != root:
		return []

	level_names = catalog.get("level_names") or []
	return [
		{
			"id": name,
			"name": (groups[name]["item_group_name"] or name).strip(),
			"level": level,
			"level_name": level_names[level - 1] if level <= len(level_names) else None,
		}
		for level, name in enumerate(reversed(path), start=1)
		if level <= cint(catalog["max_depth"])
	]


def _load_translations(parenttype: str, names: list[str]) -> dict[str, list]:
	if not names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT parent, language, title FROM `tabApp Translations`
		WHERE parenttype = %(parenttype)s AND parentfield = 'custom_translation' AND parent IN %(names)s
		ORDER BY parent, idx
		""",
		{"parenttype": parenttype, "names": tuple(names)},
		as_dict=True,
	)
	result: dict[str, list] = {}
	for row in rows:
		result.setdefault(row.parent, []).append({"language": row.language, "title": row.title})
	return result


def _escape_like(value: str) -> str:
	return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _public_url(path: str | None) -> str | None:
	"""Make site-relative file paths absolute; keep full (R2/https) URLs as they are."""
	path = (path or "").strip()
	if not path:
		return None
	if path.startswith(("http://", "https://")):
		return path
	return get_url(path)
