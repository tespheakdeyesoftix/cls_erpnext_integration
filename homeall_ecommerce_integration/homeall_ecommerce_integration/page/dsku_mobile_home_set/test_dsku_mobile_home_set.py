from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase
from postgrest.exceptions import APIError

from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set import (
	dsku_mobile_home_set as page,
)

ID_1 = "20000000-0000-4000-8000-000000000001"
ID_2 = "20000000-0000-4000-8000-000000000002"
IMAGE = "https://example.com/a.webp"

# An item in the current schema.
ITEM = {
	"id": ID_1,
	"internal_name": "Grocery deals",
	"is_publish": True,
	"show_ads": True,
	"action": {"type": "deeplink", "url": "dsku://categories"},
	"localizations": {
		"en": {
			"image_url": IMAGE,
			"wide_image_url": "https://example.com/wide.webp",
			"accessibility_text": "Browse grocery deals",
		},
		"km": {"image_url": "https://example.com/km.webp", "wide_image_url": None, "accessibility_text": ""},
	},
}
# An item as it was stored before the fixed_banner_styles migration.
OLD_ITEM = {
	"id": ID_2,
	"internal_name": "Old",
	"is_publish": False,
	"show_title": True,
	"action": {"type": "category", "url": "new-arrivals"},
	"localizations": {
		"en": {
			"title": "Title",
			"subtitle": "S",
			"cta_label": "C",
			"image_url": IMAGE,
			"focal_x": 1,
			"focal_y": 0,
		}
	},
}
ROW = {
	"id": "banner-1",
	"name": "home.promotions",
	"label": "Home",
	"style": "classic_banner",
	"show_title": True,
	"titles": {"en": "News"},
	"autoplay": False,
	"autoplay_interval_ms": 5000,
	"loop": False,
	"show_indicators": True,
	"is_publish": True,
	"starts_at": "2026-12-24T01:00:00+00:00",
	"ends_at": None,
	"items": [ITEM, OLD_ITEM],
	"created_at": "2026-10-05T07:08:18+00:00",
	"updated_at": "2026-12-24T08:43:24.5+00:00",
}
KEEP = [{"id": ID_1}, {"id": ID_2}]


