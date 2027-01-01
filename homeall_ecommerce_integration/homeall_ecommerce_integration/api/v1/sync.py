import frappe
import httpx
import json
from frappe import _
from frappe.utils import get_datetime
import uuid
from homeall_ecommerce_integration.controller import is_valid_uuid,slugify
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import fn_sync_to_supabase as sync
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import app_promotion_sync as app_promotion
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import sync_item_price as item_price
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1 import sync_app_translation as translation
from postgrest.exceptions import APIError

init_supabase = sync.init_supabase

# The first sync of all item groups takes longer than the queue's 25 minute timeout.
ITEM_GROUPS_TIMEOUT = 60 * 60

# Products are synced in small jobs; each job queues the next one.
PRODUCTS_PER_JOB = 100
MAX_FAILED_PRODUCT_JOBS = 3  # in a row
# Postgres error classes caused by the data of a row, not by the connection or login:
# 22 data exception, 23 constraint violation, P0 raised by a trigger.
REJECTED_DATA_CODES = ("22", "23", "P0")
PRODUCT_FILTERS = {
    "disabled": 0,
    "custom_business_profile": [">", "00000000-0000-0000-0000-000000000000"],
}


def sync_translations(parenttype, parents):
    """Sync unsynced translations of these parents in the current job.

    One queued job per parent overflows the queue. Call after commit:
    sync_to_supabase commits, and rolls back on failure. Failed rows stay unsynced.
    """
    if not parents:
        return

    pending = set(frappe.get_all(
        "App Translations",
        filters={"parenttype": parenttype, "parent": ["in", list(parents)], "is_synced": 0},
        pluck="parent",
    ))
    for parent in pending:
        try:
            translation.sync_to_supabase(parenttype=parenttype, parent=parent)
        except APIError:
            continue  # already logged; do not block the other parents
        except httpx.HTTPError:
            return  # already logged; Supabase is unreachable

@frappe.whitelist(methods=["POST"])
def sync_data():
    frappe.only_for("System Manager") 
    return sync_products()

## sync price list
def sync_price_list(name: str = None, batch_size: int = 100): 
    return sync.sync_to_supabase(
        doctype="Price List",
        table_name="price_lists",
        prepare_data=prepare_price_list_data,
        name=name,
        batch_size=batch_size,
        sync_field="custom_is_synced",
        uuid_field="custom_supabase_id"
    )
    
def sync_price_list_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_price_list", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_price_list", # specify a job name
        # enqueue_after_commit=True,
    )  

def delete_price_list(doc, method=None):
    """Delete the list and its prices in Supabase. An error here also cancels the ERPNext delete."""
    supabase_id = doc.get("custom_supabase_id")
    if not is_valid_uuid(supabase_id):
        return

    # The row in ERPNext is already deleted here, so a match is another list.
    other = frappe.db.get_value("Price List", {"custom_supabase_id": supabase_id}, "name")
    if other:
        frappe.throw(
            _("Price List {0} was not deleted because Price List {1} uses the same Supabase ID.").format(
                doc.name, other
            )
        )

    try:
        supabase = init_supabase()
        # Prices first: ERPNext has no Item Price left for this list, so a retry after a failure is safe.
        supabase.table("product_prices").delete().eq("price_list_id", supabase_id).execute()
        supabase.table("price_lists").delete().eq("id", supabase_id).execute()
    except Exception:
        frappe.log_error(
            title="Supabase Price List Delete Error",
            message=f"Price List: {doc.name}\n\n{frappe.get_traceback()}",
            defer_insert=True,
        )
        frappe.throw(
            _(
                "Price List {0} was not deleted because it could not be removed from Supabase. "
                "It may still be in use there, or Supabase may be unavailable."
            ).format(doc.name)
        )


def block_price_list_merge(doc, method=None, old=None, new=None, merge=False):
    """A merge deletes the old list, and its moved prices would be missing in Supabase."""
    if merge and is_valid_uuid(doc.get("custom_supabase_id")):
        frappe.throw(
            _("Price List {0} cannot be merged because it is linked to Supabase.").format(doc.name)
        )
## end sync price list

## sync item price
def sync_item_prices(name: str = None, batch_size: int = 100):
     return item_price.sync_to_supabase(
        name=name,
        batch_size=batch_size
    ) 

