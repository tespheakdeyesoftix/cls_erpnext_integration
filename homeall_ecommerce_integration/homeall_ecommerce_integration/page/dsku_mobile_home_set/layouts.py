"""App Screen Layouts section of the DSKU Mobile Home Setting page: edit and publish the home screen layout.

A row of Supabase `app_screen_layouts` holds its blocks twice. Saving writes `draft_blocks`; publishing copies
them to `published_blocks`.
"""

import copy
import uuid
from datetime import UTC, datetime

import frappe
from frappe import _

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)
from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.dsku_mobile_home_set import (
	ITEM_LANGUAGES,
	_item_id,
	_json,
)

TABLE = "app_screen_layouts"
LAYOUT_KEY = "dsku-home"
NEW_BLOCK_PREFIX = "blk-new-"  # ids the page gives to blocks that are not saved yet

# A banner in first place is the hero, shown behind the app bar. It stays first, and only these banner display
# styles (`banners.layout_template`) work there. The other blocks are the body.
HERO_STYLES = {"single": "Single", "carousel": "Carousel"}
MAX_BODY_BLOCKS = 30

FEEDS = {"featured": "Featured"}


def _limit(default: int) -> dict:
	return {"kind": "number", "label": "Limit", "default": default}


def _choice(label: str, choices: dict) -> dict:
	return {"kind": "choice", "label": label, "choices": choices, "default": next(iter(choices))}


# The block types the page can add, and what it edits in each one's `settings`. The page builds its form from
# this, so a value the mobile app starts to support only has to be added here.
BLOCK_TYPES = {
	"banner": {
		"label": "Banner",
		"settings": {"banner_name": {"kind": "reference", "label": "Banner set", "table": "banners"}},
	},
	"shortcuts": {
		"label": "Shortcuts",
		"settings": {"shortcut_name": {"kind": "reference", "label": "Shortcut", "table": "app_shortcuts"}},
	},
	"flash_sales": {
		"label": "Flash sales",
		"titles": True,
		"show_title": True,
		"settings": {"limit": _limit(10)},
	},
	"promotions": {
		"label": "Promotions",
		"titles": True,
		"settings": {"limit": _limit(10), "presentation": _choice("Presentation", {"carousel": "Carousel"})},
	},
	"categories": {
		"label": "Categories",
		"titles": True,
		"settings": {
			"feed": _choice("Feed", FEEDS),
			"limit": _limit(12),
			"presentation": _choice("Presentation", {"carousel": "Carousel"}),
		},
	},
	"brands": {
		"label": "Brands",
		"titles": True,
		"settings": {
			"feed": _choice("Feed", FEEDS),
			"limit": _limit(18),
			"presentation": _choice("Presentation", {"feature_grid": "Feature grid"}),
		},
	},
	"products": {
		"label": "Products",
		"titles": True,
		"settings": {
			"feed": _choice("Feed", FEEDS),
			"limit": _limit(20),
			"presentation": _choice("Presentation", {"grid": "Grid"}),
			"paginate": {"kind": "switch", "label": "Load more while scrolling", "default": True},
		},
	},
}


def _throw_conflict():
	frappe.throw(_("This layout was changed by someone else. Refresh to load the latest version."))


def _hero_id(blocks: list) -> str | None:
	return _item_id(blocks[0], 0) if blocks and blocks[0].get("type") == "banner" else None


def _map_block(block: dict, index: int) -> dict:
	return {
		"id": _item_id(block, index),
		"type": block.get("type") or "",
		"enabled": bool(block.get("enabled", True)),
		"titles": _json(block.get("titles"), {}) or {},
		"showTitle": bool(block.get("show_title", True)),
		"settings": _json(block.get("settings"), {}) or {},
	}


def map_layout(row: dict) -> dict:
	"""Map a row of Supabase `app_screen_layouts` to the JSON the page renders."""
	draft = _json(row.get("draft_blocks"), []) or []
	published = _json(row.get("published_blocks"), []) or []
	return {
		"id": row["id"],
		"key": row.get("key") or "",
		"title": row.get("name") or "",
		"blocks": [_map_block(block, i) for i, block in enumerate(draft)],
		"heroId": _hero_id(draft),
		"hasUnpublished": draft != published,
		"publishedVersion": row.get("published_version"),
		"publishedAt": row.get("published_at"),
		"updatedAt": row.get("updated_at"),
	}


