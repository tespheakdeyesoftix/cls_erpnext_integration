from copy import deepcopy
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set import (
	layouts as page,
)

BANNER = {"id": "b-1", "type": "banner", "enabled": False, "settings": {"banner_name": "home.hero"}}
FLASH = {
	"id": "b-2",
	"type": "flash_sales",
	"titles": {"en": "Flash Sale", "km": "ការលក់រហ័ស"},
	"enabled": True,
	"settings": {"limit": 10, "theme": "dark"},  # `theme`: a key the page does not know
	"show_title": False,
}
UNKNOWN = {"id": "b-3", "type": "video", "enabled": True, "settings": {"url": "x"}, "extra": 1}
BLOCKS = [BANNER, FLASH, UNKNOWN]
ROW = {
	"id": "layout-1",
	"key": "dsku-home",
	"name": "DSKU Home",
	"draft_blocks": BLOCKS,
	"published_blocks": BLOCKS,
	"published_version": 59,
	"published_at": "2026-12-25T04:48:39.44071+00:00",
	"updated_at": "2026-12-25T04:48:39.456295+00:00",
}
KEEP = [{"id": block["id"]} for block in BLOCKS]


class FakeSupabase:
	"""Holds one layout row; every banner and shortcut named `home.*` exists. `home.cards` has a style that
	does not work as a hero."""

	def __init__(self, row, lose_race=False):
		self.row, self.lose_race, self.written = deepcopy(row), lose_race, None

	def table(self, name):
		table = MagicMock()
		if name != page.TABLE:

			def by_name(_column, value):
				query = MagicMock()
				style = "horizontal_cards" if value == "home.cards" else "carousel"
				found = [{"name": value, "layout_template": style}] if value.startswith("home.") else []
				query.limit.return_value.execute.return_value.data = found
				return query

			table.select.return_value.eq.side_effect = by_name
			table.select.return_value.order.return_value.execute.return_value.data = [
				{"name": "home.a", "label": name}
			]
			return table

		table.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [self.row]

		def update(columns):
			self.written = columns
			query = MagicMock()
			query.eq.return_value = query
			query.execute.return_value.data = [] if self.lose_race else [{**self.row, **columns}]
			return query

		table.update.side_effect = update
		return table