def sync_item_prices_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_item_prices", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_item_prices", # specify a job name
        # enqueue_after_commit=True,
    )  
## en
## end sync item price

## sync app user type
def sync_app_user_types(name: str = None, batch_size: int = 100):     
    return sync.sync_to_supabase(
        doctype="App User Type",
        table_name="user_types",
        prepare_data=prepare_app_user_type_data,
        name=name,
        batch_size=batch_size,
        sync_field="is_synced"
    ) 
    

def sync_app_user_types_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_app_user_types", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_app_user_types", # specify a job name
        # enqueue_after_commit=True,
    )
##end sync app user type

#sync business type
def sync_business_types():
    business_types = frappe.get_all("Business Type", 
                                filters={
                                    "is_synced": 0 
                                }, 
                                fields=["*"])
    if business_types:    
        data_list = []        
        item_supabase_ids = []
        sup = init_supabase()  
            
        for bt in business_types:
            data = prepare_business_type_data(bt)  
            data_list.append(data)
            item_supabase_ids.append({ "name": bt.name}) 
            
        if data_list:
            try:
                response = (
                    sup
                    .table("business_types")
                    .upsert(
                        data_list, 
                        on_conflict="id"
                    ).execute()
                )       
            
                if response.data:
                    # Update Frappe only after successful Supabase upsert
                    for item_data in item_supabase_ids:
                        frappe.db.set_value(
                            "Business Type",
                            item_data["name"],
                            {
                                "is_synced": 1,
                            },
                            update_modified=False
                        )

                    frappe.db.commit()
                else:
                    frappe.log_error(
                        title="Supabase Bulk Sync Error",
                        message=f"Supabase returned no data: {response}"
                    )
            except Exception:
                frappe.log_error(
                    title="Supabase Bulk Sync Error",
                    message=frappe.get_traceback()
                )
                raise

def sync_business_types_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_business_types", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_business_types", # specify a job name
        # enqueue_after_commit=True,
    )   
    
# sync business profile
def sync_business_profiles():
    sync_business_types()
        
    business_profiles = frappe.get_all("Business Profile", 
                                filters={
                                    "is_synced": 0 
                                }, 
                                fields=["*"])
    if business_profiles:    
        data_list = []        
        item_supabase_ids = []
        sup = init_supabase()          
        for bp in business_profiles:
            data = prepare_business_profile_data(bp)
            data_list.append(data)
            item_supabase_ids.append({ "name": bp.name})     
            
        if data_list:
            try:
                response = (
                    sup
                    .table("business_profiles")
                    .upsert(
                        data_list, 
                        on_conflict="id"
                    ).execute()
                )       
            
                if response.data:
                    # Update Frappe only after successful Supabase upsert
                    for item_data in item_supabase_ids:
                        frappe.db.set_value(
                            "Business Profile",
                            item_data["name"],
                            {
                                "is_synced": 1,
                            },
                            update_modified=False
                        )

                    frappe.db.commit()
                else:
                    frappe.log_error(
                        title="Supabase Bulk Sync Error",
                        message=f"Supabase returned no data: {response}"
                    )
            except Exception:
                frappe.log_error(
                    title="Supabase Bulk Sync Error",
                    message=frappe.get_traceback()
                )
                raise         

def sync_business_profiles_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_business_profiles", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_business_profiles", # specify a job name
        # enqueue_after_commit=True,
    )   

# sync brand
def sync_brands():
    brands = frappe.get_all("Brand", 
                            filters={
                                "custom_is_synced": 0 
                            }, 
                            fields=["*"]) 
            
    if brands:    
        data_list = []        
        item_supabase_ids = []
        sup = init_supabase()  
                    
        for brand in brands:
            supabase_id = str(uuid.uuid4())
            if is_valid_uuid(brand.get("custom_supabase_id")):
                supabase_id = brand.get("custom_supabase_id")
                
            data = prepare_brand_data(brand,supabase_id)  
            data_list.append(data)
            item_supabase_ids.append({
                "name": brand.name,
                "name_kh":brand.custom_brand_name_km or brand.name,
                "name_zh":brand.custom_brand_name_zh or brand.name,
                "supabase_id": supabase_id
            })
        # return data_list
            
        if data_list:
            try:
                response = (
                    sup
                    .table("brands")
                    .upsert(
                        data_list, 
                        on_conflict="id"
                    ).execute()
                )       
            
                if response.data:
                    # Update Frappe only after successful Supabase upsert
                    for item_data in item_supabase_ids:
                        frappe.db.set_value(
                            "Brand",
                            item_data["name"],
                            {
                                "custom_is_synced": 1,
                                "custom_supabase_id": item_data["supabase_id"]
                            },
                            update_modified=False
                        )

                    frappe.db.commit()
                    
                else:
                    frappe.log_error(
                        title="Supabase Bulk Sync Error",
                        message=f"Supabase returned no data: {response}"
                    )
                    
            except Exception:
                frappe.log_error(
                    title="Supabase Bulk Sync Error",
                    message=frappe.get_traceback()
                )
                raise

