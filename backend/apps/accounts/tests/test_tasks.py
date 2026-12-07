from config.celery import app


def test_otp_sms_routed_to_notify_queue():
    route = app.amqp.router.route({}, "apps.accounts.tasks.send_otp_sms")
    assert route["queue"].name == "notify"
