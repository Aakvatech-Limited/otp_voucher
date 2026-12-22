app_name = "otp_voucher"
app_title = "OTP Voucher"
app_publisher = "Aakvatech"
app_description = "Issue SMS OTP-verified vouchers and authorize redemptions for participating stores"
app_email = "info@aakvatech.com"
app_license = "mit"

required_apps = ["frappe/erpnext"]

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/otp_voucher/images/otp_voucher.svg",
		"title": app_title,
		"route": "/desk/vouchers",
	}
]

jinja = {"methods": ["otp_voucher.services.voucher_id.voucher_qr_code"]}

after_install = "otp_voucher.install.after_install"
after_migrate = "otp_voucher.install.after_migrate"

scheduler_events = {
	"cron": {
		"* * * * *": ["otp_voucher.services.reservation.expire_stale_reservations"],
	},
	"daily": ["otp_voucher.services.reservation.expire_past_vouchers"],
}