def sync_brands_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_brands", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_brands", # specify a job name
        # enqueue_after_commit=True,
    )   
    
# sync product group
def sync_item_groups():
    item_groups = frappe.get_all(
        "Item Group",
        filters={"custom_is_synced": 0},
        fields=["name"]
    )

    synced = {}
    for row in item_groups:
        try:
            upsert_item_group(row.name, synced=synced)
        except Exception:
            frappe.log_error(
                title="Item Group Sync Error",
                message=frappe.get_traceback()
            )

    # Keep the logs above: a failed translation sync rolls back.
    frappe.db.commit()
    sync_translations("Item Group", synced)
        
def sync_item_groups_queues(): 
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_item_groups", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_item_groups", # specify a job name
        timeout=ITEM_GROUPS_TIMEOUT,
        # enqueue_after_commit=True,
    )       

# sync products
@frappe.whitelist(methods=["POST"])
def sync_products(name: str = None, batch_size: int = 100):
    """Sync one product now, or queue the sync of all unsynced products.

    ``batch_size`` is unused; it is kept for existing callers.
    """
    if name:
        return _sync_items([name])

    sync_products_queues()
    return {"success": True, "message": "Product sync queued."}


def sync_products_queues():
    _queue_product_batch()


def _queue_product_batch(after="", failures=0):
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_product_batch", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name="sync_product", # specify a job name
        after=after,
        failures=failures,
    )


def sync_product_batch(after="", failures=0):

    
    filters = {**PRODUCT_FILTERS, "custom_is_synced": 0}
    if after:
        filters["name"] = [">", after]

    names = frappe.get_all(
        "Item",
        filters=filters,
        pluck="name",
        order_by="name asc",
        limit=PRODUCTS_PER_JOB,
    )
    if not names:
        return

    try:
        _sync_items_or_each(names)
        failures = 0
    except Exception:
        # Do not raise: Frappe retries a job after a lock error, and every retry would
        # queue the next job again.
        failures += 1
        frappe.db.rollback()
        frappe.log_error(
            title="Product Sync Batch Failed",
            message=(
                f"Items {names[0]} to {names[-1]} ({len(names)}) were skipped. "
                f"The next sync tries them again.\n\n{frappe.get_traceback()}"
            ),
        )
        frappe.db.commit()

    if failures >= MAX_FAILED_PRODUCT_JOBS:
        frappe.log_error(
            title="Product Sync Stopped",
            message=f"{failures} jobs failed in a row. Last item: {names[-1]}",
        )
        return

    _queue_product_batch(after=names[-1], failures=failures)


def _sync_items_or_each(names):
    """Sync these items together, or one by one when Supabase rejects their data.

    Supabase rejects the whole upload for one bad product. Rejected items are logged
    and stay unsynced. Raises when no item was synced.
    """
    try:
        return _sync_items(names)
    except APIError as e:
        if len(names) == 1 or not _is_rejected_data(e):
            raise
        frappe.db.rollback()
        batch_error = e

    synced_count = 0
    for name in names:
        try:
            synced_count += _sync_items([name])["synced_count"]
        except APIError as e:
            if not _is_rejected_data(e):
                raise
            frappe.db.rollback()  # already logged

    if not synced_count:
        raise batch_error


def _is_rejected_data(error):
    return str(getattr(error, "code", None) or "").startswith(REJECTED_DATA_CODES)


