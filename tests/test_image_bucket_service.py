from src.image_bucket_service import ImageRequest


def test_tenant_request_keeps_private_expiry_boundary():
    request = ImageRequest(tenant_id="acme", prompt="blue charts", expires_seconds=600)
    assert request.tenant_id == "acme"
    assert request.expires_seconds == 600
    assert request.prompt == "blue charts"
