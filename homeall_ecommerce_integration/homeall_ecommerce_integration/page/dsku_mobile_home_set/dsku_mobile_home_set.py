"""Banners section of the DSKU Mobile Home Setting page, and the image upload every section uses.

A row of Supabase `banners` is one placement, which the mobile app loads by its `name`. The rules checked here
are the ones of the schema after the `fixed_banner_styles` migration.
"""

import json
import re
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import frappe
from frappe import _
from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import (
	init_supabase,
)
from homeall_ecommerce_integration.r2_storage.config import get_config
from homeall_ecommerce_integration.r2_storage.utils import image_type

TABLE = "banners"

# Artwork templates (`banners.style`). Their labels and sizes are in public/js/dsku_mobile_home_set/data.js.
STYLES = (
	"classic_banner",
	"full_width_hero",
	"full_width_strip",
	"product_spotlight",
	"slim_strip",
	"two_offers",
	"voucher_ticket",
)

# Lowercase letters and digits in dot-separated segments, such as "home.promotions".
NAME_PATTERN = re.compile(r"[a-z0-9]+(\.[a-z0-9]+)*")
MAX_NAME = 120
MAX_TEXT = 160  # the label, each title and each item's internal name
MAX_ITEMS = 20  # including drafts
MIN_INTERVAL, MAX_INTERVAL = 3, 15  # seconds; Supabase stores milliseconds

# Keys of one language in an item's `localizations`. Supabase needs all three in every stored language.
ITEM_LANGUAGES = ("en", "km", "zh")
IMAGE_KEYS = ("image_url", "wide_image_url")
LOC_KEYS = (*IMAGE_KEYS, "accessibility_text")
MAX_IMAGE_URL = 2048
MAX_ACCESSIBILITY_TEXT = 300

ACTION_TYPES = ("none", "deeplink", "web")  # "none" is stored as a null action
DEEPLINK_SCHEMES = ("dsku", "homeall")
OPEN_IN = ("webview", "external_browser")

NEW_ITEM_PREFIX = "bni-new-"  # ids the page gives to items that are not saved yet
TIME_ZONE = ZoneInfo("Asia/Phnom_Penh")  # the page shows and edits the schedule in this zone

# Page field -> column, for the plain true/false columns.
SWITCH_COLUMNS = {
	"showTitle": "show_title",
	"autoplay": "autoplay",
	"loop": "loop",
	"showIndicators": "show_indicators",
	"published": "is_publish",
}
TIME_COLUMNS = {"startsAt": "starts_at", "endsAt": "ends_at"}

# Uploaded banner images are File rows attached to this Page (see r2_upload_doctypes in hooks.py).
UPLOAD_PARENT = ("Page", "dsku-mobile-home-set")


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


def _text(value) -> str:
	return str(value or "").strip()


def _is_https(url: str) -> bool:
	return bool(re.fullmatch(r"https://[^\s/]\S*", url, re.I))


def _throw_conflict():
	frappe.throw(_("This banner was changed by someone else. Refresh to load the latest version."))


def _throw_not_migrated():
	frappe.throw(
		_(
			"The Supabase table “banners” does not have the new banner columns yet. "
			"Apply the fixed_banner_styles migration, then refresh."
		)
	)


def _execute(query) -> list:
	"""Run a Supabase request on `banners` and return its rows."""
	try:
		return query.execute().data
	except APIError as e:
		if e.code == "23505":  # unique_violation: `name` is the only unique column the page writes
			frappe.throw(_("Another banner already has this key"), frappe.DuplicateEntryError)
		if e.code in ("42703", "PGRST204"):  # unknown column
			_throw_not_migrated()
		# Deferred, because the error below rolls back this request.
		frappe.log_error(
			title="Supabase banner request failed", message=frappe.get_traceback(), defer_insert=True
		)
		frappe.throw(_("Supabase did not accept this request. The reason is in the Error Log."))


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------


def _local_time(value) -> str:
	"""A stored timestamp as the Phnom Penh time that <input type="datetime-local"> shows."""
	return datetime.fromisoformat(value).astimezone(TIME_ZONE).strftime("%Y-%m-%dT%H:%M") if value else ""


