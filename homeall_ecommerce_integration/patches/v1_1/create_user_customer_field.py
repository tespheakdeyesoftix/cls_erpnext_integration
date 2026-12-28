from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	create_custom_fields(
		{
			"User": [
				{
					"fieldname": "custom_customer",
					"label": "Customer",
					"fieldtype": "Link",
					"options": "Customer",
					"insert_after": "custom_price_list",
					"description": "Customer used by the wholesale app to resolve the price list.",
				}
			]
		}
	)
