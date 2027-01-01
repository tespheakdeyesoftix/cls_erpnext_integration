app_name = "homeall_ecommerce_integration"
app_title = "Homeall"
app_publisher = "Tes Pheakdey"
app_description = "API integration app for homeall and erpnext "
app_email = "pheakdey.micronet@gmail.com"
app_license = "mit"

# Send non-GET requests for this app's endpoints as native `application/json`
# bodies instead of form-encoded, per-key JSON-stringified values.
use_json_request_body = True

persistent_cache_keys = [
	"homeall_chat:bridge",
	"homeall_chat:message:",
	"homeall_chat:health",
]

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/homeall_ecommerce_integration/icons/logo.jpg",
		"title": app_title,
		"route": "/desk/sync-history",
		# "has_permission": "homeall_ecommerce_integration.api.permission.has_app_permission",
	}
]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `homeall_ecommerce_integration/dock/homeall_ecommerce_integration/homeall_ecommerce_integration.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/homeall_ecommerce_integration/css/homeall_ecommerce_integration.css"
# app_include_js = "/assets/homeall_ecommerce_integration/js/homeall_ecommerce_integration.js"
app_include_js = ["homeall_notifications.bundle.js"]
on_logout = "homeall_ecommerce_integration.notifications.api.on_logout"
before_request = ["homeall_ecommerce_integration.notifications.api.preserve_notification_login"]

# include js, css files in header of web template
# web_include_css = "/assets/homeall_ecommerce_integration/css/homeall_ecommerce_integration.css"
# web_include_js = "/assets/homeall_ecommerce_integration/js/homeall_ecommerce_integration.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "homeall_ecommerce_integration/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_js = {
    "Item": "public/js/item.js"
}

# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "homeall_ecommerce_integration/public/icons.svg"
app_include_icons = [
	"/assets/homeall_ecommerce_integration/icons/logo.jpg",
]


# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Setup Wizard
# ------------

# open a fresh site's setup in this app's own UI instead of the desk wizard.
# must be a non-desk route (not under /desk or /app); to customize setup within
# desk, use setup_wizard_stages / setup_wizard_complete instead.
# setup_wizard_url = "/homeall_ecommerce_integration/setup"

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "homeall_ecommerce_integration.utils.jinja_methods",
# 	"filters": "homeall_ecommerce_integration.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "homeall_ecommerce_integration.install.before_install"
# after_install = "homeall_ecommerce_integration.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "homeall_ecommerce_integration.uninstall.before_uninstall"
# after_uninstall = "homeall_ecommerce_integration.uninstall.after_uninstall"

# Disable / Enable
# ----------------
# Called when this app is logically disabled or re-enabled on a site,
# without uninstalling it. Use this to hide/restore fields this app adds
# to other apps' doctypes.

# before_disable = "homeall_ecommerce_integration.uninstall.before_disable"
# after_disable = "homeall_ecommerce_integration.uninstall.after_disable"
# before_enable = "homeall_ecommerce_integration.install.before_enable"
# after_enable = "homeall_ecommerce_integration.install.after_enable"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "homeall_ecommerce_integration.utils.before_app_install"
# after_app_install = "homeall_ecommerce_integration.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "homeall_ecommerce_integration.utils.before_app_uninstall"
# after_app_uninstall = "homeall_ecommerce_integration.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "homeall_ecommerce_integration.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "homeall_ecommerce_integration.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "homeall_ecommerce_integration.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["homeall_ecommerce_integration.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }
SYNC_DOCTYPES = [
    "App User Type",
    "App Promotion",
    "Price List",
    "Item Price",
    "Brand",
    "Business Type",
    "Business Profile",
    "Item Group",
    "Item",
]

doc_events = {
    "*": {
        "on_update": "homeall_ecommerce_integration.r2_storage.file_handler.sync_parent_attachments",
    },
    **{
        doctype: {
            "after_insert": "homeall_ecommerce_integration.controller.update_sync_status",
            "on_update": "homeall_ecommerce_integration.controller.update_sync_status",
            "after_rename": "homeall_ecommerce_integration.controller.update_sync_status",
        }
        for doctype in SYNC_DOCTYPES
    },
 
    "Sales Invoice": {
        "before_validate": "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.order_invoice.ignore_pos_profile",
    },
    "File": {
        "after_insert": "homeall_ecommerce_integration.file_attachment.after_insert",
        "on_update": "homeall_ecommerce_integration.file_attachment.on_update",
        "on_trash": "homeall_ecommerce_integration.file_attachment.on_trash",
    }
}

# after_delete, not on_trash: Frappe runs on_trash before it checks for linked records.
doc_events["Price List"]["after_delete"] = (
    "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.delete_price_list"
)
doc_events["Price List"]["before_rename"] = (
    "homeall_ecommerce_integration.homeall_ecommerce_integration.api.v1.sync.block_price_list_merge"
)

# A rename updates Item and Item Price with SQL, so their own hooks do not run.
doc_events["UOM"] = {
    "after_rename": "homeall_ecommerce_integration.controller.mark_uom_items_unsynced",
}

# Catalog API caches (wholesales / sale_forces): drop the category tree when Item Groups change.
_CLEAR_CATEGORY_CACHE = "homeall_ecommerce_integration.api.wholesales.v1.cache.clear_category_cache"
for _event in ("on_update", "on_trash", "after_rename"):
    _handlers = doc_events["Item Group"].get(_event, [])
    _handlers = [_handlers] if isinstance(_handlers, str) else list(_handlers)
    doc_events["Item Group"][_event] = [*_handlers, _CLEAR_CATEGORY_CACHE]

# Public images only. No image-field names are required.
r2_upload_doctypes = {
    "Item": {"folder": "items"},
    "App Promotion": {"folder": "promotion"},
    "Item Group": {"folder": "other"},
    "App Open Ads": {"folder": "other"},
    "Brand": {"folder": "other"},
    "App Shipping Provider": {"folder": "other"},
    "App Shipping Service": {"folder": "other"},
    "App User":{"folder":"profiles"},
    # DSKU Mobile Home Setting: banner images are attached to the desk Page.
    "Page": {"folder": "banners"},
}

extend_doctype_class = {
    "File": ["homeall_ecommerce_integration.r2_storage.file_handler.R2FileMixin"],
    "Workflow": ["homeall_ecommerce_integration.overrides.workflow.VirtualDocTypeWorkflowMixin"],
}

scheduler_events = {
    "hourly": ["homeall_ecommerce_integration.r2_storage.storage.recover_pending"],
    "cron": {
        "* * * * *": ["homeall_ecommerce_integration.notifications.worker.recover"],
    },
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"homeall_ecommerce_integration.tasks.all"
# 	],
# 	"daily": [
# 		"homeall_ecommerce_integration.tasks.daily"
# 	],
# 	"hourly": [
# 		"homeall_ecommerce_integration.tasks.hourly"
# 	],
# 	"weekly": [
# 		"homeall_ecommerce_integration.tasks.weekly"
# 	],
# 	"monthly": [
# 		"homeall_ecommerce_integration.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "homeall_ecommerce_integration.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "homeall_ecommerce_integration.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "homeall_ecommerce_integration.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "homeall_ecommerce_integration.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["homeall_ecommerce_integration.utils.before_request"]
# after_request = ["homeall_ecommerce_integration.utils.after_request"]

# Job Events
# ----------
# before_job = ["homeall_ecommerce_integration.utils.before_job"]
# after_job = ["homeall_ecommerce_integration.utils.after_job"]

# after_file_upload = ["homeall_ecommerce_integration.utils.after_file_upload"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"homeall_ecommerce_integration.auth.validate"
# ]

fixtures = [
    {"dt": "Custom Field"},
    {
            "dt": "Custom Field",
            "filters": [["module", "=", "Homeall Ecommerce Integration"]],
        },
    {
        "dt": "Property Setter",
        "filters": [["doc_type", "=", "Address"]],
    },
]

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# Require all whitelisted methods to have type annotations
require_type_annotated_api_methods = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

