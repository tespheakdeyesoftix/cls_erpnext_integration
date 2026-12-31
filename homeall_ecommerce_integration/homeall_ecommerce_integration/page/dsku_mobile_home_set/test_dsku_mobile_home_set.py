from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set import (
	dsku_mobile_home_set as page,
)

STORED = {
	"id": "item-1",
	"action": {"type": "deeplink", "url": "dsku://businesses"},
	"is_publish": True,
	"show_title": True,
	"internal_name": "Old",
	"localizations": {
		"en": {"title": "Title", "image_url": "https://example.com/a.png", "focal_x": 1, "other": "kept"},
	},
}


ROW = {
	"id": "banner-1",
	"name": "dsku.home.banners",
	"label": "Home",
	"layout_template": "carousel",
	"shape_preset": "wide_3_1",
	"background_color": "#1D5B15",
	"max_items": 5,
	"autoplay": True,
	"autoplay_interval_ms": 5000,
	"loop": True,
	"show_indicators": True,
	"is_publish": True,
	"show_title": True,
	"titles": {"en": "News"},
	"items": [STORED],
	"created_at": "2026-10-05T07:08:18+00:00",
	"updated_at": "2026-12-24T08:43:24+00:00",
}


class TestDskuMobileHomeSet(UnitTestCase):
	def merge(self, **change):
		return page._merge_items([deepcopy(STORED)], [{"id": "item-1", **change}])[0]

	def test_unchanged_item_is_kept(self):
		self.assertEqual(self.merge(), STORED)

	def test_item_fields_and_localizations_are_saved(self):
		item = self.merge(
			internalName=" New ",
			showTitle=False,
			localizations={
				"en": {"title": "", "cta_label": "Shop", "accessibility_text": "", "focal_x": 0.25, "focal_y": 0},
				"km": {"title": "ខ្មែរ", "wide_image_url": "https://example.com/w.png"},
			},
		)
		self.assertEqual((item["internal_name"], item["show_title"]), ("New", False))
		english = item["localizations"]["en"]
		self.assertIsNone(english["title"])
		self.assertEqual(english["accessibility_text"], "")
		self.assertEqual((english["cta_label"], english["focal_x"], english["focal_y"]), ("Shop", 0.25, 0))
		self.assertEqual((english["image_url"], english["other"]), ("https://example.com/a.png", "kept"))
		self.assertEqual(item["localizations"]["km"]["wide_image_url"], "https://example.com/w.png")

	def test_blank_language_is_not_stored(self):
		item = self.merge(localizations={"zh": {"title": " ", "focal_x": 0.5, "focal_y": 0.5}})
		self.assertEqual(list(item["localizations"]), ["en"])

	def test_invalid_localizations_are_rejected(self):
		for change in (
			[],
			{"fr": {"title": "Bonjour"}},
			{"en": None},
			{"en": {"focal_x": 1.1}},
			{"en": {"focal_y": "0.5"}},
			{"en": {"title": "", "image_url": ""}},
			{"en": {"image_url": "javascript:alert(1)"}},
			{"en": {"wide_image_url": "/files/a.png"}},
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				self.merge(localizations=change)

	def save(self, changes, row=ROW, updated_at=ROW["updated_at"]):
		"""Run save_banner_set against a fake table; returns (page result, columns written)."""
		table = MagicMock()
		table.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [deepcopy(row)]

		def update(columns):
			query = MagicMock()
			query.eq.return_value = query
			query.execute.return_value.data = [{**deepcopy(row), **columns}]
			return query

		table.update.side_effect = update
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase") as client:
			client.return_value.table.return_value = table
			result = page.save_banner_set(row["name"], changes, updated_at)
		return result, table.update.call_args.args[0] if table.update.called else None

	def test_every_banner_property_is_saved_and_loaded_back(self):
		changes = {
			"title": "New",
			"titles": {"en": "Promo", "km": "ខ្មែរ"},
			"showTitle": False,
			"display": "Horizontal Cards",
			"aspect": "Card 3 2",
			"backgroundColor": "#112233",
			"maxItems": 8,
			"autoplay": False,
			"interval": 7,
			"loop": False,
			"showIndicators": False,
			"status": "Draft",
			"startDate": "2026-12-01",
			"endDate": "2026-12-31",
		}
		before = page.map_banner(ROW)
		read_only = {"id", "key", "createdAt", "updatedAt", "items"}
		self.assertEqual(set(changes), set(before) - read_only)
		result, _columns = self.save(changes)
		for key, value in changes.items():
			with self.subTest(key=key):
				self.assertNotEqual(before[key], value)
				self.assertEqual(result[key], value)

	def test_every_item_property_is_saved_and_loaded_back(self):
		change = {
			"id": "item-1",
			"internalName": "New",
			"showTitle": False,
			"linkType": "URL",
			"linkTarget": "https://example.com",
			"published": False,
			"localizations": {
				"en": {
					"title": "T",
					"subtitle": "S",
					"cta_label": "C",
					"accessibility_text": "A",
					"image_url": "https://example.com/n.png",
					"wide_image_url": "https://example.com/w.png",
					"focal_x": 0.1,
					"focal_y": 0.9,
				}
			},
		}
		item = self.save({"items": [change]})[0]["items"][0]
		for key in change.keys() - {"localizations"}:
			self.assertEqual(item[key], change[key])
		self.assertEqual(item["localizations"]["en"], {**change["localizations"]["en"], "other": "kept"})
		self.assertEqual(
			(item["title"], item["subtitle"], item["imageUrl"]), ("T", "S", "https://example.com/n.png")
		)

	def test_carousel_settings_survive_an_unrelated_save(self):
		columns = self.save({"title": "New"})[1]
		self.assertEqual(set(columns), {"label", "updated_at"})

	def test_removed_content_style_is_not_written(self):
		# A page opened before the column was deleted from Supabase can still send it.
		self.assertIsNone(self.save({"contentStyle": "image_only"})[1])
		columns = self.save({"title": "New", "contentStyle": "image_only"})[1]
		self.assertEqual(set(columns), {"label", "updated_at"})

	def test_single_turns_off_rotation(self):
		columns = self.save({"display": "Single", "autoplay": True, "maxItems": 4})[1]
		self.assertEqual(columns["max_items"], 1)
		self.assertFalse(columns["autoplay"] or columns["loop"] or columns["show_indicators"])

	def test_invalid_or_stale_saves_are_rejected(self):
		for change in (
			{"backgroundColor": "red"},
			{"maxItems": 0},
			{"maxItems": ""},
			{"startDate": "2026-12-31", "endDate": "2026-12-01"},
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				self.save(change)
		with self.assertRaises(frappe.ValidationError):
			self.save({"title": "New"}, updated_at="older")

	def test_no_changes_write_nothing(self):
		self.assertIsNone(self.save({})[1])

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
