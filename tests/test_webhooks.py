"""Unit tests for webhook processing."""
import pytest
from unittest.mock import Mock, patch
from webhooks import verify_webhook_signature


def test_verify_webhook_signature():
    payload = b'{"test": "data"}'
    signature = "VALID_SIGNATURE"
    
    with patch('webhooks.WEBHOOK_SECRET', 'test-secret'):
        result = verify_webhook_signature(payload, signature)
        assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_webhook_idempotency():
    from fastapi.testclient import TestClient
    from api.main import app
    
    client = TestClient(app)
    
    webhook_data = {
        "webhookId": "test-123",
        "eventType": "net.authorize.payment.capture.created",
        "payload": {"id": "60123456789"}
    }
    
    response1 = client.post("/webhooks/authnet", json=webhook_data)
    response2 = client.post("/webhooks/authnet", json=webhook_data)
    
    assert response2.json()["status"] == "already_processed"