def _map_action(item: dict) -> dict:
	"""The page fields of an item's `action` (banner and shortcut items).

	An old "url" action is a "web" action now. Other old actions have no successor: `actionType` is then empty
	and `oldAction` says what it was.
	"""
	action = _json(item.get("action"), None) or {}
	action_type = str(action.get("type") or "none").lower()
	if action_type == "url":
		action_type = "web"
	url = action.get("url") or ""
	known = action_type in ACTION_TYPES
	return {
		"actionType": action_type if known else "",
		"actionUrl": url if known else "",
		"openIn": action.get("open_in") or OPEN_IN[0],
		"oldAction": "" if known else f"{action_type}: {url}",
	}


def _map_item(item: dict, index: int) -> dict:
	"""Map one entry of `banners.items` to the JSON the page edits.

	Keys of the schema before `fixed_banner_styles` (title, subtitle, cta_label, focal point, show_title) are
	left out, so they are gone once the item is edited and saved.
	"""
	localizations = _json(item.get("localizations"), {}) or {}
	return {
		"id": _item_id(item, index),
		"internalName": item.get("internal_name") or "",
		"published": bool(item.get("is_publish")),
		"showAds": bool(item.get("show_ads")),
		**_map_action(item),
		"localizations": {
			lang: {key: (localizations[lang] or {}).get(key) or "" for key in LOC_KEYS}
			for lang in ITEM_LANGUAGES
			if lang in localizations
		},
	}


def map_banner(row: dict) -> dict:
	"""Map a row of Supabase `banners` to the JSON the page renders."""
	if "style" not in row:
		_throw_not_migrated()
	titles = _json(row.get("titles"), {}) or {}
	return {
		"id": row["id"],
		"name": row["name"],
		"title": row.get("label") or "",
		"style": row["style"],
		"titles": {lang: titles[lang] for lang in ITEM_LANGUAGES if titles.get(lang)},
		"interval": row["autoplay_interval_ms"] / 1000,
		**{key: bool(row.get(column)) for key, column in SWITCH_COLUMNS.items()},
		**{key: _local_time(row.get(column)) for key, column in TIME_COLUMNS.items()},
		"updatedAt": row.get("updated_at"),
		"items": [_map_item(item, i) for i, item in enumerate(_json(row.get("items"), []) or [])],
	}


@frappe.whitelist(methods=["GET"])
def get_banners() -> list[dict]:
	frappe.only_for("System Manager")
	# "*", because naming a column that is not in Supabase makes the whole request fail.
	rows = _execute(init_supabase().table(TABLE).select("*").order("label"))
	return [map_banner(row) for row in rows]


# ---------------------------------------------------------------------------
# Create and save: the page sends only the fields that changed (see `changes` in useBanners.js).
# ---------------------------------------------------------------------------


def _check_label(value) -> str:
	label = _text(value)
	if not label:
		frappe.throw(_("Title is required"))
	if len(label) > MAX_TEXT:
		frappe.throw(_("Title: use at most {0} characters").format(MAX_TEXT))
	return label


def _check_titles(titles) -> dict:
	"""The section headings to store. A blank language is left out rather than stored as ""."""
	if not isinstance(titles, dict):
		frappe.throw(_("Titles must be an object of language codes"))
	out = {}
	for lang, value in titles.items():
		if lang not in ITEM_LANGUAGES:
			frappe.throw(_("Invalid banner language"))
		text = _text(value)
		if len(text) > MAX_TEXT:
			frappe.throw(_("Display title: use at most {0} characters").format(MAX_TEXT))
		if text:
			out[lang] = text
	return out


def _check_interval(seconds) -> int:
	"""The autoplay interval in milliseconds, as Supabase stores it."""
	is_number = isinstance(seconds, int | float) and not isinstance(seconds, bool)
	if not is_number or not MIN_INTERVAL <= seconds <= MAX_INTERVAL:
		frappe.throw(_("Autoplay interval: use {0} to {1} seconds").format(MIN_INTERVAL, MAX_INTERVAL))
	return round(seconds * 1000)