class TestDskuMobileHomeSet(UnitTestCase):
	def save(self, changes, row=ROW, updated_at=ROW["updated_at"], lose_race=False):
		"""Run save_banner against a fake table; returns (page result, columns written)."""
		table = MagicMock()
		table.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
			deepcopy(row)
		]

		def update(columns):
			query = MagicMock()
			query.eq.return_value = query
			query.execute.return_value.data = [] if lose_race else [{**deepcopy(row), **columns}]
			return query

		table.update.side_effect = update
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase") as client:
			client.return_value.table.return_value = table
			result = page.save_banner(row["name"], changes, updated_at)
		return result, table.update.call_args.args[0] if table.update.called else None

	def save_items(self, items, **options):
		return self.save({"items": items}, **options)[1]["items"]

	def assert_rejected(self, changes, **options):
		with self.subTest(changes=changes), self.assertRaises(frappe.ValidationError):
			self.save(changes, **options)

	def test_every_banner_property_is_saved_and_loaded_back(self):
		changes = {
			"title": "New",
			"style": "two_offers",
			"titles": {"en": "Promo", "km": "ខ្មែរ"},
			"showTitle": False,
			"autoplay": True,
			"interval": 7.5,
			"loop": True,
			"showIndicators": False,
			"published": False,
			"startsAt": "2026-12-01T09:30",
			"endsAt": "2026-12-31T00:00",
		}
		before = page.map_banner(ROW)
		self.assertEqual(set(changes), set(before) - {"id", "name", "updatedAt", "items"})
		result, columns = self.save(changes)
		for key, value in changes.items():
			with self.subTest(key=key):
				self.assertNotEqual(before[key], value)
				self.assertEqual(result[key], value)
		self.assertEqual(columns["autoplay_interval_ms"], 7500)
		self.assertLessEqual(set(columns), set(ROW))

	def test_only_changed_columns_are_written(self):
		self.assertEqual(self.save({"title": " New "})[1], {"label": "New"})
		self.assertIsNone(self.save({})[1])
		# A page opened before the migration can still send removed settings.
		self.assertIsNone(self.save({"display": "Carousel", "backgroundColor": "#112233", "maxItems": 3})[1])

	def test_every_style_is_accepted(self):
		for style in page.STYLES:
			self.assertEqual(self.save({"style": style})[1], {"style": style})
		self.assert_rejected({"style": "carousel"})

	def test_titles(self):
		self.assertEqual(
			self.save({"titles": {"en": " A ", "km": " ", "zh": ""}})[1], {"titles": {"en": "A"}}
		)
		for titles in ([], {"fr": "Bonjour"}, {"en": "x" * 161}, {"en": "", "km": "ខ្មែរ"}):
			self.assert_rejected({"titles": titles})
		# English is only needed while the heading is shown.
		self.save({"titles": {}, "showTitle": False})
		self.assert_rejected({"showTitle": True}, row={**ROW, "show_title": False, "titles": {}})

	def test_interval_limits(self):
		for seconds, stored in ((3, 3000), (15, 15000), (4.5, 4500)):
			self.assertEqual(self.save({"interval": seconds})[1], {"autoplay_interval_ms": stored})
		for seconds in (2.9, 15.1, "", None, "5", True):
			self.assert_rejected({"interval": seconds})

	def test_schedule_is_in_phnom_penh_time(self):
		self.assertEqual(page.map_banner(ROW)["startsAt"], "2026-12-24T08:00")
		self.assertEqual(page.map_banner(ROW)["endsAt"], "")
		columns = self.save({"startsAt": "2026-12-25T00:00", "endsAt": "2026-12-25T00:01"})[1]
		self.assertEqual(
			columns, {"starts_at": "2026-12-25T00:00:00+07:00", "ends_at": "2026-12-25T00:01:00+07:00"}
		)
		self.assertEqual(self.save({"startsAt": ""})[1], {"starts_at": None})
		# The stored start is 08:00 in Phnom Penh.
		self.save({"endsAt": "2026-12-24T08:01"})
		for end in ("2026-12-24T08:00", "2026-12-24T07:59", "tomorrow"):
			self.assert_rejected({"endsAt": end})

	def test_unchanged_items_are_kept_as_stored(self):
		self.assertEqual(self.save_items(KEEP[::-1]), [OLD_ITEM, ITEM])
		self.assertEqual(self.save_items(KEEP[:1]), [ITEM])

	def test_every_item_property_is_saved_and_loaded_back(self):
		change = {
			"id": ID_1,
			"internalName": "New",
			"published": False,
			"showAds": False,
			"actionType": "web",
			"actionUrl": "https://example.com/promotion",
			"openIn": "external_browser",
			"localizations": {
				"en": {
					"image_url": "https://example.com/n.png",
					"wide_image_url": "",
					"accessibility_text": " A ",
				},
				"km": {"image_url": "", "wide_image_url": "", "accessibility_text": " "},
			},
		}
		result, columns = self.save({"items": [change, KEEP[1]], "published": False})
		self.assertEqual(
			columns["items"][0],
			{
				"id": ID_1,
				"internal_name": "New",
				"is_publish": False,
				"show_ads": False,
				"action": {
					"type": "web",
					"url": "https://example.com/promotion",
					"open_in": "external_browser",
				},
				"localizations": {
					"en": {
						"image_url": "https://example.com/n.png",
						"wide_image_url": None,
						"accessibility_text": "A",
					}
				},
			},
		)
		for key in change.keys() - {"localizations"}:
			self.assertEqual(result["items"][0][key], change[key])

	def test_editing_one_field_keeps_the_rest_of_the_item(self):
		self.assertEqual(self.save_items([{"id": ID_1, "showAds": False}]), [{**ITEM, "show_ads": False}])
		zh = {"image_url": IMAGE, "wide_image_url": "", "accessibility_text": ""}
		item = self.save_items([{"id": ID_1, "localizations": {"zh": zh}}])[0]
		self.assertEqual(
			item["localizations"], {**ITEM["localizations"], "zh": {**zh, "wide_image_url": None}}
		)

	def test_new_item(self):
		new = {"id": "bni-new-1", "actionType": "none", "actionUrl": "", "localizations": {}}
		item = self.save_items([KEEP[0], new])[1]
		self.assertRegex(item.pop("id"), r"^[0-9a-f]{8}-[0-9a-f-]{27}$")
		self.assertEqual(
			item,
			{
				"internal_name": "",
				"is_publish": False,
				"show_ads": False,
				"action": None,
				"localizations": {},
			},
		)

	def test_old_item_is_cleaned_when_it_is_edited(self):
		shown = page.map_banner(ROW)["items"][1]
		self.assertEqual((shown["actionType"], shown["oldAction"]), ("", "category: new-arrivals"))
		# A new action has to be chosen first.
		self.assert_rejected({"items": [KEEP[0], {"id": ID_2, "showAds": True}]})
		item = self.save_items([KEEP[0], {"id": ID_2, "actionType": "none"}])[1]
		self.assertEqual(
			item,
			{
				"id": ID_2,
				"internal_name": "Old",
				"is_publish": False,
				"show_ads": False,
				"action": None,
				"localizations": {
					"en": {"image_url": IMAGE, "wide_image_url": None, "accessibility_text": ""}
				},
			},
		)

	def test_old_url_action_becomes_a_web_action(self):
		row = {**ROW, "items": [{**ITEM, "id": "item-1", "action": {"type": "url", "url": "https://a.com"}}]}
		item = self.save_items([{"id": "item-1", "showAds": False}], row=row)[0]
		self.assertEqual(item["action"], {"type": "web", "url": "https://a.com", "open_in": "webview"})
		self.assertNotEqual(item["id"], "item-1")  # Supabase needs a UUID

	def test_invalid_items_are_rejected(self):
		def loc(**fields):
			return {"localizations": {"en": {"image_url": IMAGE, **fields}}}

		for change in (
			{"internalName": "x" * 161},
			{"internalName": "Old"},  # the other item's name
			{"actionType": "category"},
			{"actionType": "deeplink", "actionUrl": "https://example.com"},
			{"actionType": "deeplink", "actionUrl": "dsku://"},
			{"actionType": "web", "actionUrl": "http://example.com"},
			{"actionType": "web", "actionUrl": ""},
			{"actionType": "web", "actionUrl": "https://example.com", "openIn": "popup"},
			{"localizations": []},
			{"localizations": {"fr": {"image_url": IMAGE}}},
			{"localizations": {"en": None}},
			{"localizations": {"zh": {"accessibility_text": "No image"}}},
			loc(image_url=""),  # a published item needs the English image
			loc(image_url="http://example.com/a.png"),
			loc(image_url="javascript:alert(1)"),
			loc(image_url="https://example.com/" + "a" * 2048),
			loc(wide_image_url="/files/a.png"),
			loc(accessibility_text="x" * 301),
		):
			self.assert_rejected({"items": [{"id": ID_1, **change}, KEEP[1]]})
		for items in ("x", ["x"], [{}], [{"id": "missing"}], [KEEP[0], KEEP[0]]):
			self.assert_rejected({"items": items})

	def test_item_limit(self):
		def with_new(count):
			return [*KEEP, *({"id": f"bni-new-{i}", "actionType": "none"} for i in range(count))]

		self.assertEqual(len(self.save_items(with_new(18))), 20)
		self.assert_rejected({"items": with_new(19)})

	def test_a_published_banner_needs_a_published_item(self):
		self.assert_rejected({"items": [{"id": ID_1, "published": False}, KEEP[1]]})
		self.assert_rejected({"items": []})
		self.save({"items": [], "published": False})
		draft = {**ROW, "is_publish": False, "items": [OLD_ITEM]}
		self.assert_rejected({"published": True}, row=draft)
		self.save({"title": "Other fields can be saved"}, row=draft)

	def test_stale_saves_are_rejected(self):
		self.assert_rejected({"title": "New"}, updated_at="older")
		self.assert_rejected({"title": "New"}, lose_race=True)

	def test_missing_migration_is_reported(self):
		old_row = {key: value for key, value in ROW.items() if key != "style"}
		with self.assertRaisesRegex(frappe.ValidationError, "fixed_banner_styles"):
			page.map_banner(old_row)
		with self.assertRaisesRegex(frappe.ValidationError, "fixed_banner_styles"):
			self.save({"title": "New"}, row=old_row)

	def create(self, name, title="Promotions", error=None):
		"""Run create_banner against a fake table; returns (page result, inserted row)."""
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase") as client:
			insert = client.return_value.table.return_value.insert
			execute = insert.return_value.execute
			execute.side_effect = error
			execute.return_value.data = [{**ROW, "is_publish": False, "items": [], "name": name.strip()}]
			result = page.create_banner(name, title)
		return result, insert.call_args.args[0]

	def test_create_adds_a_draft(self):
		result, row = self.create(" home.promotions ", " Promotions ")
		self.assertEqual(row, {"name": "home.promotions", "label": "Promotions", "style": "classic_banner"})
		self.assertEqual(
			(result["name"], result["published"], result["items"]), ("home.promotions", False, [])
		)

	def test_create_rejects_invalid_values(self):
		for name in ("", "Home", "home..a", ".home", "home.", "home-a", "home a", "home_a", "a" * 121):
			with self.subTest(name=name), self.assertRaises(frappe.ValidationError):
				self.create(name)
		for title in (" ", "x" * 161):
			with self.subTest(title=title), self.assertRaises(frappe.ValidationError):
				self.create("home.a", title)

	def test_supabase_errors_are_readable(self):
		with self.assertRaises(frappe.DuplicateEntryError):
			self.create("home.a", error=APIError({"code": "23505", "message": "duplicate key"}))
		with self.assertRaisesRegex(frappe.ValidationError, "fixed_banner_styles"):
			self.create("home.a", error=APIError({"code": "PGRST204", "message": "no column"}))
		with patch.object(frappe, "log_error") as log_error:
			with self.assertRaises(frappe.ValidationError) as raised:
				self.create("home.a", error=APIError({"code": "23514", "message": "secret detail"}))
		log_error.assert_called_once()
		self.assertNotIn("secret detail", str(raised.exception))

	def test_requires_system_manager(self):
		with (
			patch.object(frappe, "only_for", side_effect=frappe.PermissionError),
			patch.object(page, "init_supabase") as client,
		):
			for call in (
				page.get_banners,
				lambda: page.create_banner("home.a", "A"),
				lambda: page.save_banner("home.a", {}),
			):
				with self.assertRaises(frappe.PermissionError):
					call()
			client.assert_not_called()

	def test_upload_requires_system_manager(self):
		with patch.object(frappe, "only_for", side_effect=frappe.PermissionError):
			with self.assertRaises(frappe.PermissionError):
				page.upload_banner_image()

	def test_upload_attaches_public_image_and_returns_url(self):
		config = SimpleNamespace(max_bytes=10, public_url="https://cdn.example.com")
		upload = SimpleNamespace(filename="a.png", stream=BytesIO(b"image"))
		doc = MagicMock()
		doc.insert.return_value.file_url = "https://cdn.example.com/banners/a.png"
		with (
			patch.object(frappe, "only_for"),
			patch.object(page, "get_config", return_value=config),
			patch.object(page, "image_type", return_value=("png", "image/png")) as image_type,
			patch.object(frappe, "get_doc", return_value=doc) as get_doc,
			patch.object(frappe.local, "request", SimpleNamespace(files={"file": upload}), create=True),
		):
			self.assertEqual(page.upload_banner_image(), {"url": "https://cdn.example.com/banners/a.png"})
			values = get_doc.call_args.args[0]
			self.assertEqual((values["attached_to_doctype"], values["is_private"]), ("Page", 0))

			get_doc.reset_mock()
			upload.stream = BytesIO(b"x" * 11)
			with self.assertRaises(frappe.ValidationError):
				page.upload_banner_image()
			upload.stream = BytesIO(b"text")
			image_type.return_value = None
			with self.assertRaises(frappe.ValidationError):
				page.upload_banner_image()
			get_doc.assert_not_called()