class TestLayouts(UnitTestCase):
	def call(self, method, *args, row=ROW, updated_at=ROW["updated_at"], **options):
		"""Run save/publish against a fake client; returns (page result, columns written)."""
		client = FakeSupabase(row, **options)
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase", return_value=client):
			result = method(ROW["id"], *args, updated_at)
		return result, client.written

	def save(self, changes, **options):
		return self.call(page.save_layout, changes, **options)

	def save_blocks(self, blocks):
		return self.save({"blocks": blocks})[1]["draft_blocks"]

	def test_load(self):
		client = FakeSupabase(ROW)
		with patch.object(frappe, "only_for"), patch.object(page, "init_supabase", return_value=client):
			result = page.get_layout()
		layout = result["layout"]
		self.assertEqual((layout["title"], layout["publishedVersion"]), ("DSKU Home", 59))
		self.assertFalse(layout["hasUnpublished"])
		self.assertEqual([b["enabled"] for b in layout["blocks"]], [False, True, True])
		self.assertFalse(layout["blocks"][1]["showTitle"])
		self.assertEqual(set(result["references"]), {"banners", "app_shortcuts"})

	def test_save_writes_only_the_draft(self):
		result, columns = self.save({"title": " Home ", "blocks": KEEP[:2]})
		self.assertEqual(set(columns), {"name", "draft_blocks", "updated_at"})
		self.assertEqual((columns["name"], columns["draft_blocks"]), ("Home", BLOCKS[:2]))
		self.assertTrue(result["hasUnpublished"])
		self.assertEqual(result["publishedVersion"], 59)

	def test_reorder_hide_and_remove(self):
		blocks = self.save_blocks([KEEP[0], {"id": "b-3", "enabled": False}, KEEP[1]])
		self.assertEqual(blocks, [BANNER, {**UNKNOWN, "enabled": False}, FLASH])
		self.assertEqual(self.save_blocks([KEEP[0], KEEP[2]]), [BANNER, UNKNOWN])

	def test_hero_stays_first(self):
		self.assertEqual(page.map_layout(ROW)["heroId"], "b-1")
		self.assertIsNone(page.map_layout({**ROW, "draft_blocks": [FLASH, BANNER]})["heroId"])
		for blocks in ([], KEEP[1:], [KEEP[1], KEEP[0], KEEP[2]]):
			with self.subTest(blocks=blocks), self.assertRaises(frappe.ValidationError):
				self.save({"blocks": blocks})

	def test_hero_needs_a_fitting_banner(self):
		def change(name):
			return {"id": "b-1", "settings": {"banner_name": name}}

		blocks = self.save_blocks([change("home.new"), *KEEP[1:]])
		self.assertEqual(blocks[0]["settings"], {"banner_name": "home.new"})
		with self.assertRaises(frappe.ValidationError):
			self.save({"blocks": [change("home.cards"), *KEEP[1:]]})
		# Any style works in the body.
		new = {"id": "blk-new-1", "type": "banner", "settings": {"banner_name": "home.cards"}}
		self.assertEqual(len(self.save_blocks([*KEEP, new])), 4)

	def test_body_block_limit(self):
		def with_new(count):
			return [*KEEP, *({"id": f"blk-new-{i}", "type": "brands"} for i in range(count))]

		self.assertEqual(len(self.save_blocks(with_new(28))), 31)  # the hero and 30 body blocks
		with self.assertRaises(frappe.ValidationError):
			self.save({"blocks": with_new(29)})

	def test_edit_keeps_everything_else(self):
		change = {
			"id": "b-2",
			"titles": {"en": " Deals ", "km": "", "zh": "抢购"},
			"showTitle": True,
			"settings": {"limit": 5},
		}
		blocks = self.save_blocks([KEEP[0], change, KEEP[2]])
		self.assertEqual(
			blocks[1],
			{
				**FLASH,
				"titles": {"en": "Deals", "zh": "抢购"},
				"show_title": True,
				"settings": {"limit": 5, "theme": "dark"},
			},
		)
		self.assertEqual([blocks[0], blocks[2]], [BANNER, UNKNOWN])

	def test_every_type_can_be_added(self):
		for block_type, definition in page.BLOCK_TYPES.items():
			with self.subTest(type=block_type):
				needed = {k: "home.a" for k, f in definition["settings"].items() if f["kind"] == "reference"}
				new = {"id": "blk-new-1", "type": block_type, "enabled": True, "settings": needed}
				block = self.save_blocks([*KEEP, new])[3]
				self.assertEqual((block["type"], block["enabled"]), (block_type, True))
				self.assertEqual(set(block["settings"]), set(definition["settings"]))
				self.assertNotEqual(block["id"], "blk-new-1")

	def test_type_of_a_saved_block_cannot_change(self):
		self.assertEqual(self.save_blocks([{"id": "b-1", "type": "shortcuts"}])[0]["type"], "banner")

	def test_no_changes_write_nothing(self):
		self.assertIsNone(self.save({})[1])

	def test_invalid_saves_are_rejected(self):
		def flash(**change):
			return {"blocks": [KEEP[0], {"id": "b-2", **change}]}

		for change in (
			{"title": " "},
			{"blocks": "x"},
			{"blocks": [KEEP[0], "x"]},
			{"blocks": [KEEP[0], {"id": "missing"}]},
			{"blocks": [{"id": "b-1"}, {"id": "b-1"}]},
			{"blocks": [KEEP[0], {"id": "blk-new-1", "type": "video"}]},
			{"blocks": [KEEP[0], {"id": "blk-new-1", "type": "banner"}]},
			{"blocks": [{"id": "b-1", "settings": {"banner_name": "gone"}}]},
			{"blocks": [{"id": "b-1", "settings": {"banner_name": ""}}]},
			{"blocks": [{"id": "b-1", "titles": {"en": "No titles here"}}]},
			{"blocks": [KEEP[0], {"id": "b-3", "settings": {"url": "y"}}]},
			{
				"blocks": [
					KEEP[0],
					{"id": "blk-new-1", "type": "brands", "settings": {"presentation": "grid"}},
				]
			},
			flash(settings={"limit": 0}),
			flash(settings={"limit": 1.5}),
			flash(settings={"limit": True}),
			flash(settings={"limit": ""}),
			flash(titles={"fr": "Vente"}),
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				self.save(change)

	def test_publish_copies_the_draft(self):
		draft = [FLASH]
		result, columns = self.call(page.publish_layout, row={**ROW, "draft_blocks": draft})
		self.assertEqual(
			set(columns), {"published_blocks", "published_version", "published_at", "updated_at"}
		)
		self.assertEqual((columns["published_blocks"], columns["published_version"]), (draft, 60))
		self.assertFalse(result["hasUnpublished"])

	def test_publish_without_changes_writes_nothing(self):
		self.assertIsNone(self.call(page.publish_layout)[1])

	def test_empty_layout_is_not_published(self):
		with self.assertRaises(frappe.ValidationError):
			self.call(page.publish_layout, row={**ROW, "draft_blocks": []})

	def test_stale_writes_are_rejected(self):
		changed = {**ROW, "draft_blocks": [FLASH]}
		for options in ({"updated_at": "older"}, {"lose_race": True}):
			with self.subTest(**options):
				with self.assertRaises(frappe.ValidationError):
					self.save({"title": "New"}, **options)
				with self.assertRaises(frappe.ValidationError):
					self.call(page.publish_layout, row=changed, **options)

	def test_requires_system_manager(self):
		with (
			patch.object(frappe, "only_for", side_effect=frappe.PermissionError),
			patch.object(page, "init_supabase") as client,
		):
			for call in (
				page.get_layout,
				lambda: page.save_layout("layout-1", {}),
				lambda: page.publish_layout("layout-1"),
			):
				with self.assertRaises(frappe.PermissionError):
					call()
			client.assert_not_called()