def _parse_time(value) -> str | None:
	"""A timestamp with its UTC offset. The page sends Phnom Penh time without one."""
	if not value:
		return None
	try:
		parsed = datetime.fromisoformat(str(value))
	except ValueError:
		frappe.throw(_("Invalid date and time"))
	return (parsed if parsed.tzinfo else parsed.replace(tzinfo=TIME_ZONE)).isoformat()


def _build_action(values: dict, fail) -> dict | None:
	"""The `action` to store for an item."""
	action_type, url = values["actionType"], _text(values["actionUrl"])
	if action_type not in ACTION_TYPES:
		fail(_("choose a tap action"))
	if action_type == "none":
		return None
	if action_type == "deeplink":
		if not re.fullmatch(rf"({'|'.join(DEEPLINK_SCHEMES)})://\S+", url):
			fail(_("the deep link must start with dsku:// or homeall://"))
		return {"type": "deeplink", "url": url}
	if not _is_https(url):
		fail(_("the web link must start with https://"))
	if values["openIn"] not in OPEN_IN:
		fail(_("choose where the web link opens"))
	return {"type": "web", "url": url, "open_in": values["openIn"]}


def _build_localizations(localizations: dict, fail) -> dict:
	"""The `localizations` to store for an item. A language with nothing in it is left out."""
	out = {}
	for lang, fields in localizations.items():
		if lang not in ITEM_LANGUAGES or not isinstance(fields, dict):
			fail(_("invalid language"))
		loc = {key: _text(fields.get(key)) for key in LOC_KEYS}
		if not any(loc.values()):
			continue
		if not loc["image_url"]:
			fail(_("add a main image for the language {0}").format(lang.upper()))
		for key in IMAGE_KEYS:
			if loc[key] and (not _is_https(loc[key]) or len(loc[key]) > MAX_IMAGE_URL):
				fail(
					_("image links must start with https:// and have at most {0} characters").format(
						MAX_IMAGE_URL
					)
				)
		if len(loc["accessibility_text"]) > MAX_ACCESSIBILITY_TEXT:
			fail(_("accessibility text can have at most {0} characters").format(MAX_ACCESSIBILITY_TEXT))
		out[lang] = {**loc, "wide_image_url": loc["wide_image_url"] or None}
	return out


def _stored_id(item_id: str) -> str:
	"""`item_id` if it is a UUID, which Supabase needs; otherwise a new one."""
	try:
		uuid.UUID(item_id)
	except ValueError:
		return str(uuid.uuid4())
	return item_id


def _build_item(stored: dict, change: dict, position: int) -> dict:
	"""Apply the changed page fields of one item and return the complete JSON to store.

	It is built from what the page knows, so keys that are not in the schema are not carried over.
	"""

	def fail(message: str):
		frappe.throw(_("Item {0}: {1}").format(position, message))

	values = _map_item(stored, position - 1)
	localizations = change.get("localizations", {})
	if not isinstance(localizations, dict):
		fail(_("localizations must be an object of language codes"))
	localizations = {**values["localizations"], **localizations}
	values.update(change)

	item = {
		"id": _stored_id(str(values["id"])),
		"internal_name": _text(values["internalName"]),
		"is_publish": bool(values["published"]),
		"show_ads": bool(values["showAds"]),
		"action": _build_action(values, fail),
		"localizations": _build_localizations(localizations, fail),
	}
	if len(item["internal_name"]) > MAX_TEXT:
		fail(_("the internal name can have at most {0} characters").format(MAX_TEXT))
	if item["is_publish"] and "en" not in item["localizations"]:
		fail(_("add an English main image before publishing it"))
	return item