@frappe.whitelist(methods=["GET"])
def get_layout() -> dict:
	frappe.only_for("System Manager")
	client = init_supabase()
	rows = client.table(TABLE).select("*").eq("key", LAYOUT_KEY).limit(1).execute().data
	if not rows:
		frappe.throw(_("Layout {0} not found").format(LAYOUT_KEY))
	return {
		"layout": map_layout(rows[0]),
		"blockTypes": BLOCK_TYPES,
		"heroStyles": HERO_STYLES,
		"maxBodyBlocks": MAX_BODY_BLOCKS,
		# What a banner or shortcuts block can point to, by table.
		"references": {
			table: client.table(table).select(columns).order("label").execute().data
			for table, columns in (
				("banners", "name, label, layout_template"),
				("app_shortcuts", "name, label"),
			)
		},
	}


def _check_setting(client, key: str, field: dict, value):
	"""Return `value` if this setting accepts it."""
	kind = field["kind"]
	if kind == "switch":
		return bool(value)
	if kind == "number":
		if type(value) is not int or value < 1:
			frappe.throw(_("{0}: use a whole number of 1 or more").format(_(field["label"])))
	elif kind == "choice":
		if value not in field["choices"]:
			frappe.throw(_("Unknown {0}: {1}").format(key, value))
	elif kind == "reference":
		if not value or not isinstance(value, str):
			frappe.throw(_("{0} is required").format(_(field["label"])))
		if not client.table(field["table"]).select("name").eq("name", value).limit(1).execute().data:
			frappe.throw(_("{0} {1} does not exist").format(_(field["label"]), value))
	return value


def _check_hero_banner(client, name: str):
	rows = client.table("banners").select("layout_template").eq("name", name).limit(1).execute().data
	if not rows or rows[0].get("layout_template") not in HERO_STYLES:
		frappe.throw(_("The hero needs a Single or Carousel banner set"))


def _apply_titles(stored: dict, change: dict) -> dict:
	"""Merge the changed languages into the stored ones. A blank language is left out rather than stored as ""."""
	if not isinstance(change, dict):
		frappe.throw(_("Titles must be an object of language codes"))
	merged = dict(stored)
	for lang, text in change.items():
		if lang not in ITEM_LANGUAGES or not isinstance(text, str):
			frappe.throw(_("Invalid title language {0}").format(lang))
		if text.strip():
			merged[lang] = text.strip()
		else:
			merged.pop(lang, None)
	return merged


def _new_block(change: dict) -> dict:
	block_type = change.get("type")
	if block_type not in BLOCK_TYPES:
		frappe.throw(_("Unknown block type {0}").format(block_type))
	fields = BLOCK_TYPES[block_type]["settings"]
	return {
		"id": str(uuid.uuid4()),
		"type": block_type,
		"enabled": True,
		"settings": {key: field["default"] for key, field in fields.items() if "default" in field},
	}


def _apply_block(client, stored: dict | None, change: dict) -> dict:
	"""Apply the changed fields of one block onto its stored JSON; `stored` is None for a new block.
	Keys the page does not edit are kept as they are."""
	block = copy.deepcopy(stored) if stored else _new_block(change)
	block_type = BLOCK_TYPES.get(block.get("type"), {})

	if "enabled" in change:
		block["enabled"] = bool(change["enabled"])

	if "titles" in change:
		if not block_type.get("titles"):
			frappe.throw(_("This block has no title"))
		block["titles"] = _apply_titles(_json(block.get("titles"), {}) or {}, change["titles"])

	if "showTitle" in change:
		if not block_type.get("show_title"):
			frappe.throw(_("This block has no title to show"))
		block["show_title"] = bool(change["showTitle"])

	settings = change.get("settings") or {}
	if not isinstance(settings, dict):
		frappe.throw(_("Block settings must be an object"))
	fields = block_type.get("settings", {})
	if not stored:
		# A new block needs every setting that has no default.
		settings = {**{key: None for key, field in fields.items() if "default" not in field}, **settings}
	if settings:
		block["settings"] = _json(block.get("settings"), {}) or {}
	for key, value in settings.items():
		if key not in fields:
			frappe.throw(_("Unknown block setting {0}").format(key))
		block["settings"][key] = _check_setting(client, key, fields[key], value)
	return block


