from unittest import TestCase
from unittest.mock import MagicMock, call, patch

import httpx
from postgrest.exceptions import APIError

from homeall_ecommerce_integration import controller, hooks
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
			patch.object(sync, "sync_translations"),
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
		sync.sync_translations.assert_called_once_with("Item Group", IDS)


class TestPriceList(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	SUPABASE_ID = "00000000-0000-4000-8000-000000000001"

	def setUp(self):
		self.supabase = MagicMock()
		self.db = MagicMock()
		self.db.get_value.return_value = None  # no other list with the same ID
		self.log_error = MagicMock()
		self.init_supabase = MagicMock(return_value=self.supabase)
		for mocked in (
			patch.object(sync.frappe, "db", self.db),
			patch.object(sync.frappe, "log_error", self.log_error),
			patch.object(sync.frappe, "get_traceback", return_value="traceback"),
			patch.object(sync.frappe, "throw", side_effect=sync.frappe.ValidationError),
			patch.object(sync, "_", side_effect=lambda text: text),
			patch.object(sync, "init_supabase", self.init_supabase),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def price_list(self, **values):
		return sync.frappe._dict(
			{"name": "Retail", "price_list_name": "Retail", "custom_supabase_id": self.SUPABASE_ID, **values}
		)

	def test_sync_sends_only_existing_columns(self):
		self.assertEqual(
			sync.prepare_price_list_data(self.price_list(custom_is_publish=0), self.SUPABASE_ID),
			{"id": self.SUPABASE_ID, "price_list_name": "Retail"},
		)

	def test_delete_removes_the_prices_and_then_the_list(self):
		sync.delete_price_list(self.price_list(), "after_delete")

		# Every call on the client, so an unfiltered delete or another table would fail here.
		self.assertEqual(
			self.supabase.mock_calls,
			[
				*call.table("product_prices").delete().eq("price_list_id", self.SUPABASE_ID).execute().call_list(),
				*call.table("price_lists").delete().eq("id", self.SUPABASE_ID).execute().call_list(),
			],
		)
		self.log_error.assert_not_called()
		sync.frappe.throw.assert_not_called()

	def test_delete_without_a_valid_id_makes_no_request(self):
		for supabase_id in (None, "", "not-a-uuid"):
			with self.subTest(supabase_id=supabase_id):
				sync.delete_price_list(self.price_list(custom_supabase_id=supabase_id))

		self.init_supabase.assert_not_called()
		sync.frappe.throw.assert_not_called()

	def test_delete_is_stopped_when_another_list_has_the_same_id(self):
		self.db.get_value.return_value = "Wholesale"
		with self.assertRaises(sync.frappe.ValidationError):
			sync.delete_price_list(self.price_list(), "after_delete")

		self.init_supabase.assert_not_called()

	def test_supabase_error_is_logged_and_stops_the_delete(self):
		execute = self.supabase.table.return_value.delete.return_value.eq.return_value.execute
		refused = APIError({"message": "still referenced", "code": "23503"})
		for name, responses in (
			("prices fail", [httpx.ConnectError("down")]),
			("list is refused", [MagicMock(), refused]),
		):
			with self.subTest(name):
				self.log_error.reset_mock()
				execute.reset_mock()
				execute.side_effect = responses
				with self.assertRaises(sync.frappe.ValidationError):
					sync.delete_price_list(self.price_list(), "after_delete")

				self.assertEqual(execute.call_count, len(responses))
				self.log_error.assert_called_once()
				logged = self.log_error.call_args.kwargs
				self.assertEqual(logged["title"], "Supabase Price List Delete Error")
				self.assertIn("Retail", logged["message"])
				# A normal insert would be lost when the failed delete is rolled back.
				self.assertTrue(logged["defer_insert"])

	def test_merge_is_blocked_but_rename_is_not(self):
		sync.block_price_list_merge(self.price_list(), "before_rename", "Retail", "Shop", False)
		sync.block_price_list_merge(
			self.price_list(custom_supabase_id=None), "before_rename", "Retail", "Shop", True
		)
		sync.frappe.throw.assert_not_called()

		with self.assertRaises(sync.frappe.ValidationError):
			sync.block_price_list_merge(self.price_list(), "before_rename", "Retail", "Shop", True)

	def test_hooks_are_only_on_price_list(self):
		events = hooks.doc_events["Price List"]

		self.assertEqual(events["after_delete"], f"{sync.__name__}.delete_price_list")
		self.assertEqual(events["before_rename"], f"{sync.__name__}.block_price_list_merge")
		self.assertNotIn("on_trash", events)
		for event in ("after_insert", "on_update", "after_rename"):
			self.assertEqual(events[event], "homeall_ecommerce_integration.controller.update_sync_status")
		for doctype, other_events in hooks.doc_events.items():
			if doctype != "Price List":
				self.assertNotIn("price_list", str(other_events))


class TestUomRename(TestCase):
	def rename(self, items):
		db = MagicMock()
		with (
			patch.object(controller.frappe, "db", db),
			patch.object(controller.frappe, "get_all", return_value=items) as get_all,
		):
			controller.mark_uom_items_unsynced(MagicMock(), "after_rename", "Glass", "gls", False)

		self.assertEqual(
			get_all.call_args.kwargs["filters"],
			{"parenttype": "Item", "uom": "gls", "custom_is_publish": 1},
		)
		for update in db.set_value.call_args_list:
			self.assertEqual(update.args[2:], ("custom_is_synced", 0))
			self.assertEqual(update.kwargs, {"update_modified": False})
		return [update.args[:2] for update in db.set_value.call_args_list]

	def test_hook_is_registered(self):
		self.assertEqual(
			hooks.doc_events["UOM"],
			{"after_rename": f"{controller.__name__}.{controller.mark_uom_items_unsynced.__name__}"},
		)

	def test_marks_items_and_prices_with_the_new_name(self):
		self.assertEqual(
			self.rename(["A", "A"]),
			[
				("Item", {"stock_uom": "gls"}),
				("Item", {"name": ["in", ["A"]]}),
				("Item Price", {"uom": "gls"}),
			],
		)

	def test_no_published_conversion_makes_no_item_list_update(self):
		self.assertEqual(
			self.rename([]), [("Item", {"stock_uom": "gls"}), ("Item Price", {"uom": "gls"})]
		)


class TestProductUoms(TestCase):
	def uoms(self, *rows):
		item = sync.frappe._dict(
			name="A",
			stock_uom="ctn",
			custom_business_profile="Shop",
			modified="2027-01-01 00:00:00",
			uoms=[
				sync.frappe._dict(
					uom=uom,
					conversion_factor=factor,
					custom_is_publish=publish,
					custom_allow_online_order=allow_order,
				)
				for uom, factor, publish, allow_order in rows
			],
		)
		with patch.object(sync.frappe, "get_all", return_value=[]):
			return sync.item_to_product(item, None, "USD")["uoms"]

	def test_extra_uom_is_sent_with_the_base_uom(self):
		self.assertEqual(
			self.uoms(("box", 0.1, 1, 0), ("pack", 0.005, 0, 1), ("ctn", 1, 0, 0)),
			[
				{"uom": "ctn", "conversion_factor": 1, "allow_order": True},
				{"uom": "box", "conversion_factor": 0.1, "allow_order": False},
			],
		)

	def test_no_published_extra_uom_sends_an_empty_list(self):
		self.assertEqual(self.uoms(("ctn", 1, 1, 1), ("pack", 0.005, 0, 1)), [])


class FakeSite:
	"""In-memory tables behind the few frappe calls that sync_products uses."""

	def __init__(self):
		self.tables = {"Item": {}, "Item Group": {}, "App Translations": {}}

	def add(self, doctype, name, **values):
		self.tables[doctype][name] = sync.frappe._dict(name=name, **values)

	def matches(self, row, filters):
		for field, condition in filters.items():
			value = row.get(field)
			if not isinstance(condition, list):
				if value != condition:
					return False
			elif condition[0] == ">":
				if not value > condition[1]:
					return False
			elif condition[0] == "in":
				if value not in condition[1]:
					return False
			elif condition == ["is", "set"]:
				if not value:
					return False
			else:
				raise AssertionError(f"Unsupported filter: {condition}")
		return True

	def get_all(self, doctype, filters=None, fields=None, pluck=None, order_by=None, limit=None):
		rows = [row for row in self.tables[doctype].values() if self.matches(row, filters or {})]
		if order_by:
			assert order_by == "name asc"
			rows.sort(key=lambda row: row.name)
		rows = rows[:limit]
		return [row[pluck] if pluck else sync.frappe._dict(row) for row in rows]

	def get_doc(self, doctype, name):
		return sync.frappe._dict(self.tables[doctype][name])

	def set_value(self, doctype, name, values, **kwargs):
		self.tables[doctype][name].update(values)


class TestSyncWithoutQueue(TestCase):
	"""Fully mocked: no site database or Supabase access."""

	def setUp(self):
		self.site = FakeSite()
		for name, parent in PARENTS.items():
			self.add_group(name, parent)

		self.db = MagicMock()
		self.db.set_value.side_effect = self.site.set_value
		self.db.sql.return_value = []  # no Item Price
		self.uploads = []
		self.on_upload = lambda table, names: None
		self.supabase = MagicMock()
		self.supabase.table.side_effect = self.table
		self.translate = MagicMock()
		self.enqueue = MagicMock()
		for mocked in (
			patch.object(sync.frappe, "db", self.db),
			patch.object(sync.frappe, "defaults", MagicMock()),
			patch.object(sync.frappe, "get_all", side_effect=self.site.get_all),
			patch.object(sync.frappe, "get_doc", side_effect=self.site.get_doc),
			patch.object(sync.frappe, "get_traceback", return_value=""),
			patch.object(sync.frappe, "log_error"),
			patch.object(sync.frappe, "enqueue", self.enqueue),
			patch.object(sync, "init_supabase", return_value=self.supabase),
			patch.object(sync.translation, "sync_to_supabase", self.translate),
			patch.object(
				sync,
				"item_to_product",
				side_effect=lambda item, *a: {"name": item.name, "group": item.item_group_id},
			),
		):
			mocked.start()
			self.addCleanup(mocked.stop)

	def add_group(self, name, parent=None, synced=0):
		self.site.add(
			"Item Group",
			name,
			parent_item_group=parent,
			custom_is_synced=synced,
			custom_supabase_id=IDS.get(name),
		)

	def add_item(self, name, group="Snacks"):
		self.site.add(
			"Item", name, item_group=group, disabled=0, custom_business_profile="Shop", custom_is_synced=0
		)

	def add_translation(self, parenttype, parent):
		self.site.add("App Translations", parent, parenttype=parenttype, parent=parent, is_synced=0)

	def mark_groups_synced(self):
		for group in self.site.tables["Item Group"].values():
			group.custom_is_synced = 1

	def table(self, table):
		def upsert(data, **kwargs):
			names = [row["name"] for row in (data if isinstance(data, list) else [data])]
			self.on_upload(table, names)
			self.uploads.append((table, names))
			return MagicMock()

		return MagicMock(upsert=upsert)

	def uploaded(self, table):
		return [names for uploaded_table, names in self.uploads if uploaded_table == table]

	def translated(self):
		return sorted(call.kwargs["parent"] for call in self.translate.call_args_list)

	def sync_products(self, **kwargs):
		# Call past the whitelist/type-validation wrapper when there is one.
		return getattr(sync.sync_products, "__wrapped__", sync.sync_products)(**kwargs)

	def run_jobs(self):
		"""Queue a full product sync, run its jobs like one worker, and return their number."""
		sync.sync_products_queues()
		jobs = 0
		while self.enqueue.call_count > jobs:
			self.assertEqual(self.enqueue.call_count, jobs + 1)  # never more than one waiting job
			job = self.enqueue.call_args
			self.assertTrue(job.args[0].endswith(".sync.sync_product_batch"))
			self.assertEqual(job.kwargs["queue"], "sync")
			jobs += 1
			sync.sync_product_batch(after=job.kwargs["after"], failures=job.kwargs["failures"])
		return jobs

	def reject(self, *rejected, code="P0001"):
		"""Make Supabase reject every product upload that contains one of these items."""

		def on_upload(table, names):
			if table == "products" and set(names) & set(rejected):
				raise APIError({"message": "rejected", "code": code})

		self.on_upload = on_upload

	def unsynced(self):
		return [item.name for item in self.site.tables["Item"].values() if not item.custom_is_synced]

	def logged(self):
		return [call.kwargs["title"] for call in sync.frappe.log_error.call_args_list]

	def test_group_sync_queues_nothing_and_translates_only_pending_parents(self):
		self.add_translation("Item Group", "Food")
		sync.sync_item_groups()

		self.assertEqual(len(self.uploaded("item_groups")), len(PARENTS))
		self.enqueue.assert_not_called()
		self.translate.assert_called_once_with(parenttype="Item Group", parent="Food")

	def test_single_item_queues_nothing_and_translates_its_groups_and_item(self):
		self.add_item("A")
		self.add_item("B")
		self.add_translation("Item Group", "Root")
		self.add_translation("Item", "A")
		result = self.sync_products(name="A")

		self.enqueue.assert_not_called()
		self.assertEqual(self.uploaded("products"), [["A"]])
		self.assertEqual(self.translated(), ["A", "Root"])
		self.assertEqual(result, {"success": True, "synced_count": 1, "total_products": 1})

	def test_no_parents_makes_no_call(self):
		sync.sync_translations("Item", [])

		sync.frappe.get_all.assert_not_called()
		self.translate.assert_not_called()

	def test_rejected_translation_does_not_stop_the_others(self):
		for parent in ("Food", "Snacks"):
			self.add_translation("Item Group", parent)
		self.translate.side_effect = APIError({"message": "VALIDATION_ERROR", "code": "P0001"})
		self.add_item("A")
		self.sync_products(name="A")

		self.assertEqual(self.translated(), ["Food", "Snacks"])
		self.assertEqual(self.uploaded("products"), [["A"]])

	def test_unreachable_supabase_stops_translations_but_not_the_sync(self):
		for parent in ("Food", "Snacks"):
			self.add_translation("Item Group", parent)
		self.translate.side_effect = httpx.ConnectError("down")
		self.add_item("A")
		self.sync_products(name="A")

		self.assertEqual(self.translate.call_count, 1)
		self.assertEqual(self.uploaded("products"), [["A"]])

	def test_synced_groups_are_not_uploaded_again(self):
		self.mark_groups_synced()
		self.site.tables["Item Group"]["Drinks"].custom_is_synced = 0
		self.add_item("A", "Snacks")
		self.add_item("B", "Drinks")
		self.run_jobs()

		self.assertEqual(self.uploaded("item_groups"), [["Drinks"]])
		self.assertEqual(self.uploaded("products"), [["A", "B"]])

	def test_single_item_does_not_translate_unrelated_groups(self):
		self.mark_groups_synced()
		for parent in ("Snacks", "Drinks"):
			self.add_translation("Item Group", parent)
		self.add_item("A", "Snacks")
		self.add_item("B", "Drinks")
		self.sync_products(name="A")

		self.assertEqual(self.uploaded("products"), [["A"]])
		self.assertEqual(self.translated(), ["Snacks"])

	def test_full_sync_only_queues_the_first_job(self):
		self.add_item("A")
		result = self.sync_products()

		self.assertEqual(result, {"success": True, "message": "Product sync queued."})
		self.assertEqual(self.enqueue.call_count, 1)
		self.assertEqual(self.uploads, [])

	def test_products_are_split_into_jobs_of_100(self):
		names = [f"ITEM-{number:03d}" for number in range(250)]
		for name in reversed(names):
			self.add_item(name)
		self.run_jobs()

		uploaded = self.uploaded("products")
		self.assertEqual([len(batch) for batch in uploaded], [100, 100, 50])
		self.assertEqual(sorted(sum(uploaded, [])), names)
		self.assertEqual(self.unsynced(), [])

	def test_last_job_queues_nothing(self):
		self.add_item("A")
		sync.sync_product_batch(after="A")

		self.enqueue.assert_not_called()
		self.assertEqual(self.uploads, [])

	@patch.object(sync, "PRODUCTS_PER_JOB", 1)
	def test_job_uploads_only_the_groups_of_its_products(self):
		self.add_item("A", "Food")
		self.add_item("B", "Drinks")
		self.run_jobs()

		self.assertEqual(
			self.uploads,
			[
				("item_groups", ["Root"]),
				("item_groups", ["Food"]),
				("products", ["A"]),
				("item_groups", ["Drinks"]),
				("products", ["B"]),
			],
		)

	@patch.object(sync, "PRODUCTS_PER_JOB", 1)
	def test_item_disabled_after_the_start_is_not_uploaded(self):
		self.add_item("A")
		self.add_item("B")

		def disable_b(table, names):
			if names == ["A"]:
				self.site.tables["Item"]["B"].disabled = 1

		self.on_upload = disable_b
		self.run_jobs()

		self.assertEqual(self.uploaded("products"), [["A"]])

	@patch.object(sync, "PRODUCTS_PER_JOB", 1)
	def test_failed_batch_is_skipped_and_synced_by_the_next_sync(self):
		for name in ("A", "B", "C"):
			self.add_item(name)
		self.reject("B")
		self.run_jobs()

		self.assertEqual(self.uploaded("products"), [["A"], ["C"]])
		self.assertEqual(self.unsynced(), ["B"])
		self.assertEqual(self.logged(), ["Supabase Product API Error", "Product Sync Batch Failed"])

		self.reject()
		self.enqueue.reset_mock()
		self.run_jobs()
		self.assertEqual(self.unsynced(), [])

	def test_rejected_item_does_not_block_its_batch(self):
		for name in ("A", "B", "C"):
			self.add_item(name)
		self.reject("B", code="23514")
		sync.sync_product_batch(failures=2)

		self.assertEqual(self.uploaded("products"), [["A"], ["C"]])
		self.assertEqual(self.unsynced(), ["B"])
		self.assertEqual(self.enqueue.call_args.kwargs["after"], "C")
		self.assertEqual(self.enqueue.call_args.kwargs["failures"], 0)
		# The batch, then B alone.
		self.assertEqual(self.logged(), ["Supabase Product API Error"] * 2)

	def test_batch_with_only_rejected_items_counts_as_one_failure(self):
		for name in ("A", "B"):
			self.add_item(name)
		self.reject("A", "B", code="23514")
		sync.sync_product_batch()

		self.assertEqual(self.unsynced(), ["A", "B"])
		self.assertEqual(self.enqueue.call_args.kwargs["failures"], 1)
		self.assertEqual(self.logged()[-1], "Product Sync Batch Failed")

	def test_login_error_is_not_retried_for_each_item(self):
		for name in ("A", "B"):
			self.add_item(name)
		self.reject("A", "B", code="PGRST301")
		with patch.object(sync, "_sync_items", wraps=sync._sync_items) as sync_items:
			sync.sync_product_batch()

		sync_items.assert_called_once_with(["A", "B"])
		self.assertEqual(self.enqueue.call_args.kwargs["failures"], 1)

	def test_detailed_error_log_is_committed_before_the_rollback(self):
		self.add_item("A")
		self.reject("A")
		calls = MagicMock()
		calls.attach_mock(self.db.commit, "commit")
		calls.attach_mock(self.db.rollback, "rollback")
		calls.attach_mock(sync.frappe.log_error, "log_error")
		sync.sync_product_batch()

		names = [call[0] for call in calls.mock_calls]
		self.assertEqual(names[-6:], ["rollback", "log_error", "commit"] * 2)

	def test_lock_timeout_queues_the_next_job_once(self):
		self.add_item("A")
		with patch.object(sync, "_sync_items", side_effect=sync.frappe.QueryTimeoutError):
			sync.sync_product_batch()  # raising would make Frappe run the job again

		self.assertEqual(self.enqueue.call_count, 1)
		self.assertEqual(self.enqueue.call_args.kwargs["after"], "A")
		self.assertEqual(self.enqueue.call_args.kwargs["failures"], 1)

	@patch.object(sync, "PRODUCTS_PER_JOB", 1)
	def test_three_failed_jobs_in_a_row_stop_the_sync(self):
		for name in "ABCDE":
			self.add_item(name)
		self.reject(*"ABCDE")

		self.assertEqual(self.run_jobs(), 3)
		self.assertEqual(self.logged()[-1], "Product Sync Stopped")

	@patch.object(sync, "PRODUCTS_PER_JOB", 1)
	def test_a_successful_job_resets_the_failure_count(self):
		for name in "ABCDEF":
			self.add_item(name)
		self.reject(*"ABDE")
		self.run_jobs()

		self.assertEqual(self.uploaded("products"), [["C"], ["F"]])
		self.assertNotIn("Product Sync Stopped", self.logged())

	def test_only_the_item_group_sync_has_a_longer_timeout(self):
		sync.sync_item_groups_queues()
		sync.sync_products_queues()

		timeouts = [call.kwargs.get("timeout") for call in self.enqueue.call_args_list]
		self.assertEqual(timeouts, [4 * 60 * 60, None])