def _sync_items(names):
    """Sync these items, their Item Groups and their translations to Supabase."""
    currency = frappe.defaults.get_global_default("currency")
    items = frappe.get_all(
        "Item",
        filters={**PRODUCT_FILTERS, "name": ["in", names]},
        fields=["name", "item_group", "stock_uom", "custom_supabase_id"],
    )
    if not items:
        return {
            "success": True,
            "synced_count": 0,
            "message": "No products to synchronize.",
        }

    sup = init_supabase()   
    
    # Collect Item Groups referenced by products.
    item_group_names = list({
        row.item_group
        for row in items
        if row.item_group
    })
    # Groups already in Supabase; upsert_item_group() returns these without a request.
    item_group_map = {
        row.name: row.custom_supabase_id
        for row in frappe.get_all(
            "Item Group",
            filters={"custom_is_synced": 1},
            fields=["name", "custom_supabase_id"],
        )
        if is_valid_uuid(row.custom_supabase_id)
    }
    already_synced = set(item_group_map)

    # --------------------------------------------------
    # 1. Synchronize Item Groups first
    # --------------------------------------------------
    unsynced_groups = [group for group in item_group_names if group not in already_synced]
    if unsynced_groups:
        item_groups = frappe.get_all(
            "Item Group",
            filters={"name": ["in", unsynced_groups]},
            fields=["*"],
        )
        # Include parent groups recursively through upsert_item_group().
        for group in item_groups:
            upsert_item_group(group, synced=item_group_map)

    # Only groups of these items and groups uploaded now: the Item form syncs one item
    # in the web request, which must not upload every pending translation.
    sync_translations(
        "Item Group",
        set(item_group_names) | (item_group_map.keys() - already_synced),
    )

    # --------------------------------------------------
    # 2. Prepare and upload products
    # --------------------------------------------------
    batch_data = []
    batch_items = []

    for item in items:
        supabase_id = item.custom_supabase_id
        prices = frappe.db.sql(
            """
            SELECT MAX(price_list_rate) AS price_list_rate
            FROM `tabItem Price`
            WHERE item_code = %(item_code)s
            AND uom = %(uom)s
            AND price_list = %(price_list)s
            """,
            {
                "item_code": item.name,
                "uom": item.stock_uom,
                "price_list": "Standard Selling",
            },
            as_dict=True,
        )

         # Reuse an existing valid UUID or generate a new one.
        if not is_valid_uuid(supabase_id):
            supabase_id = str(uuid.uuid4())
        
        # Persist the ID before the remote request.
        # Get the maximum price, defaulting to 0 when NULL.
        standard_rate = (
            prices[0].price_list_rate or 0
            if prices
            else 0
        )
    
        frappe.db.set_value(
            "Item",
            item.name,
           {
                "custom_supabase_id":supabase_id,
                "standard_rate": standard_rate
           },
            update_modified=False,
        )
    
        # Resolve the Item Group's Supabase UUID.
        item_group_id = item_group_map.get(item.item_group)
    
        item_doc = frappe.get_doc("Item", item.name)
    
        # Provide the mapped ID expected by item_to_product().
        item_doc.item_group_id = item_group_id        
        product_data = item_to_product(
            item_doc,
            supabase_id,
            currency,
        )
    
        if not product_data:
            continue
    
        # Never send a group ID that has not been resolved.
        if product_data.get("item_group_id") and not item_group_id:
            frappe.throw(
                f"Unable to resolve Supabase Item Group ID "
                f"for Item {item.name}, "
                f"Item Group {item.item_group}"
            )
    
        batch_data.append(product_data)
        batch_items.append({
            "name": item.name,
            "supabase_id": supabase_id
        })

    # Persist UUID assignments before remote product upserts.
    frappe.db.commit()

    if not batch_data:
        return {
            "success": True,
            "synced_count": 0,
            "message": "No valid product data to synchronize.",
        }

    try:
        response = (
            sup
            .table("products")
            .upsert(
                batch_data, 
                on_conflict="id"
            ).execute()
        )   
        
        # Update Frappe only after successful upsert.
        for item_data in batch_items:
            frappe.db.set_value(
                "Item",
                item_data["name"],
                {
                    "custom_is_synced": 1,
                    "custom_supabase_id": item_data["supabase_id"],
                },
                update_modified=False,
            )

        frappe.db.commit()
        
    except APIError as e:
        frappe.db.rollback()

        error_details = {
            "message": str(e),
            "code": getattr(e, "code", None),
            "details": getattr(e, "details", None),
            "hint": getattr(e, "hint", None),
            "first_item": batch_items[0]["name"],
            "product_count": len(batch_items),
            "data": batch_data,
        }

        frappe.log_error(
            title="Supabase Product API Error",
            message=json.dumps(
                error_details,
                indent=2,
                default=str,
            ),
        )
        # Keep the log: the caller rolls back when this fails.
        frappe.db.commit()
        print(error_details)

        raise

    except Exception:
        frappe.db.rollback()

        frappe.log_error(
            title="Supabase Product Sync Error",
            message=(
                f"First item: {batch_items[0]['name']}\n"
                f"Product count: {len(batch_items)}\n\n"
                f"{frappe.get_traceback()}"
            ),
        )
        # Keep the log: the caller rolls back when this fails.
        frappe.db.commit()

        raise

    sync_translations("Item", [row["name"] for row in batch_items])

    return {
        "success": True,
        "synced_count": len(batch_items),
        "total_products": len(batch_data),
    }

