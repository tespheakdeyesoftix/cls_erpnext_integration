"""Shortcuts section of the DSKU Mobile Home Setting page: list and edit Supabase `app_shortcuts`."""

import copy
import re
from datetime import date, datetime, timezone

import frappe
from frappe import _
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import init_supabase
from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.dsku_mobile_home_set import (
    ITEM_LANGUAGES,
    _build_action,
    _date,
    _item_id,
    _json,
    _map_action,
)


SHORTCUT_OPTIONS = {
    "presentation": {"scroll": "Scroll", "carousel": "Carousel"},
    "style": {
        "soft_tiles": "Soft tiles",
        "brand_circle": "Brand circles",
        "spotlight": "Spotlight",
        "mini_poster": "Mini poster",
        "compact_row": "Compact rows",
    },
}


# Suggested by the page when a shortcut has no title font size yet; never saved on its own.
DEFAULT_TITLE_FONT_SIZE = 13


OPTION_COLUMNS = {
    "presentation": "presentation",
    "displayStyle": "style",
}
NUMBER_COLUMNS = {
    "tileWidth": "tile_width",
    "tileHeight": "tile_height",
    "rowCount": "row_count",
    "columnCount": "column_count",
    "fontSize": "title_font_size",
}
COLOR_COLUMNS = {"backgroundColor": "background_color"}
DATE_COLUMNS = {"startDate": "starts_at", "endDate": "ends_at"}

# Item localization keys the page edits; the others (accessibility_text) are kept as stored.
ITEM_TEXT_KEYS = ("label", "image_url")

# Page fields of an item's `action`: what a tap on it opens. The rules are the ones of banner items.
ITEM_ACTION_KEYS = ("actionType", "actionUrl", "openIn")

CONFLICT = "This shortcut was changed by someone else. Refresh to load the latest version."

def _map_item(item: dict, index: int) -> dict:
    return {
        "id": _item_id(item, index),
        "internalName": item.get("internal_name") or "",
        "published": bool(item.get("is_publish", True)),
        **_map_action(item),
        "localizations": _json(item.get("localizations"), {}) or {},
    }


def map_shortcut(row: dict) -> dict:
    """Map a row of Supabase `app_shortcuts` to the JSON the page renders.

    Display settings whose column is not in the table are left out, and the form then hides them.
    """
    return {
        "id": row["id"],
        "name": row.get("name") or "",
        "title": row.get("label") or "",
        "titles": _json(row.get("titles"), {}) or {},
        "showTitle": bool(row.get("show_title")),
        **({"showBorder": bool(row["show_border"])} if "show_border" in row else {}),
        **{
            key: row[column]
            for key, column in {**OPTION_COLUMNS, **NUMBER_COLUMNS, **COLOR_COLUMNS}.items()
            if column in row
        },
        **{key: _date(row.get(column)) for key, column in DATE_COLUMNS.items()},
        "published": bool(row.get("is_publish")),
        "updatedAt": row.get("updated_at"),
        "items": [_map_item(item, i) for i, item in enumerate(_json(row.get("items"), []) or [])],
    }


@frappe.whitelist()
def get_shortcuts() -> dict:
    frappe.only_for("System Manager")
    # "*", because naming a column that was deleted from Supabase makes the whole request fail.
    rows = init_supabase().table("app_shortcuts").select("*").order("label").execute().data
    return {
        "shortcuts": [map_shortcut(row) for row in rows],
        "options": SHORTCUT_OPTIONS,
        "defaultFontSize": DEFAULT_TITLE_FONT_SIZE,
    }


def _apply_localizations(stored: dict, change: dict) -> dict:
    """Merge the changed languages into the stored ones; keys the page does not edit are kept.

    A language other than English with nothing in it is removed rather than stored empty.
    """
    if not isinstance(change, dict):
        frappe.throw(_("Localizations must be an object of language codes"))
    merged = dict(stored)
    for lang, fields in change.items():
        if lang not in ITEM_LANGUAGES or not isinstance(fields, dict):
            frappe.throw(_("Invalid shortcut language {0}").format(lang))
        loc = {"label": "", "image_url": "", "accessibility_text": "", **(merged.get(lang) or {})}
        for key in ITEM_TEXT_KEYS:
            if key in fields:
                loc[key] = str(fields[key] or "").strip()
        if loc["image_url"] and not re.match(r"^https?://", loc["image_url"], re.I):
            frappe.throw(_("Image URL must start with http:// or https://"))
        if lang != "en" and not any(loc.values()):
            merged.pop(lang, None)
        else:
            merged[lang] = loc
    english = merged.get("en") or {}
    if not english.get("label") and not english.get("image_url"):
        frappe.throw(_("Every shortcut item needs an English text or icon"))
    return merged


