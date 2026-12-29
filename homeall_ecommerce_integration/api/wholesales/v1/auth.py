import frappe
from frappe.auth import LoginManager
from frappe.rate_limiter import rate_limit

from homeall_ecommerce_integration.api.pricing import get_pricing_context

CHANNEL = "wholesales"


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60)
def post_login(usr: str, pwd: str):
	"""Log a wholesale-app user in and return their profile and resolved price list."""
	login_manager = LoginManager()


	login_manager.authenticate(usr, pwd)
	login_manager.post_login()
	if login_manager.login:
		context = get_pricing_context(CHANNEL)
		return {
			"success": True,
			"name": login_manager.user,
			"full_name": login_manager.full_name,
			"photo": login_manager.info.user_image,
			"customer": context.customer,
			"customer_name": context.customer_name,
			"price_list": context.price_list,
			"currency": context.currency,
		}
	
	if login_manager.login() is False:
		return None