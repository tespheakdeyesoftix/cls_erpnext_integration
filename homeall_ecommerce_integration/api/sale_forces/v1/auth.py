import frappe
from frappe.auth import LoginManager
from homeall_ecommerce_integration.api.sale_forces.v1.setting import FALLBACK_PRICE_LIST
from frappe.rate_limiter import rate_limit
from homeall_ecommerce_integration.api.pricing import parse_user_price_lists

# rate limjmit
@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60)
def login(usr: str, pwd: str):
    login_manager = LoginManager()

    if login_manager.login() is False:
        return None
    
    login_manager.authenticate(usr, pwd)
    
    login_manager.post_login()
    price_list = parse_user_price_lists(login_manager.user) or [FALLBACK_PRICE_LIST]
    frappe.local.response["message"] = {
        "success": True,
        "name": login_manager.user,
        "full_name": login_manager.full_name,
        
        "photo": login_manager.info.user_image,
        "price_list": price_list
    }