def _merge_items(stored_items: list, changes: list) -> list:
	"""`changes` is the full item list in display order; unchanged items carry only `id` and stay as stored.
	Items missing from it were removed on the page."""
	if not isinstance(changes, list):
		frappe.throw(_("Items must be a list"))
	if len(changes) > MAX_ITEMS:
		frappe.throw(_("A banner can have at most {0} items").format(MAX_ITEMS))
	stored = {_item_id(item, i): item for i, item in enumerate(stored_items)}
	merged = []
	names = {}
	for position, change in enumerate(changes, start=1):
		item_id = str(change.get("id") or "") if isinstance(change, dict) else ""
		# pop: the same item cannot be listed twice
		base = stored.pop(item_id, None)
		if base is None and not item_id.startswith(NEW_ITEM_PREFIX):
			_throw_conflict()
		if base is not None and len(change) == 1:
			item = base
		else:
			item = _build_item(base or {}, change, position)
		name = item.get("internal_name")
		if name and name in names:
			frappe.throw(_("Items {0} and {1} have the same internal name").format(names[name], position))
		names[name] = position
		merged.append(item)
	return merged


def build_banner_update(row: dict, changes: dict) -> dict:
	"""The columns to write for the changed page fields, checked together with the stored ones."""
	update = {}

	if "title" in changes:
		update["label"] = _check_label(changes["title"])

	if "style" in changes:
		if changes["style"] not in STYLES:
			frappe.throw(_("Unknown banner style"))
		update["style"] = changes["style"]

	for key, column in SWITCH_COLUMNS.items():
		if key in changes:
			update[column] = bool(changes[key])

	if "titles" in changes:
		update["titles"] = _check_titles(changes["titles"])

	if "interval" in changes:
		update["autoplay_interval_ms"] = _check_interval(changes["interval"])

	for key, column in TIME_COLUMNS.items():
		if key in changes:
			update[column] = _parse_time(changes[key])

	if "items" in changes:
		update["items"] = _merge_items(_json(row.get("items"), []) or [], changes["items"])

	# Rules that span columns are checked only when one of them changes, so an odd stored value does not block
	# other edits.
	new = {**row, **update}
	if {"show_title", "titles"} & update.keys() and new["show_title"]:
		if not (_json(new["titles"], {}) or {}).get("en"):
			frappe.throw(_("Enter the English display title, or turn off “Show display title in app”"))

	if set(TIME_COLUMNS.values()) & update.keys() and new["starts_at"] and new["ends_at"]:
		if datetime.fromisoformat(new["ends_at"]) <= datetime.fromisoformat(new["starts_at"]):
			frappe.throw(_("The end must be after the start"))

	if {"is_publish", "items"} & update.keys() and new["is_publish"]:
		if not any(item.get("is_publish") for item in _json(new["items"], []) or []):
			frappe.throw(_("Publish at least one item before publishing the banner"))

	return update


@frappe.whitelist(methods=["POST"])
def create_banner(name: str, title: str) -> dict:
	"""Add an unpublished, empty placement. Supabase fills in the other columns."""
	frappe.only_for("System Manager")
	name = name.strip()
	if len(name) > MAX_NAME or not NAME_PATTERN.fullmatch(name):
		frappe.throw(
			_("Key: use lowercase letters and digits, with dots between words, such as home.promotions")
		)
	row = {"name": name, "label": _check_label(title), "style": STYLES[0]}
	return map_banner(_execute(init_supabase().table(TABLE).insert(row))[0])


@frappe.whitelist(methods=["POST"])
def save_banner(name: str, changes: dict | str, updated_at: str | None = None) -> dict:
	"""Save the changed fields, if the banner is still the version the page loaded."""
	frappe.only_for("System Manager")
	changes = frappe.parse_json(changes) or {}
	if not isinstance(changes, dict):
		frappe.throw(_("Changes must be an object"))

	table = init_supabase().table(TABLE)
	rows = _execute(table.select("*").eq("name", name).limit(1))
	if not rows:
		frappe.throw(_("This banner no longer exists. Refresh the list."))
	row = rows[0]
	if "style" not in row:
		_throw_not_migrated()
	current = row["updated_at"]
	if str(current) != str(updated_at or ""):
		_throw_conflict()

	update = build_banner_update(row, changes)
	if not update:
		return map_banner(row)

	# Only update if the row is still the version we read (no lost writes between read and update).
	# A trigger in Supabase sets `updated_at`.
	saved = _execute(table.update(update).eq("id", row["id"]).eq("updated_at", current))
	if not saved:
		_throw_conflict()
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
