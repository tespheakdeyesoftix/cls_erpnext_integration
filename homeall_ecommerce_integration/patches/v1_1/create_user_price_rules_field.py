import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

def execute():
    create_custom_fields({
        "User": [
            {
                "fieldname": "custom_price_list",
                "label": "Prices List",
                "fieldtype": "Data",
                "insert_after": "username",
                "description": "Using Comma Separated Values (CSV) to store multiple price list IDs",
                
            }
        ]
    })
