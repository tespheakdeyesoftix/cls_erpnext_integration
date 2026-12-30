import frappe
import uuid
import json
from homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.fn_sync_to_supabase import init_supabase
from homeall_ecommerce_integration.controller import is_valid_uuid
from postgrest.exceptions import APIError

# Parent doctypes whose Supabase UUID is stored in custom_supabase_id.
SUPABASE_ID_PARENTS = {"Item", "Item Group", "Brand"}


@frappe.whitelist(methods=["POST"])
def sync_to_supabase(parenttype: str = None, parent: str=None, batch_size: int = 100):
    filters = {
        "is_synced":0
    }
    if parenttype:
        filters["parenttype"] = parenttype
    
    if parent:
        filters["parent"] = parent
        
    app_translations = frappe.get_all("App Translations",filters,pluck="name")
    table_name = "translations"
 
    
 
    def upsert_records(data_list, record_names):
        # data_list and record_names must be in the same order.
        if not data_list:
            return 0

        try:
            sup = init_supabase()
            response = (
                sup.table(table_name)
                .upsert(
                    data_list,
                    on_conflict="doctype,lang,parent_id"
                )
                .execute()
            )

            if response.data is None:
                raise Exception(
                    f"Supabase returned no data: {response}"
                )

            for record_name, data in zip(record_names, data_list):
                frappe.db.set_value(
                    "App Translations",
                    record_name,
                    {
                        "is_synced": 1,
                        "parent_id": data["parent_id"],
                    },
                    update_modified=False
                )

            frappe.db.commit()

            return len(record_names)

        except APIError as e:
            frappe.db.rollback()
            error_details = {
                "message": str(e),
                "code": getattr(e, "code", None),
                "details": getattr(e, "details", None),
                "hint": getattr(e, "hint", None),
                "table": table_name,
                "data": data_list,
            }
            print(f"Supabase {table_name} API Error: {json.dumps(error_details, indent=2, default=str)}")

            frappe.log_error(
                title=f"Supabase {table_name} API Error",
                message=json.dumps(
                    error_details,
                    indent=2,
                    default=str
                )
            )
            # Keep the log: Frappe rolls back when the job fails.
            frappe.db.commit()

            raise

        except Exception:
            frappe.db.rollback()
            frappe.log_error(
                title=f"Supabase {table_name} Sync Error",
                message=frappe.get_traceback()
            )
            frappe.db.commit()

            raise
    
    
    if not app_translations:
        return {
            "success": True,
            "synced_count": 0,
            "message": "No records to synchronize"
        } 
        
    total_synced = 0
    skipped = []
    for i in range(0, len(app_translations), batch_size):
        batch_names = app_translations[i:i + batch_size]    
        data_list = []
        valid_names = []
        for record_name in batch_names:
            child = frappe.get_doc("App Translations", record_name)        
            data = _prepare_record(child)
            missing = _get_missing_fields(data)
            if missing:
                skipped.append({
                    "name": record_name,
                    "parenttype": child.parenttype,
                    "parent": child.parent,
                    "missing_or_invalid": missing,
                })
                continue

            data_list.append(data)
            valid_names.append(record_name)
            
        synced_count = upsert_records(
            data_list=data_list,
            record_names=valid_names
        )

        total_synced += synced_count

    if skipped:
        frappe.log_error(
            title="Supabase translations Skipped Records",
            message=json.dumps(skipped, indent=2, default=str)
        )

    return {
        "success": total_synced == len(app_translations),
        "synced_count": total_synced,
        "skipped_count": len(skipped),
        "total_records": len(app_translations)
    }


def sync_to_supabase_queues(parenttype: str = None, parent: str=None, batch_size: int = 100):  
    frappe.enqueue(
            "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync_app_translation.sync_to_supabase", # python function or a module path as string
            queue="sync", # custom queue, needs "workers.sync" in common_site_config.json
            job_name="sync_app_translation", # specify a job name
            parenttype=parenttype,
            parent=parent,
            batch_size=batch_size,
            enqueue_after_commit=True, # the job reads the parent's saved Supabase ID
        )
    
def _get_parent_id(record):
    """Return the parent's current Supabase ID, which may not be stored on the row yet."""
    if record.parenttype in SUPABASE_ID_PARENTS:
        return frappe.db.get_value(record.parenttype, record.parent, "custom_supabase_id")
    return record.parent_id


def _get_missing_fields(data):
    missing = [field for field in ("lang", "title") if not (data[field] or "").strip()]
    if not is_valid_uuid(data["parent_id"]):
        missing.append("parent_id")
    return missing


# prepare data of app translation
def _prepare_record(record):
    data = {
        "doctype": record.parenttype,
        "lang": record.language,
        "parent_id": _get_parent_id(record),
        "title": record.title,
    }
    return data
