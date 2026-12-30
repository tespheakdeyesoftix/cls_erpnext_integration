from unittest import TestCase
from unittest.mock import MagicMock, patch

from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import sync

PARENTS = {"Root": None, "Food": "Root", "Snacks": "Food", "Drinks": "Food"}
IDS = {name: f"00000000-0000-4000-8000-{index:012d}" for index, name in enumerate(PARENTS)}


class TestUpsertItemGroup(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	def setUp(self):
		self.events = []
		self.db = MagicMock()
		self.db.set_value.side_effect = lambda doctype, name, *a, **k: self.events.append(("lock", name))
		self.db.commit.side_effect = lambda: self.events.append(("commit",))
		self.supabase = MagicMock()
		self.supabase.table.return_value.upsert.side_effect = self.upload
		self.log_error = MagicMock()
		for mocked in (
			patch.object(sync.frappe, "db", self.db),
			patch.object(sync.frappe, "get_doc", side_effect=lambda doctype, name: self.group(name)),
			patch.object(
				sync.frappe, "get_all", side_effect=lambda *a, **k: [self.group(name) for name in PARENTS]
			),
			patch.object(sync.frappe, "log_error", self.log_error),
			patch.object(sync, "init_supabase", return_value=self.supabase),
			patch.object(sync.translation, "sync_to_supabase_queues"),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def group(self, name):
		return sync.frappe._dict(name=name, parent_item_group=PARENTS[name], custom_supabase_id=IDS[name])

	def upload(self, data, **kwargs):
		self.events.append(("upload", data["name"]))
		return MagicMock()

	def test_commits_each_group_before_the_next_request(self):
		self.assertEqual(sync.upsert_item_group("Snacks"), IDS["Snacks"])

		expected = []
		for name in ("Root", "Food", "Snacks"):
			expected += [("upload", name), ("lock", name), ("commit",)]
		self.assertEqual(self.events, expected)

	def test_sync_item_groups_uploads_shared_parents_once(self):
		sync.sync_item_groups()

		self.log_error.assert_not_called()
		uploads = [event[1] for event in self.events if event[0] == "upload"]
		self.assertEqual(uploads, ["Root", "Food", "Snacks", "Drinks"])
		self.assertEqual(self.events[-1], ("commit",))
