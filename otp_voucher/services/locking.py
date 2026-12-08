"""Row locking for voucher state changes.

MariaDB runs at REPEATABLE READ: a plain SELECT returns the snapshot taken at the
transaction's first read, which in a request is before our lock is granted. So
every read that decides an outcome after taking a lock must itself be a locking
read (FOR UPDATE), which always sees the latest committed rows.
"""

import frappe


def lock_voucher(name):
	"""Lock the voucher row and load its current state. Every status change runs
	under this lock, so two stores can never both reserve or redeem the voucher."""
	return locked_doc("OTP Voucher", name)


def locked_doc(doctype, name):
	return frappe.get_doc(doctype, name, for_update=True)


def current_rows(doctype, filters, fields, order_by=None):
	return frappe.qb.get_query(
		doctype, fields=fields, filters=filters, order_by=order_by, for_update=True
	).run(as_dict=True)


def set_voucher_state(voucher, status, **values):
	values["status"] = status
	voucher.flags.allow_status_change = True
	voucher.update(values)
	voucher.save(ignore_permissions=True)