# method to upsert item group
def upsert_item_group(group, visited=None, synced=None):
    """Upsert an Item Group and its parents to Supabase and return its Supabase ID.

    Commits after each group. ``synced`` maps group names to the Supabase IDs that need
    no upload, so shared parents are uploaded only once. Translations are not synced
    here; callers use sync_translations().
    """
    if visited is None:
        visited = set()
    if synced is None:
        synced = {}

    group_name = group if isinstance(group, str) else group.name
    if group_name in synced:
        return synced[group_name]

    # Accept either a document or a document name.
    if isinstance(group, str):
        group = frappe.get_doc("Item Group", group)

    # Prevent circular parent relationships.
    if group_name in visited:
        frappe.throw(
            f"Circular Item Group hierarchy detected at {group.name}"
        )

    visited.add(group.name)

    try:
        parent_supabase_id = None
        # Synchronize the parent before the child.
        parent_name = group.get("parent_item_group")
        if parent_name:
            parent_supabase_id = upsert_item_group(
                parent_name,
                visited,
                synced,
            )
            
            if not is_valid_uuid(parent_supabase_id):
                frappe.throw(
                    f"Failed to synchronize parent Item Group: "
                    f"{parent_name}"
                )
                
        # Reuse the existing UUID.
        supabase_id = group.get("custom_supabase_id")

        if not is_valid_uuid(supabase_id):
            supabase_id = str(uuid.uuid4())
        
        # Build the Supabase payload.
        group_data = prepare_item_group_data(
            group,
            supabase_id,
            parent_supabase_id,
        )
        
        sup = init_supabase()        
        # Upsert even if Frappe says the group is already synced; callers skip
        # groups by passing them in ``synced``.
        (
            sup.table("item_groups")
            .upsert(
                group_data,
                on_conflict="id",
            )
            .execute()
        )
        
        
        # Update Frappe only after a successful request.
        frappe.db.set_value(
            "Item Group",
            group_name,
            {
                "custom_is_synced": 1,
                "custom_supabase_id": supabase_id,
            },
            update_modified=False,
        )

        # Release the row lock before the next Supabase request. Every sync updates the
        # root group, so holding it makes other jobs fail with lock wait timeout (1205).
        frappe.db.commit()

        synced[group_name] = supabase_id
        group.custom_is_synced = 1
        group.custom_supabase_id = supabase_id

        return supabase_id
    
    except Exception:
        frappe.log_error(
            title="Supabase Item Group Sync Error",
            message=(
                f"Item Group: {group_name}\n\n"
                f"{frappe.get_traceback()}"
            ),
        )
        # Keep the log: the caller rolls back when this fails.
        frappe.db.commit()
        raise

    finally:
        visited.discard(group_name)


