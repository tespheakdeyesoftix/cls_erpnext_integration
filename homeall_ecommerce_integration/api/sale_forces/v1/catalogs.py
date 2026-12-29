# from promotions.promotion import calculate_promotion
import frappe
from homeall_ecommerce_integration.api.sale_forces.v1.setting import FALLBACK_PRICE_LIST

# cache naming structure

# epos:product:list
# epos:product:detail:PROD-001
# epos:product:price:PROD-001
# epos:product:category:CAT-001


# # Clear all product caches
# frappe.cache.delete_keys("epos:product:*")

# # Clear all sale caches
# frappe.cache.delete_keys("epos:sale:*")

# # Clear all report caches
# frappe.cache.delete_keys("epos:report:*")

# # Clear all ePOS caches
# frappe.cache.delete_keys("epos:*")




def get_category():
    # discuss about category to show in sale force
    # add custom field to category
    # add sellforce single doctype setting
    pass

def get_product(context:dict):

    # return product list 20 per page
    products = []

    for p in products:
        p["promotion"] = calculate_promotion({})
        p["price"] = get_product_price({})

    pass
    #

def get_product_price(context:dict):
    # SALEFORCE:PRODUCT:PROUCT_CODE:PRICE_LIST:RICE
    # CHECK CACH
    # RETURN VALUE

    # QUERY NEW VALUE

    # SAVE CACHE

    return {

    }