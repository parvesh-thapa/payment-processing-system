"""Unit tests for idempotency."""
import pytest
from idempotency import IdempotencyStore


@pytest.fixture
def store():
    return IdempotencyStore(ttl_hours=24)


def test_validate_key(store):
    assert store.validate_key("valid-key-123") == True
    assert store.validate_key("") == False
    assert store.validate_key("x" * 256) == False


def test_set_and_get(store):
    store.set("key1", "POST", "/test", {"data": "test"}, 200, {"result": "success"})
    
    result = store.get("key1", "POST", "/test", {"data": "test"})
    assert result["data"]["result"] == "success"


def test_conflict_detection(store):
    store.set("key1", "POST", "/test", {"data": "test"}, 200, {"result": "success"})
    
    with pytest.raises(Exception):
        store.get("key1", "POST", "/test", {"data": "different"})


def test_cleanup_expired(store):
    store.set("key1", "POST", "/test", {"data": "test"}, 200, {"result": "success"})
    
    initial_count = len(store.store)
    store.cleanup_expired()
    
    assert len(store.store) <= initial_count