#product sync status when item is disabled or deleted 
@frappe.whitelist(methods=["POST"])
def sync_per_product(item_code: str, disabled: int = 0):
    if not item_code:
        frappe.throw("Item code is required.")
        
    item = frappe.get_doc("Item", item_code)
    if not item.custom_supabase_id:
        frappe.throw(
            f"Item {item_code} does not have a Supabase ID."
        )

    if not disabled:
        return sync_products(name=item_code)    
    
    
    try:
        sup = init_supabase()

        # Execute Supabase RPC
        response = (
            sup.rpc(
                "delete_product",
                {
                    "product_id": item.custom_supabase_id
                }
            )
            .execute()
        )

        # Supabase response data
        result = response.data

        # Check explicit failure returned by RPC
        if result is False or (
            isinstance(result, dict)
            and result.get("success") is False
        ):
            frappe.log_error(
                title="Supabase Product Unpublish Failed",
                message=(
                    f"Item Code: {item_code}\n"
                    f"Supabase ID: {item.custom_supabase_id}\n"
                    f"Response: {result}"
                )
            )

            return {
                "success": False,
                "message": f"Failed to unpublish product {item_code}.",
                "data": result
            }

        # Update Frappe only after successful RPC
        item.db_set("custom_is_synced", 1)
        return {
            "success": True,
            "message": f"Product {item_code} unpublished on Supabase.",
            "data": result
        }

    except APIError as e:
        # Supabase PostgREST API error
        error_code = getattr(e, "code", None)
        error_message = getattr(e, "message", str(e))
        error_details = getattr(e, "details", None)
        error_hint = getattr(e, "hint", None)

        frappe.log_error(
            title="Supabase RPC API Error",
            message=(
                f"Item Code: {item_code}\n"
                f"Supabase ID: {item.custom_supabase_id}\n"
                f"Error Code: {error_code}\n"
                f"Error Message: {error_message}\n"
                f"Details: {error_details}\n"
                f"Hint: {error_hint}\n\n"
                f"Traceback:\n{frappe.get_traceback()}"
            )
        )

        return {
            "success": False,
            "error_type": "SUPABASE_API_ERROR",
            "error_code": error_code,
            "message": error_message,
            "details": error_details,
            "hint": error_hint
        }

    except Exception:
        # Network, timeout, initialization, or unexpected error
        frappe.log_error(
            title="Supabase Product Unpublish Exception",
            message=(
                f"Item Code: {item_code}\n"
                f"Supabase ID: {item.custom_supabase_id}\n\n"
                f"{frappe.get_traceback()}"
            )
        )

        return {
            "success": False,
            "error_type": "INTERNAL_ERROR",
            "message": "Unable to unpublish product on Supabase."
        }

def sync_per_product_queues(item_code: str, disabled: int = 0):
    frappe.enqueue(
        "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.sync_per_product", # python function or a module path as string
        queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
        job_name=f"sync_per_product_{item_code}", # specify a job name
        item_code=item_code,
        disabled=disabled,
        # enqueue_after_commit=True,
    )
    
## Prepare Data for Supabase  
# prepare data of app user type
def prepare_price_list_data(record,supabase_id):
    data = {
        "id": supabase_id,
        "price_list_name": record.price_list_name
    }
    return data


# prepare data of app user type
def prepare_app_user_type_data(record):
    data = {
        "id": record.name,
        "name": record.title, 
        "is_active": not bool(record.disabled),
    }
    return data

# prepare data of business type
def prepare_business_type_data(record):
    data = {
        "id": record.name,
        "slug": slugify(record.business_type_name),
        "name": record.business_type_name, 
        "description": record.description or None,
        "sort_order": record.sort_order,
        "is_active": not bool(record.disabled),
    }
    return data
            
# prepare data of business profile
def prepare_business_profile_data(record):
    modified = get_datetime(record.modified)
    if record.photo:
        if record.photo.startswith("/files/") or record.photo.startswith("/private/files/"):
            record.photo = f"https://cloudsvr01.homeall.asia{record.photo}"
            
    data = {
        "id": record.name,
        "business_type_id": record.business_type,
        "erp_name": record.name,
        "name": record.business_name, 
        "phone": record.phone or None, 
        "email": record.email or None, 
        "address": record.address or None, 
        "description": record.description or None,
        "logo_url": record.photo or None,
        "sort_order": record.sort_order,
        "is_active": not bool(record.disabled),
        "erp_modified_at": modified.isoformat(),
        "is_new": bool(record.is_record_new),
        "is_publish": bool(record.is_publish),
        "is_feature": bool(record.is_feature),
    }
    return data

