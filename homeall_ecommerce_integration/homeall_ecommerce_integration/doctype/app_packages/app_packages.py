# Copyright (c) 2026, Tes Pheakdey and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class AppPackages(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF
		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_package_items.app_package_items import AppPackageItems
		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_package_price_list.app_package_price_list import AppPackagePriceList
		from homeall_ecommerce_integration.homeall_ecommerce_integration.doctype.app_promotion_applicable_for.app_promotion_applicable_for import AppPromotionApplicableFor

		applicable_for: DF.Table[AppPromotionApplicableFor]
		business_profile: DF.Link
		date: DF.Date | None
		package_name: DF.Data
		price_list: DF.Table[AppPackagePriceList]
		table_lqkl: DF.Table[AppPackageItems]
	# end: auto-generated types

	_DOCTYPE_NAME = "App Item Packages"
