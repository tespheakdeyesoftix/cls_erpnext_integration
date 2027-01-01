from copy import deepcopy
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set import (
	shortcuts as page,
)

ITEM = {
	"id": "item-1",
	"action": {"type": "web", "url": "https://example.com", "open_in": "webview"},
	"is_publish": True,
	"internal_name": "Muji",
	"localizations": {
		"en": {"label": "Muji", "image_url": "https://example.com/a.webp", "accessibility_text": "Logo"},
		"km": {"label": "មូជី", "image_url": "", "accessibility_text": ""},
	},
}
ROW = {
	"id": "shortcut-1",
	"name": "dsku.home.shortcut",
	"label": "Brands",
	"display_style": "icon",
	"presentation": "scroll",
	"style": "soft_tiles",
	"background_color": "#EEF2F7",
	"show_border": False,
	"tile_width": 200,
	"tile_height": 131,
	"row_count": 2,
	"column_count": 4,
	"max_items": 20,
	"is_publish": False,
	"starts_at": None,
	"ends_at": None,
	"title_font_size": 11,
	"show_title": True,
	"titles": {"en": "Brands"},
	"items": [ITEM, {**ITEM, "id": "item-2"}],
	"updated_at": "2026-11-07T06:57:44+00:00",
}


class TestShortcuts(UnitTestCase):
	def save(self, changes, updated_at=ROW["updated_at"], same_name=(), row=ROW):
		"""Run save_shortcut against a fake table; returns (page result, columns written)."""
		table = MagicMock()
		found = table.select.return_value.eq.return_value
		found.limit.return_value.execute.return_value.data = [deepcopy(row)]
		found.neq.return_value.limit.return_value.execute.return_value.data = list(same_name)

		def update(columns):
			query = MagicMock()
			query.eq.return_value = query
			query.execute.return_value.data = [{**deepcopy(row), **columns}]
			return query

		table.update.side_effect = update
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase") as client:
			client.return_value.table.return_value = table
			result = page.save_shortcut(ROW["id"], changes, updated_at)
		return result, table.update.call_args.args[0] if table.update.called else None

	def test_every_property_is_saved_and_loaded_back(self):
		changes = {
			"name": "dsku.home.new",
			"title": "New",
			"titles": {"en": "Promo", "km": "ខ្មែរ"},
			"showTitle": False,
			"presentation": "carousel",
			"displayStyle": "brand_circle",
			"backgroundColor": "#1d5B15",
			"showBorder": True,
			"tileWidth": 80,
			"tileHeight": 104,
			"rowCount": 1,
			"columnCount": 5,
			"startDate": "2026-12-01",
			"endDate": "2026-12-31",
			"published": True,
		}
		before = page.map_shortcut(ROW)
		self.assertEqual(set(changes), set(before) - {"id", "fontSize", "updatedAt", "style", "items"})
		result, _columns = self.save(changes)
		for key, value in changes.items():
			with self.subTest(key=key):
				self.assertNotEqual(before[key], value)
				self.assertEqual(result[key], value)

	def test_every_style_is_accepted(self):
		for style in ("soft_tiles", "brand_circle", "spotlight", "compact_row"):
			with self.subTest(style=style):
				self.assertEqual(self.save({"displayStyle": style})[1]["style"], style)

	def test_deleted_columns_do_not_break_load_or_save(self):
		deleted = {
			"presentation",
			"style",
			"background_color",
			"show_border",
			"tile_width",
			"row_count",
			"title_font_size",
		}
		row = {column: value for column, value in ROW.items() if column not in deleted}
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase") as client:
			select = client.return_value.table.return_value.select
			select.return_value.order.return_value.execute.return_value.data = [deepcopy(row)]
			result = page.get_shortcuts()
		# Naming a deleted column makes Supabase reject the whole request.
		select.assert_called_once_with("*")
		shortcut = result["shortcuts"][0]
		self.assertEqual((shortcut["name"], shortcut["tileHeight"]), (ROW["name"], ROW["tile_height"]))
		hidden = {"presentation", "displayStyle", "backgroundColor", "showBorder", "tileWidth", "rowCount"}
		self.assertFalse(hidden & shortcut.keys())
		# A page opened before the columns were deleted can still send them.
		old_page = {
			"contentStyle": "icon_only",
			"contentLayout": "vertical",
			"presentation": "carousel",
			"displayStyle": "spotlight",
			"backgroundColor": "#1D5B15",
			"showBorder": True,
			"tileWidth": 80,
		}
		self.assertIsNone(self.save(old_page, row=row)[1])
		columns = self.save({**old_page, "title": "New"}, row=row)[1]
		self.assertEqual(set(columns), {"label", "updated_at"})

	def test_font_size_is_always_13(self):
		result, columns = self.save({"title": "New"})
		self.assertEqual(set(columns), {"label", "title_font_size", "updated_at"})
		self.assertEqual((columns["title_font_size"], result["fontSize"]), (13, 13))

	def test_item_edit_keeps_everything_else(self):
		change = {"id": "item-2", "localizations": {"en": {"label": " IKEA "}, "km": {"label": ""}}}
		first, second = self.save({"items": [change]})[1]["items"]
		self.assertEqual(first, ITEM)
		expected = deepcopy(ROW["items"][1])
		expected["localizations"]["en"]["label"] = "IKEA"
		del expected["localizations"]["km"]  # nothing left in it
		self.assertEqual(second, expected)

	def test_no_changes_write_nothing(self):
		self.assertIsNone(self.save({})[1])

	def test_invalid_saves_are_rejected(self):
		def item(**localizations):
			return {"items": [{"id": "item-1", "localizations": localizations}]}

		for change in (
			{"name": " "},
			{"title": ""},
			{"presentation": "x"},
			{"displayStyle": "x"},
			{"backgroundColor": "red"},
			{"backgroundColor": "#FFF"},
			{"backgroundColor": ""},
			{"tileWidth": 0},
			{"tileHeight": ""},
			{"rowCount": 1.5},
			{"columnCount": True},
			{"startDate": "soon"},
			{"startDate": "2026-12-31", "endDate": "2026-12-01"},
			{"items": [{"id": "missing"}]},
			item(fr={"label": "Bonjour"}),
			item(en={"label": "", "image_url": ""}),
			item(en={"image_url": "javascript:alert(1)"}),
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				self.save(change)

	def test_stale_save_and_duplicate_name_are_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			self.save({"title": "New"}, updated_at="older")
		with self.assertRaises(frappe.ValidationError):
			self.save({"name": "ngo"}, same_name=[{"id": "other"}])

	def test_requires_system_manager(self):
		with patch.object(frappe, "only_for", side_effect=frappe.PermissionError):
			for call in (page.get_shortcuts, lambda: page.save_shortcut("shortcut-1", {})):
				with self.assertRaises(frappe.PermissionError):
					call()
