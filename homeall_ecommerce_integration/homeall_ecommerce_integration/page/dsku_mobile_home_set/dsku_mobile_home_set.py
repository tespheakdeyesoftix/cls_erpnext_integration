import copy
import json
import re
import uuid
from datetime import datetime, timezone

import frappe
from frappe import _
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import init_supabase
from homeall_ecommerce_integration.r2_storage.config import get_config
from homeall_ecommerce_integration.r2_storage.utils import image_type

# Supabase enum values -> labels the Vue page uses (see public/js/dsku_mobile_home_set/data.js).
DISPLAY = {"single": "Single", "carousel": "Carousel", "horizontal_cards": "Horizontal Cards"}
ASPECT = {"wide_3_1": "Wide 3 1", "hero_16_9": "Hero 16 9","card_3_2": "Card 3 2",  "square_1_1": "Square 1 1"}
CONTENT_STYLES = ("image_only", "text_overlay", "image_with_caption")
LINK_TYPES = {"none": "None", "category": "Category", "brand": "Brand", "product": "Product", "collection": "Collection", "url": "URL", "deeplink": "Deeplink"}

# Page labels -> Supabase enum values, for saving.
DISPLAY_DB = {label: value for value, label in DISPLAY.items()}
ASPECT_DB = {label: value for value, label in ASPECT.items()}
LINK_TYPES_DB = {label: value for value, label in LINK_TYPES.items()}

# Keys of one language in an item's `localizations` that the page edits.
ITEM_LANGUAGES = ("en", "km", "zh")
LOC_TEXT_KEYS = ("title", "subtitle", "cta_label", "accessibility_text", "image_url", "wide_image_url")
LOC_FOCAL_KEYS = ("focal_x", "focal_y")  # 0 = left/top, 1 = right/bottom

# Uploaded banner images are File rows attached to this Page (see r2_upload_doctypes in hooks.py).
UPLOAD_PARENT = ("Page", "dsku-mobile-home-set")


def _first(row: dict, *keys, default=None):
    """Return the first key present in row (tolerates column-name variants such as update_at/updated_at)."""
    for key in keys:
        if row.get(key) is not None:
            return row[key]
    return default