def _merge_blocks(client, stored_blocks: list, changes: list) -> list:
	"""`changes` is the full block list in display order; unchanged blocks carry only `id`.
	Blocks missing from it were removed on the page."""
	if not isinstance(changes, list):
		frappe.throw(_("Blocks must be a list"))
	stored = {_item_id(block, i): block for i, block in enumerate(stored_blocks)}
	hero_id = _hero_id(stored_blocks)
	hero_count = 1 if hero_id else 0
	# A layout that is already over the limit can still be edited, but not grow.
	if len(changes) > max(MAX_BODY_BLOCKS + hero_count, len(stored_blocks)):
		frappe.throw(_("A layout can have at most {0} body blocks").format(MAX_BODY_BLOCKS))
	merged = []
	for change in changes:
		block_id = str(change.get("id") or "") if isinstance(change, dict) else ""
		# pop: the same block cannot be listed twice
		base = stored.pop(block_id, None)
		if base is None and not block_id.startswith(NEW_BLOCK_PREFIX):
			_throw_conflict()
		block = _apply_block(client, base, change)
		if block_id == hero_id and "banner_name" in (change.get("settings") or {}):
			_check_hero_banner(client, block["settings"]["banner_name"])
		merged.append(block)
	if hero_id and (not merged or str(changes[0]["id"]) != hero_id):
		frappe.throw(
			_("The hero banner must stay the first block. Hide it instead of moving or removing it.")
		)
	return merged


def build_layout_update(client, row: dict, changes: dict) -> dict:
	update = {}
	if "title" in changes:
		name = str(changes["title"] or "").strip()
		if not name:
			frappe.throw(_("Name is required"))
		update["name"] = name
	if "blocks" in changes:
		update["draft_blocks"] = _merge_blocks(
			client, _json(row.get("draft_blocks"), []) or [], changes["blocks"]
		)
	return update


def _read_layout(client, id: str, updated_at: str | None) -> dict:
	"""The layout row, if it is still the version the page loaded."""
	rows = client.table(TABLE).select("*").eq("id", id).limit(1).execute().data
	if not rows:
		frappe.throw(_("This layout no longer exists"))
	if str(rows[0].get("updated_at") or "") != str(updated_at or ""):
		_throw_conflict()
	return rows[0]


def _write_layout(client, row: dict, update: dict) -> dict:
	"""Write `update`, only if the row is still the version we read (no lost writes in between)."""
	current = row.get("updated_at")
	query = client.table(TABLE).update(update).eq("id", row["id"])
	query = query.eq("updated_at", current) if current else query.is_("updated_at", "null")
	saved = query.execute().data
	if not saved:
		_throw_conflict()
	return map_layout(saved[0])


@frappe.whitelist(methods=["POST"])
def save_layout(id: str, changes: dict | str, updated_at: str | None = None) -> dict:
	"""Save the changed fields as a draft. The published blocks stay as they are."""
	frappe.only_for("System Manager")
	changes = frappe.parse_json(changes) or {}
	if not isinstance(changes, dict):
		frappe.throw(_("Changes must be an object"))

	client = init_supabase()
	row = _read_layout(client, id, updated_at)
	update = build_layout_update(client, row, changes)
	if not update:
		return map_layout(row)
	update["updated_at"] = datetime.now(UTC).isoformat()
	return _write_layout(client, row, update)


@frappe.whitelist(methods=["POST"])
def publish_layout(id: str, updated_at: str | None = None) -> dict:
	"""Make the saved draft the published layout."""
	frappe.only_for("System Manager")
	client = init_supabase()
	row = _read_layout(client, id, updated_at)
	draft = _json(row.get("draft_blocks"), []) or []
	if not draft:
		frappe.throw(_("Add a block before publishing"))
	if draft == (_json(row.get("published_blocks"), []) or []):
		return map_layout(row)

	now = datetime.now(UTC).isoformat()
	return _write_layout(
		client,
		row,
		{
			"published_blocks": draft,
			"published_version": (row.get("published_version") or 0) + 1,
			"published_at": now,
			"updated_at": now,
		},
	)
