"""Store API replies.

Business rejections return {"ok": False, "code": ..., "message": ...} instead of
raising, so the store can tell a definite "no" from a network failure and so
the failed-attempt counters written in the same request are committed.
"""

import frappe


class Rejection(Exception):
	def __init__(self, code, message, **extra):
		super().__init__(message)
		self.code = code
		self.message = message
		self.extra = extra

	def as_reply(self):
		return frappe._dict(ok=False, code=self.code, message=self.message, **self.extra)


def success(**data):
	return frappe._dict(ok=True, **data)