def _json(value, default):
    """jsonb columns arrive as Python objects; text columns holding JSON arrive as strings."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return default
    return value if value is not None else default


def _date(value) -> str:
    # <input type="date"> needs YYYY-MM-DD; Supabase may return a full timestamp.
    return str(value)[:10] if value else ""


def _item_id(item: dict, index: int) -> str:
    return str(item.get("id") or f"bni-{index + 1}")


def _item_lang(localizations: dict, lang: str = "en") -> str:
    """The language the form edits: `lang`, else whichever language exists."""
    if localizations.get(lang) or not localizations:
        return lang
    return next(iter(localizations))


def _map_item(item: dict, index: int, fallback_color: str, lang: str = "en") -> dict:
    """Map one entry of `banners.items`:
    {id, action: {type, url} | null, is_publish, show_title, internal_name,
     localizations: {en: {title, subtitle, image_url, ...}}}
    """
    localizations = _json(item.get("localizations"), {}) or {}
    loc = localizations.get(_item_lang(localizations, lang)) or {}
    action = _json(item.get("action"), None) or {}
    action_type = str(action.get("type") or "none").lower()
    return {
        "id": _item_id(item, index),
        "title": loc.get("title") or "",
        "subtitle": loc.get("subtitle") or "",
        "imageUrl": loc.get("image_url") or "",
        "color": fallback_color,  # items have no own colour; use the banner's background_color
        "linkType": LINK_TYPES.get(action_type, "None"),
        "linkTarget": action.get("url") or "",
        "published": bool(item.get("is_publish", True)),
        "showTitle": bool(item.get("show_title")),
        "internalName": item.get("internal_name") or "",
        "localizations": localizations,
    }


def map_banner(b: dict) -> dict:
    """Map a row of Supabase `banners` to the banner-set JSON the page renders."""
    background_color = b.get("background_color") or "#14304a"
    interval_ms = b.get("autoplay_interval_ms") or 5000
    items = _json(b.get("items"), [])
    return {
        "id": b["id"],
        "key": b["name"],
        "title": b.get("label") or "",
        "display": DISPLAY.get(b.get("layout_template"), "Carousel"),
        "aspect": ASPECT.get(b.get("shape_preset"), "Hero 16 9"),
        "contentStyle": _first(b, "content_style", "conent_style", default="image_only"),
        "backgroundColor": background_color,
        "maxItems": b.get("max_items"),
        "autoplay": bool(b.get("autoplay")),
        "interval": round(interval_ms / 1000), 
        "loop": bool(b.get("loop")),
        "showIndicators": bool(b.get("show_indicators")),
        "status": "Published" if b.get("is_publish") else "Draft",
        "showTitle": bool(b.get("show_title")),
        "startDate": _date(b.get("starts_at")),
        "endDate": _date(b.get("ends_at")),
        "titles": _json(b.get("titles"), {}),
        "createdAt": b.get("created_at"),
        "updatedAt": _first(b, "updated_at", "update_at"),
        "items": [_map_item(item, i, background_color) for i, item in enumerate(items or [])],
    }


@frappe.whitelist()
def get_banner_set(name: str = "dsku.home.banners"):
    frappe.only_for("System Manager")
    rows = init_supabase().table("banners").select("*").eq("name", name).limit(1).execute().data
    if not rows:
        frappe.throw(f"Banner set {name} not found")
    return map_banner(rows[0])


# ---------------------------------------------------------------------------
# Save: the page sends only the fields that changed (see useBannerSet.js `changes`).
# ---------------------------------------------------------------------------

def _apply_localizations(stored: dict, change: dict) -> dict:
    """Merge the changed languages into the stored ones; keys the page does not edit are kept.

    A language other than English that has no text and no image is removed rather than stored empty.
    """
    if not isinstance(change, dict):
        frappe.throw(_("Localizations must be an object of language codes"))
    merged = dict(stored)
    for lang, fields in change.items():
        if lang not in ITEM_LANGUAGES or not isinstance(fields, dict):
            frappe.throw(_("Invalid banner language {0}").format(lang))
        loc = dict(merged.get(lang) or {})
        for key in LOC_TEXT_KEYS:
            if key in fields:
                text = str(fields[key] or "").strip()
                # Existing rows store blank accessibility text as "" and other blanks as null.
                loc[key] = text or ("" if key == "accessibility_text" else None)
        for key in LOC_FOCAL_KEYS:
            if key in fields:
                value = fields[key]
                if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= 1:
                    frappe.throw(_("Focal point must be between 0 and 1"))
                loc[key] = value
        if lang != "en" and not any(loc.get(key) for key in LOC_TEXT_KEYS):
            merged.pop(lang, None)
        else:
            merged[lang] = loc
    return merged


def _apply_item(stored: dict | None, change: dict) -> dict:
    """Apply the changed page fields of one item onto its stored Supabase JSON.

    `stored` is None for a new item. Keys the page does not edit are kept as they are.
    `color` is display-only (items have no colour column) and is not saved.
    """
    item = copy.deepcopy(stored) if stored else {
        "id": str(uuid.uuid4()),
        "action": None,
        "is_publish": False,
        "show_title": False,
        "internal_name": "",
        "localizations": {},
    }

    if "localizations" in change:
        item["localizations"] = _apply_localizations(
            _json(item.get("localizations"), {}) or {}, change["localizations"]
        )

    if "internalName" in change:
        item["internal_name"] = str(change["internalName"] or "").strip()

    if "showTitle" in change:
        item["show_title"] = bool(change["showTitle"])

    if {"linkType", "linkTarget"} & change.keys():
        action = _json(item.get("action"), None) or {}
        link_type = change.get("linkType", LINK_TYPES.get(str(action.get("type") or "none").lower(), "None"))
        target = (change["linkTarget"] if "linkTarget" in change else action.get("url")) or ""
        if link_type not in LINK_TYPES_DB:
            frappe.throw(f"Unknown link type {link_type}")
        item["action"] = None if link_type == "None" else {**action, "type": LINK_TYPES_DB[link_type], "url": target.strip()}

    if "published" in change:
        item["is_publish"] = bool(change["published"])

    return item


def _validate_item(item: dict, position: int):
    """Same rules as itemErrors() in useBannerSet.js, checked on the merged item."""
    localizations = _json(item.get("localizations"), {}) or {}
    english = localizations.get("en") or {}
    label = f"Banner item {position}"
    if not (english.get("title") or "").strip() and not (english.get("image_url") or "").strip():
        frappe.throw(_("{0}: add an English title or main image").format(label))
    for loc in localizations.values():
        for key in ("image_url", "wide_image_url"):
            if (loc or {}).get(key) and not re.match(r"^https?://", loc[key], re.I):
                frappe.throw(_("{0}: image URL must start with http:// or https://").format(label))
    
    action = _json(item.get("action"), None) or {}
    if action:
        url = (action.get("url") or "").strip()
        if not url:
            frappe.throw(f"{label}: enter a link target")
        if action.get("type") == "url" and not re.match(r"^https?://", url, re.I):
            frappe.throw(f"{label}: URL must start with http:// or https://")


def _merge_items(stored_items: list, changes: list) -> list:
    """`changes` is the full item list in display order; unchanged items carry only `id`.
    Items missing from it were removed on the page."""
    stored = {_item_id(item, i): item for i, item in enumerate(stored_items or [])}
    merged = []
    for position, change in enumerate(changes, start=1):
        if not isinstance(change, dict) or not change.get("id"):
            frappe.throw("Every banner item needs an id")
        base = stored.get(str(change["id"]))
        if base is None and not str(change["id"]).startswith("bni-new-"):
            frappe.throw("A banner item was changed by someone else. Refresh and try again.")
        item = _apply_item(base, change)
        _validate_item(item, position)
        merged.append(item)
    return merged

"""
    Build json object to update a banner set row in Supabase from the changed fields the page sent.
    The page sends only the fields that changed (see useBannerSet.js `changes`).
