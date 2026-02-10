"""Unit tests for database operations."""
import pytest
from database import Transaction, WebhookEvent, TransactionStatus, get_db


def test_transaction_model():
    txn = Transaction(
        reference_id="test-123",
        status=TransactionStatus.PENDING.value,
        transaction_type="purchase",
        amount=10.00
    )
    
    assert txn.reference_id == "test-123"
    assert txn.status == "pending"
    assert txn.amount == 10.00


def test_webhook_event_model():
    event = WebhookEvent(
        event_id="webhook-123",
        event_type="payment.capture.created",
        transaction_id="60123456789",
        payload='{"test": "data"}',
        processed=0
    )
    
    assert event.event_id == "webhook-123"
    assert event.processed == 0


def test_transaction_status_enum():
    assert TransactionStatus.PENDING.value == "pending"
    assert TransactionStatus.CAPTURED.value == "captured"
    assert TransactionStatus.FAILED.value == "failed"
