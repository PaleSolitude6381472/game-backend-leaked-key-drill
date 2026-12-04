from src.leaked_key_drill import drill_decision, verify_webhook


def test_cutover_waits_for_report_and_replacement():
    assert drill_decision(leak_reported=True, replacement_confirmed=False) == "hold-cutover"
    assert drill_decision(leak_reported=True, replacement_confirmed=True) == "cutover-ready"


def test_webhook_signature_is_verified():
    payload = b'{"event":"topup.succeeded"}'
    import hashlib
    import hmac
    signature = hmac.new(b"local-secret", payload, hashlib.sha256).hexdigest()
    assert verify_webhook(payload, signature, "local-secret")