# prepare data of brand
def prepare_brand_data(record, supabase_id): 
    if record.image:
        if record.image.startswith("/files/") or record.image.startswith("/private/files/"):
            record.image = f"https://cloudsvr01.homeall.asia{record.image}"
            
    data = {
        "id": supabase_id,
        "name": record.name, 
        "description": record.description or "",
        "image_url": record.image or None,
        "sort_order": record.custom_sort_order,
        "is_feature": bool(record.custom_is_feature),
        "is_publish": bool(record.custom_is_publish),
        "show_in_dsku":bool(record.custom_show_in_dsku_)
    }
    return data           

# prepare data of item group
def prepare_item_group_data(item_group, supabase_id, parent_supabase_id):
    if item_group.image:
        if item_group.image.startswith("/files/") or item_group.image.startswith("/private/files/"):
            item_group.image = f"https://cloudsvr01.homeall.asia{item_group.image}"
            
    data = {
        "id": supabase_id,
        "parent_id": parent_supabase_id,
        "name": item_group.name,
        "image_url": item_group.image,
        "sort_order": item_group.custom_sort_order,
        "is_new": bool(item_group.custom_is_new),
        "is_active": bool(item_group.custom_is_active),
        "is_feature":bool(item_group.custom_is_feature),
        "background_color": item_group.custom_background_color,
        "rating":item_group.custom_rating or 0
    }
    return data

# prepare data of item to product
def item_to_product(item, supabase_id, currency):
    if not item.custom_business_profile:
        return None
    
    files = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Item",
            "attached_to_name": item.name,
        },
        fields=["file_name", "file_url", "is_private"],
    ) 
    
    photo_urls = []
    for f in files:
        if f.file_url:
            if f.file_url.startswith("/files/") or f.file_url.startswith("/private/files/") :
                f.file_url = f"https://cloudsvr01.homeall.asia{f.file_url}" 
                
            photo_urls.append(str(f.file_url))
        

    modified = get_datetime(item.modified)
    
    if item.image:
        if item.image.startswith("/files/") or item.image.startswith("/private/files/"):
            item.image = f"https://cloudsvr01.homeall.asia{item.image}"
    
    uom_to_dict = []
    uoms = [d for d in item.uoms if d.uom != item.stock_uom and d.custom_is_publish == 1 ]
    if uoms:
        # Supabase (private.valid_product_uoms) requires the base UOM in a non-empty list.
        uom_to_dict.append({
            "uom": item.stock_uom,
            "conversion_factor": 1,
            "allow_order": True
        })
        for u in uoms:
            uom_to_dict.append({
                "uom":u.uom,
                "conversion_factor":u.conversion_factor,
                "allow_order":bool(u.custom_allow_online_order) 
            })       
        
            
    data = {
        "id": str(supabase_id) if supabase_id else None,
        "item_group_id": str(item.item_group_id) if item.item_group_id else None,
        "erp_item_code": item.item_code,
        "name": item.custom_app_product_name or item.item_name ,
        "description":item.custom_product_description or item.description or None,
        "brand": item.brand or None,
        "price": item.standard_rate or 0,
        "uom": item.stock_uom or None,
        "uoms": uom_to_dict,
        "default_image_url": item.image or None,
        "is_active": not bool(item.disabled),
        "is_stock_item": bool(item.is_stock_item),
        "currency": currency, 
        "photos":photo_urls,
        "business_id": item.custom_business_profile,
        "erp_modified_at": modified.isoformat(),
        "is_new": bool(item.custom_is_new),
        "is_feature": bool(item.custom_is_feature),
        "is_publish": bool(item.custom_is_publish),
        "is_popular": bool(item.custom_is_popular),
        "min_order_quantity": item.custom_min_order_quantity or 1,
        "show_free_delivery_badge": item.custom_show_free_delivery_badge or 0,
        "show_cod_badge": item.custom_show_cod_badge or 0,
        "availability_status": item.custom_availability_status or "in_stock",
        "search_text":item.custom_search_text or f"{item.name} {item.item_name}",
        "rating":item.custom_rating or 0,
        "total_review": item.custom_total_review or 0,
        "is_verify": item.custom_is_verify or 0,
        "allow_promotion": item.custom_allow_promotion,
        "is_recommend": item.custom_allow_promotion,
        "is_package_only": item.custom_is_package
        
    } 
    
    
    return data
