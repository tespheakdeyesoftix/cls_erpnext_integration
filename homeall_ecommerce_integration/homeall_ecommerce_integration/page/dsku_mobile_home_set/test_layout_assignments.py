from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set import (
	layout_assignments as page,
)

LAYOUTS = [
	{"id": "default", "name": "Default home", "screen_key": "home", "published_version": 6},
	{"id": "dsku", "name": "DSKU Home", "screen_key": "dsku-home", "published_version": 59},
	{"id": "new", "name": "New", "screen_key": "dsku-home", "published_version": 0},
]


def assignment(id, audience, layout, screen="dsku-home", user=None):
	return {
		"id": id,
		"target_type": audience,
		"layout_id": layout,
		"screen_key": screen,
		"user_id": user,
	}


ASSIGNMENTS = [
	assignment("a-1", "vendor", "default", "home"),
	assignment("a-2", "user", "dsku", user="user-1"),
	assignment("a-3", "global", "dsku"),
]


class FakeQuery:
	"""Runs the few query-builder calls the page makes on a list of rows."""

	def __init__(self, rows):
		self.rows, self.matches, self.action = rows, [], lambda found: found

	def select(self, _columns):
		return self

	def limit(self, _count):
		return self

	def eq(self, column, value):
		self.matches.append(lambda row: row[column] == value)
		return self

	def neq(self, column, value):
		self.matches.append(lambda row: row[column] != value)
		return self

	def is_(self, column, _null):
		self.matches.append(lambda row: row[column] is None)
		return self

	def update(self, values):
		self.action = lambda found: [row.update(values) or row for row in found]
		return self

	def delete(self):
		self.action = lambda found: [self.rows.remove(row) or row for row in found]
		return self

	def insert(self, row):
		self.action = lambda _found: self.rows.append({"id": "a-new", **row})
		return self

	def execute(self):
		found = [row for row in self.rows if all(match(row) for match in self.matches)]
		return SimpleNamespace(data=deepcopy(self.action(found)))


class TestLayoutAssignments(UnitTestCase):
	def setUp(self):
		self.rows = deepcopy(ASSIGNMENTS)
		tables = {page.TABLE: self.rows, page.LAYOUTS_TABLE: LAYOUTS}
		client = MagicMock()
		client.table.side_effect = lambda name: FakeQuery(tables[name])
		users = [{"name": "user-1", "full_name": "Dara", "username": "dara", "phone_number": "012"}]
		db = MagicMock()
		db.exists.side_effect = lambda _doctype, name: name in ("user-1", "user-2")
		self.get_list = MagicMock(return_value=users)
		for target, name, value in (
			(frappe, "only_for", MagicMock()),
			(frappe, "get_list", self.get_list),
			(frappe, "db", db),
			(page, "init_supabase", MagicMock(return_value=client)),
		):
			patcher = patch.object(target, name, value, create=True)
			patcher.start()
			self.addCleanup(patcher.stop)

	def test_list(self):
		result = page.get_assignments()
		self.assertEqual([a["id"] for a in result["assignments"]], ["a-3", "a-2", "a-1"])
		self.assertEqual([a["thisScreen"] for a in result["assignments"]], [True, True, False])
		self.assertEqual(result["assignments"][1]["userLabel"], "Dara")
		self.assertEqual(result["assignments"][2]["layoutName"], "Default home")
		# Only published layouts of this screen can be assigned.
		self.assertEqual(result["layouts"], [{"id": "dsku", "name": "DSKU Home"}])

	def test_an_existing_assignment_is_replaced(self):
		self.rows[2]["layout_id"] = "old"
		page.set_assignment("global", "dsku")
		self.assertEqual(len(self.rows), 3)
		self.assertEqual(self.rows[2]["layout_id"], "dsku")
		self.assertEqual(self.rows[0], ASSIGNMENTS[0])

	def test_a_new_assignment_is_added(self):
		page.set_assignment("vendor", "dsku", "user-1")  # the user only counts for the user audience
		page.set_assignment("user", "dsku", "user-2")
		added = [(r["target_type"], r["user_id"], r["screen_key"], r["layout_id"]) for r in self.rows[3:]]
		self.assertEqual(
			added, [("vendor", None, "dsku-home", "dsku"), ("user", "user-2", "dsku-home", "dsku")]
		)
		self.assertEqual(self.rows[:3], ASSIGNMENTS)

	def test_invalid_assignments_are_rejected(self):
		for args in (
			("everyone", "dsku"),
			("user", "dsku"),
			("user", "dsku", "missing"),
			("global", "default"),
			("global", "new"),
			("global", "missing"),
		):
			with self.subTest(args=args), self.assertRaises(frappe.ValidationError):
				page.set_assignment(*args)
		self.assertEqual(self.rows, ASSIGNMENTS)

	def test_remove(self):
		for id in ("a-1", "a-3", "missing"):  # another screen, the global one
			with self.subTest(id=id), self.assertRaises(frappe.ValidationError):
				page.remove_assignment(id)
		page.remove_assignment("a-2")
		self.assertEqual([row["id"] for row in self.rows], ["a-1", "a-3"])

	def test_search(self):
		self.assertEqual(page.search_users(" d "), [])
		self.get_list.assert_not_called()
		self.assertEqual(page.search_users("dar"), [{"id": "user-1", "label": "Dara", "detail": "012"}])

	def test_requires_system_manager(self):
		page.init_supabase.reset_mock()
		with patch.object(frappe, "only_for", side_effect=frappe.PermissionError):
			for call in (
				page.get_assignments,
				lambda: page.search_users("dara"),
				lambda: page.set_assignment("global", "dsku"),
				lambda: page.remove_assignment("a-2"),
			):
				with self.assertRaises(frappe.PermissionError):
					call()
		page.init_supabase.assert_not_called()
