import frappe
from frappe.auth import LoginManager

# rate limjmit
@frappe.whitelist(allow_guest=True, methods=["POST"])
def login(usr: str, pwd: str, price_rule: str):
    login_manager = LoginManager()

    if login_manager.login() is False:
        return None
    
    login_manager.authenticate(usr, pwd)
    
    login_manager.post_login()
    
    frappe.local.response["user_info"] = {
        "name": login_manager.user,
        "full_name": login_manager.full_name,
        "photo": login_manager.info.user_image
    }