def _apply_action(item: dict, change: dict, position: int) -> dict | None:
    """The `action` to store for an item whose tap action was edited."""

    def fail(message: str):
        frappe.throw(_("Item {0}: {1}").format(position, message))

    edited = {key: change[key] for key in ITEM_ACTION_KEYS if key in change}
    return _build_action({**_map_action(item), **edited}, fail)


def _merge_items(stored_items: list, changes: list) -> list:
    """`changes` holds only the edited items, as {id, localizations: {lang: {...}}, actionType, actionUrl, openIn}
    with only the changed parts. Order, and items that are not in it, stay as stored."""
    if not isinstance(changes, list):
        frappe.throw(_("Items must be a list"))
    items = copy.deepcopy(stored_items)
    by_id = {_item_id(item, i): (i + 1, item) for i, item in enumerate(items)}
    for change in changes:
        found = by_id.get(str(change.get("id"))) if isinstance(change, dict) else None
        if found is None:
            frappe.throw(_(CONFLICT))
        position, item = found
        item["localizations"] = _apply_localizations(
            _json(item.get("localizations"), {}) or {}, change.get("localizations") or {}
        )
        if any(key in change for key in ITEM_ACTION_KEYS):
            item["action"] = _apply_action(item, change, position)
    return items


def _parse_date(value) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        frappe.throw(_("Invalid date {0}").format(value))


def build_shortcut_update(row: dict, changes: dict) -> dict:
    
    update = {}

    for key, column, label in (("name", "name", _("Name")), ("title", "label", _("Title"))):
        if key in changes:
            text = str(changes[key] or "").strip()
            if not text:
                frappe.throw(_("{0} is required").format(label))
            update[column] = text

    if "titles" in changes:
        titles = changes["titles"] or {}
        if not isinstance(titles, dict):
            frappe.throw(_("Titles must be an object of language codes"))
        # Blank languages are left out rather than stored as "".
        update["titles"] = {lang: text.strip() for lang, text in titles.items() if isinstance(text, str) and text.strip()}

    # An old open page can still send a setting whose column was deleted; it is ignored.
    for key, column in OPTION_COLUMNS.items():
        if key in changes and column in row:
            if changes[key] not in SHORTCUT_OPTIONS[column]:
                frappe.throw(_("Unknown {0}: {1}").format(column, changes[key]))
            update[column] = changes[key]

    for key, column in NUMBER_COLUMNS.items():
        if key in changes and column in row:
            value = changes[key]
            if type(value) is not int or value < 1:
                frappe.throw(_("{0}: use a whole number of 1 or more").format(column))
            update[column] = value

    for key, column in COLOR_COLUMNS.items():
        if key in changes and column in row:
            color = str(changes[key] or "").strip()
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                frappe.throw(_("Background colour must look like #14304a"))
            update[column] = color

    for key, column in (("showTitle", "show_title"), ("published", "is_publish")):
        if key in changes:
            update[column] = bool(changes[key])

    if "showBorder" in changes and "show_border" in row:
        update["show_border"] = bool(changes["showBorder"])

    if DATE_COLUMNS.keys() & changes.keys():
        for key, column in DATE_COLUMNS.items():
            if key in changes:
                update[column] = _parse_date(changes[key])
        start = _date(update.get("starts_at", row.get("starts_at")))
        end = _date(update.get("ends_at", row.get("ends_at")))
        if start and end and end < start:
            frappe.throw(_("End date is before start date"))

    if "items" in changes:
        update["items"] = _merge_items(_json(row.get("items"), []) or [], changes["items"])

    return update


@frappe.whitelist(methods=["POST"])
def save_shortcut(id: str, changes: dict | str, updated_at: str | None = None) -> dict:
    """Save the changed fields of one shortcut. The row is found by id because its name can change."""
    frappe.only_for("System Manager")
    changes = frappe.parse_json(changes) or {}
    if not isinstance(changes, dict):
        frappe.throw(_("Changes must be an object"))

    table = init_supabase().table("app_shortcuts")
    rows = table.select("*").eq("id", id).limit(1).execute().data
    if not rows:
        frappe.throw(_("This shortcut no longer exists. Refresh the list."))
    row = rows[0]
    current = row.get("updated_at")
    if str(current or "") != str(updated_at or ""):
        frappe.throw(_(CONFLICT))

    update = build_shortcut_update(row, changes)
    if not update:
        return map_shortcut(row)

    if update.get("name", row.get("name")) != row.get("name"):
        if table.select("id").eq("name", update["name"]).neq("id", id).limit(1).execute().data:
            frappe.throw(_("Another shortcut is already named {0}").format(update["name"]))

    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    # Only update if the row is still the version we read (no lost writes between read and update).
    query = table.update(update).eq("id", id)
    query = query.eq("updated_at", current) if current else query.is_("updated_at", "null")
    saved = query.execute().data
    if not saved:
        frappe.throw(_(CONFLICT))
    return map_shortcut(saved[0])
