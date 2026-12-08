import hashlib
import hmac
import secrets

from frappe.utils.password import get_encryption_key


def generate_otp(length):
	return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_otp(otp, salt):
	"""Keyed hash so a database dump cannot be brute-forced without the site key."""
	key = get_encryption_key().encode()
	return hmac.new(key, f"{salt}:{otp}".encode(), hashlib.sha256).hexdigest()


def otp_matches(otp, salt, expected_hash):
	if not otp or not expected_hash:
		return False
	return hmac.compare_digest(hash_otp(str(otp).strip(), salt), expected_hash)
