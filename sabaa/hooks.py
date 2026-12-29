app_name = "sabaa"
app_title = "Sabaa"
app_publisher = "Akwad Programming"
app_description = "Custom App"
app_email = "support@akwad.qa"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "sabaa",
# 		"logo": "/assets/sabaa/logo.png",
# 		"title": "Sabaa",
# 		"route": "/sabaa",
# 		"has_permission": "sabaa.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/sabaa/css/sabaa.css"
app_include_js = [
    "/assets/sabaa/js/overrides/print_utils.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/sabaa/css/sabaa.css"
# web_include_js = "/assets/sabaa/js/sabaa.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "sabaa/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}

doctype_js = {
    "Purchase Order": [
        "public/js/overrides/purchase_order_moq.js",
        "public/js/overrides/purchase_order_default_supplier.js",
    ],
    "Item": "public/js/overrides/purchase_order_moq.js",
	"Stock Entry": "public/js/overrides/stock_entry_custom.js",
	"Sales Invoice": [
		"public/js/overrides/sales_invoice.js",
		"public/js/overrides/item_uom_filter.js",
	],
	"Sales Order": [
		"public/js/overrides/sales_order.js",
		"public/js/overrides/item_uom_filter.js",
	],
	"Delivery Note": "public/js/overrides/item_uom_filter.js",
	"Company": "public/js/overrides/company.js"
}



# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "sabaa/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
 	"methods": [
		"sabaa.hooks_call.fetch_leave_balance",
		"sabaa.sabaa.invoice_stamp.get_invoice_stamp_url",
		"sabaa.sabaa.employee_workspace.leave_history.get_leave_history",
	]
}

# Installation
# ------------

# before_install = "sabaa.install.before_install"
# after_install = "sabaa.install.after_install"

after_migrate = [
	"sabaa.sabaa.custom_html_block.sync_custom_html_blocks",
	"sabaa.sabaa.workspace_access.apply_workspace_roles",
	"sabaa.sabaa.workspace_access.add_hr_shortcuts",
	"sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings.sync_reminder_recipients",
]

# Uninstallation
# ------------

# before_uninstall = "sabaa.uninstall.before_uninstall"
# after_uninstall = "sabaa.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "sabaa.utils.before_app_install"
# after_app_install = "sabaa.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "sabaa.utils.before_app_uninstall"
# after_app_uninstall = "sabaa.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "sabaa.notifications.get_notification_config"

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

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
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

doc_events = {
	"Pricing Rule": {"validate": "sabaa.sabaa.promotion.rules.prevent_manual_edit"},
	"Purchase Order": {
		"validate": [
			"sabaa.override.purchase_order_gross_weight.calculate_total_gross_weight",
			"sabaa.override.purchase_order_pallet_qty.calculate_total_pallet_qty",
			"sabaa.override.total_qty_by_uom.calculate_total_qty_by_uom"
		]
	},
	"Purchase Invoice": {
        "validate": ["sabaa.override.total_qty_by_uom.calculate_total_qty_by_uom"]
    }, 
  	"Sales Invoice": {
		"before_submit": "sabaa.sabaa.promotion.transactions.block_over_limit",
		"on_submit": "sabaa.sabaa.promotion.transactions.update_promotion_counts",
		"on_cancel": "sabaa.sabaa.promotion.transactions.update_promotion_counts",
        "before_validate": [
			"sabaa.sabaa.promotion.transactions.keep_return_price",
			"sabaa.sabaa.promotion.transactions.drop_ended_promotions",
			"sabaa.sabaa.promotion.transactions.keep_ordered_promotion_price",
			"sabaa.override.excise.calculate_item_excise"
		],
        "validate": [
			"sabaa.override.sales_invoice_under_price_list.validate_under_price_list_rate",
			"sabaa.override.total_qty_by_uom.calculate_total_qty_by_uom",
			"sabaa.override.item_uom.validate_item_uoms",
		]
    },
	"Sales Order": {
		"before_validate": "sabaa.sabaa.promotion.transactions.drop_ended_promotions",
		"validate": "sabaa.override.item_uom.validate_item_uoms",
		"before_submit": "sabaa.sabaa.promotion.transactions.block_over_limit",
		"on_submit": "sabaa.sabaa.promotion.transactions.update_promotion_counts",
		"on_cancel": "sabaa.sabaa.promotion.transactions.update_promotion_counts",
	},
	# ERPNext "Update Items" saves and deletes these rows one by one
	"Sales Order Item": {
		"before_update_after_submit": "sabaa.sabaa.promotion.transactions.refuse_promotion_row_update",
		"before_cancel": "sabaa.sabaa.promotion.transactions.refuse_promotion_row_update",
	},
	"Delivery Note": {
		"before_validate": "sabaa.sabaa.promotion.transactions.keep_ordered_promotion_price",
        "validate": [
			"sabaa.override.total_qty_by_uom.calculate_total_qty_by_uom",
			"sabaa.override.item_uom.validate_item_uoms",
		]
    },
	"App Settings": {
		"validate": "sabaa.sabaa.invoice_stamp.validate_stamp_files"
	},
	"Employee": {
		"on_update": "sabaa.sabaa.doctype.employee_reference.employee_reference.sync_employee_fields"
	},
	"Payment Entry": {
		"on_submit": "sabaa.sabaa.doctype.employee_request.cash_advance.update_employee_request_on_payment",
		"on_cancel": "sabaa.sabaa.doctype.employee_request.cash_advance.reverse_employee_request_on_payment_cancel",
	},
}

permission_query_conditions = {
	"Employee Request": "sabaa.sabaa.doctype.employee_request.permissions.get_permission_query_conditions",
}

has_permission = {
	"Employee Request": "sabaa.sabaa.doctype.employee_request.permissions.has_permission",
}




# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		"sabaa.sabaa.promotion.expiry.end_expired_promotions",
	],
	"cron": {
		# Mondays at 07:00 in the site's time zone (design decision 6).
		"0 7 * * 1": [
			"sabaa.sabaa.company_documents.weekly_digest.send_weekly_digest",
		],
	},
}

# Testing
# -------

# before_tests = "sabaa.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "sabaa.event.get_events"
# }

override_whitelisted_methods = {
    "erpnext.stock.doctype.delivery_note.delivery_note.make_sales_invoice": "sabaa.override.delivery_note_override.make_sales_invoice",
    "frappe.utils.print_format.report_to_pdf": "sabaa.override.report_pdf.report_to_pdf",
}


#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "sabaa.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["sabaa.utils.before_request"]
# after_request = ["sabaa.utils.after_request"]

# Job Events
# ----------
# before_job = ["sabaa.utils.before_job"]
# after_job = ["sabaa.utils.after_job"]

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
# 	"sabaa.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

from sabaa.override.due_date_patch import apply_patch as _apply_due_date_patch
_apply_due_date_patch()



from erpnext.controllers import selling_controller
from sabaa.override.selling_controller_override import custom_validate_selling_price

selling_controller.SellingController.validate_selling_price = custom_validate_selling_price
