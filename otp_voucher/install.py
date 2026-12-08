import frappe

ROLES = {
	"Voucher Issuer Administrator": 1,
	"Voucher Finance User": 1,
	# Store servers call the API only; they never need the desk.
	"Voucher Store Client": 0,
}

PURPOSES = ("Gift", "Bonus", "Reward", "Other")


def after_install():
	after_migrate()


def after_migrate():
	create_roles()
	create_purposes()


def create_roles():
	for role, desk_access in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)


def create_purposes():
	for purpose in PURPOSES:
		if not frappe.db.exists("Voucher Purpose", purpose):
			frappe.get_doc({"doctype": "Voucher Purpose", "purpose_name": purpose}).insert(
				ignore_permissions=True
			)