"""
def build_banner_update(row: dict, changes: dict) -> dict:
    
    update = {}

    if "title" in changes:
        title = (changes["title"] or "").strip()
        if not title:
            frappe.throw("Title is required")
        update["label"] = title

    if "titles" in changes:
        titles = changes["titles"] or {}
        if not isinstance(titles, dict):
            frappe.throw("Titles must be an object of language codes")
        update["titles"] = {lang: text.strip() for lang, text in titles.items() if isinstance(text, str) and text.strip()}

    if "display" in changes:
        if changes["display"] not in DISPLAY_DB:
            frappe.throw(f"Unknown display style {changes['display']}")
        update["layout_template"] = DISPLAY_DB[changes["display"]]
        if update["layout_template"] == "single" and row.get("max_items") != 1:
            update["max_items"] = 1

    for page_key, db_key in (("startDate", "starts_at"), ("endDate", "ends_at")):
        if page_key in changes:
            update[db_key] = changes[page_key] or None
    if {"startDate", "endDate"} & changes.keys():
        start = _date(update.get("starts_at", row.get("starts_at")))
        end = _date(update.get("ends_at", row.get("ends_at")))
        if start and end and end < start:
            frappe.throw(_("End date is before start date"))

    if "aspect" in changes:
        if changes["aspect"] not in ASPECT_DB:
            frappe.throw(f"Unknown aspect ratio {changes['aspect']}")
        update["shape_preset"] = ASPECT_DB[changes["aspect"]]

    if "autoplay" in changes:
        update["autoplay"] = bool(changes["autoplay"])

    if "showIndicators" in changes:
        update["show_indicators"] = bool(changes["showIndicators"])

    if "status" in changes:
        update["is_publish"] = changes["status"] == "Published"

    if "interval" in changes:
        try:
            seconds = int(changes["interval"])
        except (TypeError, ValueError):
            seconds = 0
        if 2 <= seconds <= 30:
            update["autoplay_interval_ms"] = seconds * 1000  # DB stores milliseconds
        else:
            display = update.get("layout_template", row.get("layout_template"))
            autoplay = update.get("autoplay", row.get("autoplay"))
            # The page only requires a valid interval when a carousel autoplays; otherwise skip it.
            if display == "carousel" and autoplay:
                frappe.throw("Autoplay interval: use 2–30 seconds")

    if "showTitle" in changes:
        update["show_title"] = bool(changes["showTitle"])

    if "loop" in changes:
        update["loop"] = bool(changes["loop"])

    if "contentStyle" in changes:
        if changes["contentStyle"] not in CONTENT_STYLES:
            frappe.throw(_("Unknown content style {0}").format(changes["contentStyle"]))
        # map_banner also accepts the misspelled column name, so write the one that exists
        column = "conent_style" if "conent_style" in row and "content_style" not in row else "content_style"
        update[column] = changes["contentStyle"]

    if "backgroundColor" in changes:
        color = str(changes["backgroundColor"] or "").strip()
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            frappe.throw(_("Background colour must look like #14304a"))
        update["background_color"] = color

    # A single banner always has max_items = 1
    layout = update.get("layout_template", row.get("layout_template"))
    if "maxItems" in changes and layout != "single":
        max_items = changes["maxItems"]
        # None means no limit
        if max_items is not None and (type(max_items) is not int or max_items < 1):
            frappe.throw(_("Maximum items: use a whole number of 1 or more"))
        update["max_items"] = max_items

    if "items" in changes:
        if not isinstance(changes["items"], list):
            frappe.throw("Items must be a list")
        update["items"] = _merge_items(_json(row.get("items"), []), changes["items"])

    return update


@frappe.whitelist(methods=["POST"])
def save_banner_set(name: str, changes: dict | str, updated_at: str | None = None):

    frappe.only_for("System Manager")
    changes = frappe.parse_json(changes) or {}
    if not isinstance(changes, dict):
        frappe.throw("Changes must be an object")

    table = init_supabase().table("banners")
    rows = table.select("*").eq("name", name).limit(1).execute().data
    if not rows:
        frappe.throw(f"Banner set {name} not found")
    row = rows[0]
    
    stamp_col = next((c for c in ("updated_at", "update_at") if c in row), None)
    current = row.get(stamp_col) if stamp_col else None
    conflict = "This banner set was changed by someone else. Refresh to load the latest version."
    if stamp_col and str(current or "") != str(updated_at or ""):
        frappe.throw(conflict)

    update = build_banner_update(row, changes)
    if not update:
        return map_banner(row)

    if stamp_col:
        update[stamp_col] = datetime.now(timezone.utc).isoformat()

    # A single banner does not rotate.
    if update.get("layout_template", row.get("layout_template")) == "single":
        for col in ("autoplay", "loop", "show_indicators"):
            if update.get(col, row.get(col)):
                update[col] = False

    query = table.update(update).eq("id", row["id"])
    # Only update if the row is still the version we read (no lost writes between read and update).

    if stamp_col:
        query = query.eq(stamp_col, current) if current else query.is_(stamp_col, "null")
    saved = query.execute().data
    if not saved:
        frappe.throw(conflict)
    return map_banner(saved[0])


@frappe.whitelist(methods=["POST"])
def upload_banner_image() -> dict:
    """Store the request's `file` in public R2 storage and return its URL. The banner itself is not saved."""
    frappe.only_for("System Manager")
    config = get_config()
    if not config:
        frappe.throw(_("R2 image storage is not enabled on this site"))
    upload = frappe.request.files.get("file")
    if not upload:
        frappe.throw(_("Choose an image to upload"))
    content = upload.stream.read(config.max_bytes + 1)
    if len(content) > config.max_bytes:
        frappe.throw(_("The image is too large"))
    if not image_type(content, upload.filename, config.max_bytes):
        frappe.throw(_("Upload a JPEG, PNG, WebP, GIF or AVIF image"))



    doctype, name = UPLOAD_PARENT
    file = frappe.get_doc(
        {
            "doctype": "File",
            "file_name": upload.filename,
            "attached_to_doctype": doctype,
            "attached_to_name": name,
            "is_private": 0,
            "content": content,
        }
    ).insert()
    if not file.file_url.startswith(config.public_url + "/"):
        frappe.throw(_("The image was not stored in R2. Clear the site cache and try again."))
    return {"url": file.file_url}
