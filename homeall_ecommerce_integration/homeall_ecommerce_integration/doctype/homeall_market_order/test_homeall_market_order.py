# Copyright (c) 2026, Tes Pheakdey and Contributors
# See license.txt

"""These tests never reach Supabase or the site database: HTTP requests go to a fake transport."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe
import httpx
from postgrest import SyncPostgrestClient

from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.homeall_market_order import (
	homeall_market_order as market_order,
)
from homeall_ecommerce_integration.overrides.workflow import VirtualDocTypeWorkflowMixin
from homeall_ecommerce_integration.patches.v1_1 import create_market_order_workflow as workflow_patch
from homeall_ecommerce_integration.patches.v1_1 import remove_late_cancel_transition as late_cancel_patch

ORDER_ID = "148398ff-24fd-446c-8372-cf08a5339c2f"
OTHER_ID = "83272585-132b-4878-ab0d-f7a8c9c2030d"
MarketOrder = market_order.HomeallMarketOrder


def make_order(order_id=ORDER_ID, **values):
	return {
		"id": order_id,
		"status": "pending",
		"currency": "USD",
		"total_amount": 12.5,
		"created_at": "2026-10-05T20:08:18.123456+00:00",
		"updated_at": "2026-10-06T01:00:00+00:00",
		**values,
	}


def raise_error(message, exc=frappe.ValidationError, **kwargs):
	raise exc(message)


class MarketOrderTestCase(TestCase):
	def setUp(self):
		self.requests = []
		self.responses = []
		self.total = 0
		client = SyncPostgrestClient(
			"https://supabase.invalid",
			http_client=httpx.Client(
				base_url="https://supabase.invalid", transport=httpx.MockTransport(self.respond)
			),
		)
		client.table = client.from_
		for mock in (
			patch.object(market_order, "init_supabase", return_value=client),
			patch.object(market_order, "get_system_timezone", return_value="Asia/Phnom_Penh"),
			patch.object(market_order, "_", side_effect=lambda text: text),
			patch.object(market_order.frappe, "throw", side_effect=raise_error),
			patch.object(market_order.frappe, "log_error"),
		):
			mock.start()
			self.addCleanup(mock.stop)

	def respond(self, request):
		self.requests.append(request)
		response = self.responses.pop(0) if self.responses else []
		if isinstance(response, httpx.Response):
			return response
		return httpx.Response(200, json=response, headers={"content-range": f"0-0/{self.total}"})

	def params(self, index=-1):
		return self.requests[index].url.params

	def filter_params(self, *condition):
		MarketOrder.get_list(filters=[[market_order.DOCTYPE, *condition]])
		return self.params()


class TestMarketOrderList(MarketOrderTestCase):
	def test_rows_use_local_time_and_standard_fields(self):
		self.responses = [[make_order()]]
		[doc] = MarketOrder.get_list(fields=["`tabHomeall Market Order`.`name`", "total_amount", "_user_tags"])

		self.assertEqual(doc.name, ORDER_ID)
		self.assertEqual(doc.creation, datetime(2026, 10, 6, 3, 8, 18, 123456))
		self.assertEqual(doc.modified, datetime(2026, 10, 6, 8, 0))
		self.assertEqual(doc.total_amount, 12.5)
		self.assertEqual((doc.owner, doc.modified_by), ("Supabase", "Supabase"))
		self.assertEqual(self.params()["select"], "created_at,currency,id,status,total_amount,updated_at")

	def test_as_list_and_pluck(self):
		self.responses = [[make_order()], [make_order()]]
		self.assertEqual(MarketOrder.get_list(fields=["status", "name"], as_list=True), [["pending", ORDER_ID]])
		self.assertEqual(MarketOrder.get_list(pluck="name"), [ORDER_ID])

	def test_paging_and_sorting_happen_in_supabase(self):
		MarketOrder.get_list(
			start=40, page_length=21, order_by="`tabHomeall Market Order`.`total_amount` asc"
		)
		params = self.params()
		self.assertEqual((params["offset"], params["limit"]), ("40", "21"))
		self.assertEqual(params["order"], "total_amount.asc.nullsfirst,id.asc.nullsfirst")

	def test_newest_orders_come_first_by_default(self):
		MarketOrder.get_list()
		self.assertEqual(self.params()["order"], "created_at.desc.nullslast,id.desc.nullslast")

	def test_large_pages_are_read_in_batches(self):
		with patch.object(market_order, "FETCH_BATCH_SIZE", 2):
			self.responses = [[make_order(), make_order()], [make_order()]]
			self.assertEqual(len(MarketOrder.get_list(page_length=5)), 3)
		self.assertEqual([self.params(i)["offset"] for i in (0, 1)], ["0", "2"])

	def test_unknown_columns_are_refused(self):
		for kwargs in (
			{"order_by": "request_items desc"},
			{"filters": {"_user_tags": ["like", "%x%"]}},
			{"filters": {"shipping_snapshot": "x"}},
			{"or_filters": {"status": "paid"}},
		):
			with self.subTest(kwargs), self.assertRaises(frappe.ValidationError):
				MarketOrder.get_list(**kwargs)
		self.assertEqual(self.requests, [])

	def test_failed_request_is_logged_without_exposing_details(self):
		self.responses = [httpx.Response(500, json={"message": "secret detail", "code": "XX000"})]
		with self.assertRaises(frappe.ValidationError) as error:
			MarketOrder.get_list()
		self.assertNotIn("secret detail", str(error.exception))
		market_order.frappe.log_error.assert_called_once()


class TestMarketOrderFilters(MarketOrderTestCase):
	def test_text_and_number_filters(self):
		for condition, column, expected in (
			(("status", "=", "pending"), "status", 'in.("pending")'),
			(("status", "in", ["pending", "accepted"]), "status", 'in.("pending","accepted")'),
			(("status", "!=", "pending"), "or", '(status.not.in.("pending"),status.is.null)'),
			(("erp_customer", "like", "%shop%"), "erp_customer", "ilike.%shop%"),
			(("erp_customer", "not like", "%a,b%"), "or", '(erp_customer.not.ilike."%a,b%",erp_customer.is.null)'),
			(("erp_customer", "=", 'A "B", C'), "erp_customer", 'in.("A \\"B\\", C")'),
			(("note", "is", "set"), "note", "neq."),
			(("note", "is", "not set"), "or", '(note.is.null,note.eq."")'),
			(("payment_expires_at", "is", "set"), "payment_expires_at", "not.is.null"),
			(("total_amount", ">=", "10"), "total_amount", "gte.10.0"),
		):
			with self.subTest(condition):
				self.assertEqual(self.filter_params(*condition)[column], expected)

	def test_dates_are_converted_from_system_time_to_utc(self):
		for condition, expected in (
			(
				("created_at", "between", ["2026-10-01", "2026-10-02"]),
				["gte.2026-09-30T17:00:00+00:00", "lt.2026-10-02T17:00:00+00:00"],
			),
			(
				("creation", "=", "2026-10-01"),
				["gte.2026-09-30T17:00:00+00:00", "lt.2026-10-01T17:00:00+00:00"],
			),
			(("modified", ">", "2026-10-01 08:30:00"), ["gt.2026-10-01T01:30:00+00:00"]),
		):
			with self.subTest(condition):
				column = {"creation": "created_at", "modified": "updated_at"}.get(condition[0], condition[0])
				self.assertEqual(self.filter_params(*condition).get_list(column), expected)

	def test_timespan_includes_its_last_day(self):
		span = (datetime(2026, 10, 1).date(), datetime(2026, 10, 7).date())
		with patch.object(market_order, "get_timespan_date_range", return_value=span):
			params = self.filter_params("created_at", "timespan", "last week")
		self.assertEqual(
			params.get_list("created_at"), ["gte.2026-09-30T17:00:00+00:00", "lt.2026-10-07T17:00:00+00:00"]
		)

	def test_malformed_uuid_matches_nothing(self):
		self.assertEqual(self.filter_params("user_id", "=", "abc")["user_id"], "in.()")

	def test_unsupported_operator_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self.filter_params("user_id", "like", "%abc%")

	def test_partial_id_search_keeps_other_filters_and_paging(self):
		self.responses = [[{"id": OTHER_ID}, {"id": ORDER_ID}], [make_order()]]
		rows = MarketOrder.get_list(filters={"name": ["like", "%398FF-24%"], "status": "pending"})
		self.assertEqual([row.name for row in rows], [ORDER_ID])
		self.assertEqual(self.params(0)["status"], 'in.("pending")')
		self.assertEqual(self.params(1)["id"], f"in.({ORDER_ID})")

		self.responses = [[{"id": OTHER_ID}, {"id": ORDER_ID}], [make_order()]]
		rows = MarketOrder.get_list(filters={"name": ["like", "%-%"]}, start=1, page_length=1)
		self.assertEqual([row.name for row in rows], [ORDER_ID])


	def test_workflow_state_filters_by_status(self):
		states = market_order.WORKFLOW_STATES
		params = self.filter_params("workflow_state", "=", states["pending"])
		self.assertEqual(params["status"], 'in.("pending")')
		params = self.filter_params("workflow_state", "in", [states["accepted"], states["rejected"]])
		self.assertEqual(params["status"], 'in.("accepted","rejected")')


class TestMarketOrderCount(MarketOrderTestCase):
	def test_count_uses_the_list_filters(self):
		self.total = 474
		filters = '[["Homeall Market Order", "status", "=", "pending"]]'
		self.assertEqual(MarketOrder.get_count(filters=filters), 474)
		self.assertEqual(self.params()["status"], 'in.("pending")')
		self.assertIn("count=exact", self.requests[-1].headers["prefer"])

	def test_count_of_partial_id_search(self):
		self.responses = [[{"id": OTHER_ID}, {"id": ORDER_ID}]]
		self.assertEqual(MarketOrder.get_count(filters={"name": ["like", "148398%"]}), 1)


class TestMarketOrderForm(MarketOrderTestCase):
	def make_doc(self, name=ORDER_ID):
		doc = MarketOrder.__new__(MarketOrder)
		doc.__dict__["name"] = name
		return doc

	def test_form_loads_order_with_stored_items(self):
		items = [
			{"id": "b", "created_at": "2026-10-05T20:08:19+00:00", "line_total": 0, "line_type": "free"},
			{"id": "a", "created_at": "2026-10-05T20:08:18+00:00", "line_total": 12.5, "order_id": ORDER_ID},
		]
		self.responses = [
			[make_order(items=items, delivery_address_snapshot={"city": "ភ្នំពេញ"}, request_items={"x": 1})]
		]
		with patch.object(MarketOrder, "init_from_dict") as init:
			self.make_doc().load_from_db()

		order = init.call_args.args[0]
		self.assertEqual(order.name, ORDER_ID)
		self.assertEqual(frappe.parse_json(order.delivery_address_snapshot), {"city": "ភ្នំពេញ"})
		self.assertNotIn("request_items", order)
		self.assertEqual(
			[(row["idx"], row["name"], row["line_total"]) for row in order["items"]],
			[(1, "a", 12.5), (2, "b", 0)],
		)
		self.assertEqual(self.params()["id"], f"eq.{ORDER_ID}")

	def test_missing_order_and_malformed_id(self):
		for name in (ORDER_ID, "not-a-uuid"):
			with self.subTest(name), self.assertRaises(frappe.DoesNotExistError):
				self.make_doc(name).load_from_db()
		self.assertEqual(len(self.requests), 1)  # the malformed ID is never sent

	def test_orders_cannot_be_written(self):
		for method in ("db_insert", "delete"):
			with self.subTest(method), self.assertRaises(frappe.PermissionError):
				getattr(self.make_doc(), method)()
		self.assertEqual(self.requests, [])


class TestMarketOrderWorkflow(MarketOrderTestCase):
	def save(self, before, after, workflow="Workflow", **values):
		states = market_order.WORKFLOW_STATES
		doc = MarketOrder.__new__(MarketOrder)
		doc.__dict__.update(
			doctype=market_order.DOCTYPE,
			name=ORDER_ID,
			workflow_state=states.get(after, after),
			_doc_before_save=SimpleNamespace(workflow_state=states[before]) if before else None,
			**values,
		)
		with (
			patch.object(market_order, "get_workflow_name", return_value=workflow),
			patch.object(market_order.orders, "update_order_status") as update,
			patch.object(MarketOrder, "load_from_db") as reload,
		):
			try:
				doc.db_update()
			finally:
				self.update, self.reload = update, reload

	def test_workflow_action_changes_the_supabase_status(self):
		self.save("pending", "accepted", status_reason="Paid by phone")
		self.update.assert_called_once_with(ORDER_ID, "accepted", "Paid by phone")
		self.reload.assert_called_once_with()

	def test_other_saves_are_refused(self):
		for kwargs in (
			{"before": "pending", "after": "pending", "status": "completed"},
			{"before": "pending", "after": "Unknown"},
			{"before": None, "after": "accepted"},
			{"before": "pending", "after": "accepted", "workflow": None},
		):
			with self.subTest(kwargs):
				with self.assertRaises(frappe.PermissionError):
					self.save(**kwargs)
				self.update.assert_not_called()

	def test_rows_show_the_state_of_their_status(self):
		self.responses = [[make_order(status="rejected"), make_order(status="new_status")]]
		rows = MarketOrder.get_list(fields=["workflow_state"])
		self.assertEqual(
			[row.workflow_state for row in rows], [market_order.WORKFLOW_STATES["rejected"], "new_status"]
		)

	def test_states_match_the_statuses_and_the_form_labels(self):
		self.assertEqual(set(market_order.WORKFLOW_STATES), market_order.orders.ORDER_STATUSES)
		self.assertEqual(len(market_order.STATUS_BY_STATE), 8)
		script = Path(market_order.__file__).with_name("homeall_market_order_status.js").read_text()
		for status, label in market_order.WORKFLOW_STATES.items():
			self.assertIn(f'{status}: "{label}"', script)

	def test_workflow_moves_step_by_step(self):
		workflow = workflow_patch.get_workflow()
		status = market_order.STATUS_BY_STATE
		steps = [(status[t["state"]], status[t["next_state"]]) for t in workflow["transitions"]]
		self.assertEqual(
			steps,
			[
				("pending", "accepted"),
				("pending", "rejected"),
				("pending", "cancelled"),
				("accepted", "processing"),
				("accepted", "cancelled"),
				("processing", "out_for_delivery"),
				("processing", "cancelled"),
				("out_for_delivery", "delivered"),
				("out_for_delivery", "cancelled"),
				("delivered", "completed"),
			],
		)
		self.assertEqual({t["allowed"] for t in workflow["transitions"]}, {"Sales User"})
		self.assertEqual({s["doc_status"] for s in workflow["states"]}, {"0"})

	def test_patch_removes_only_the_late_cancel(self):
		states = market_order.WORKFLOW_STATES
		late_cancel = (states["out_for_delivery"], states["cancelled"])
		rows = [frappe._dict(row) for row in workflow_patch.get_workflow()["transitions"]]
		workflow = MagicMock(transitions=rows)
		workflow.set.side_effect = lambda field, value: setattr(workflow, field, value)
		with (
			patch.object(late_cancel_patch.frappe, "db", MagicMock(), create=True) as db,
			patch.object(late_cancel_patch.frappe, "get_doc", return_value=workflow) as get_doc,
		):
			late_cancel_patch.execute()
			late_cancel_patch.execute()  # a second run changes nothing
			workflow.save.assert_called_once_with(ignore_permissions=True)
			self.assertEqual(
				workflow.transitions, [row for row in rows if (row.state, row.next_state) != late_cancel]
			)
			self.assertEqual(len(workflow.transitions), len(rows) - 1)

			get_doc.reset_mock()
			db.exists.return_value = None
			late_cancel_patch.execute()
			get_doc.assert_not_called()

	def test_only_virtual_doctypes_skip_the_table_update(self):
		module = "homeall_ecommerce_integration.overrides.workflow.is_virtual_doctype"

		class BaseWorkflow:
			document_type = market_order.DOCTYPE
			updated = False

			def update_default_workflow_status(self):
				self.updated = True

		class Workflow(VirtualDocTypeWorkflowMixin, BaseWorkflow):
			pass

		for virtual in (True, False):
			with self.subTest(virtual=virtual), patch(module, return_value=virtual):
				workflow = Workflow()
				workflow.update_default_workflow_status()
				self.assertEqual(workflow.updated, not virtual)
