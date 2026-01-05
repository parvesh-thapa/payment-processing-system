# Idempotency & Retries - Design Discussion

## Overview

This document outlines the design approach for implementing **Idempotency** and **Retries** in the payment API to ensure safe retry of requests and prevent duplicate operations.

---

## 1. What is Idempotency?

**Idempotency** means that making the same request multiple times produces the same result as making it once. This is critical for payment operations because:

- **Network failures**: Client sends request, doesn't receive response, retries (but first request actually succeeded)
- **Duplicate webhooks**: Payment processor sends the same webhook event multiple times
- **User errors**: User clicks "Submit" button multiple times due to slow UI
- **Retry logic**: Automatic retry mechanisms in clients

### Example Scenario:
```
1. Client sends: POST /purchase (amount: $10.00, idempotency-key: "abc123")
2. API processes transaction → Transaction ID: "80012345678"
3. Network failure occurs → Client never receives response
4. Client retries: POST /purchase (same data, same idempotency-key: "abc123")
5. API should return: Same response with Transaction ID: "80012345678" (NOT create duplicate)
```

---

## 2. Which Operations Need Idempotency?

### ✅ **Should be Idempotent** (POST operations that create/change state):

| Endpoint | Operation | Why? |
|----------|-----------|------|
| `POST /purchase` | Create purchase | Prevents duplicate charges |
| `POST /authorize` | Create authorization | Prevents duplicate authorizations |
| `POST /capture` | Capture authorized amount | Prevents duplicate captures |
| `POST /refund` | Process refund | Prevents duplicate refunds |
| `POST /void` | Cancel transaction | Prevents duplicate voids |

### ❌ **Don't Need Idempotency**:

- `GET /` - Read-only
- `GET /health` - Read-only
- `GET /docs` - Read-only

---

## 3. Implementation Approaches

### **Option A: In-Memory Storage (Simplest)**

**How it works:**
- Store idempotency keys and responses in a Python dictionary (in-memory)
- Fast and simple
- Lost on server restart

**Pros:**
- ✅ No dependencies
- ✅ Fast lookups
- ✅ Simple implementation

**Cons:**
- ❌ Lost on server restart
- ❌ Doesn't work with multiple server instances
- ❌ Memory grows over time (need cleanup)

**Best for:** Development, single-instance deployments

---

### **Option B: File-Based Storage (Lightweight)**

**How it works:**
- Store idempotency keys and responses in JSON files (e.g., `idempotency_store.json`)
- Or use SQLite (single file database)

**Pros:**
- ✅ Persists across restarts
- ✅ No external dependencies (SQLite comes with Python)
- ✅ Simple file operations

**Cons:**
- ❌ File locking needed for concurrent access
- ❌ Slower than in-memory
- ❌ Still doesn't work well with multiple instances

**Best for:** Single-instance production, testing

---

### **Option C: Redis / External Cache (Production-Ready)**

**How it works:**
- Store idempotency keys in Redis with TTL (time-to-live)
- Fast, distributed, scalable

**Pros:**
- ✅ Works with multiple server instances
- ✅ Fast lookups
- ✅ Built-in expiration (TTL)
- ✅ Production-ready

**Cons:**
- ❌ Requires Redis infrastructure
- ❌ Additional dependency

**Best for:** Multi-instance production deployments

---

### **Recommendation: Start with Option A (In-Memory), Upgrade to Option B/C Later**

Since we just removed database dependencies, let's start simple and build incrementally:

1. **Phase 1**: In-memory storage with TTL cleanup
2. **Phase 2** (if needed): Upgrade to file-based or Redis

---

## 4. Idempotency Key Design

### **Where does the key come from?**

**Option 1: Client-provided (Recommended)**
- Client sends `Idempotency-Key` header with each request
- Client generates UUID or unique string
- API uses this key to track requests

**Option 2: Server-generated**
- API generates key from request content (hash of request body)
- Client doesn't need to provide key
- Risk: Slight variations in request = different keys

**Recommendation: Option 1** - More explicit, gives clients control

### **Idempotency Key Format:**

```
Idempotency-Key: <unique-string>
```

Examples:
- UUID: `550e8400-e29b-41d4-a716-446655440000`
- Custom: `purchase-2024-01-15-abc123`
- Timestamp-based: `20240115-123456-abc`

**Constraints:**
- Must be unique per operation
- Should be at most 255 characters
- Should be alphanumeric with dashes/underscores

---

## 5. Implementation Strategy

### **Step 1: Idempotency Middleware/Dependency**

Create a FastAPI dependency that:
1. Checks for `Idempotency-Key` header
2. Looks up key in storage
3. If found → return cached response
4. If not found → process request, store response, return it

### **Step 2: Storage Structure**

```python
# In-memory storage structure
idempotency_store = {
    "abc123": {
        "status_code": 200,
        "response": {...},
        "created_at": datetime(...),
        "expires_at": datetime(...)  # TTL: 24 hours
    }
}
```

### **Step 3: Request Flow**

```
1. Request arrives with Idempotency-Key header
2. Check if key exists in store
   ├─ YES: Check if expired
   │   ├─ YES: Remove, continue to step 3
   │   └─ NO: Return cached response
   └─ NO: Continue to step 3
3. Process request normally
4. Store response with key
5. Return response
```

---

## 6. Retry Strategy

### **What Should Be Retried?**

**✅ Retry on:**
- Network errors (connection timeouts, DNS failures)
- 5xx server errors (500, 502, 503, 504)
- Transient errors from Authorize.Net API

**❌ Don't Retry on:**
- 4xx client errors (400, 401, 403, 404) - Client error, won't succeed on retry
- Payment declines (card declined, insufficient funds) - Business logic failure
- Validation errors - Won't succeed without fixing request

### **Retry Configuration**

```python
RETRY_CONFIG = {
    "max_retries": 3,
    "initial_delay": 1.0,  # seconds
    "max_delay": 10.0,     # seconds
    "exponential_base": 2,  # exponential backoff
    "retryable_status_codes": [500, 502, 503, 504],
    "retryable_exceptions": [
        requests.exceptions.ConnectionError,
        requests.exceptions.Timeout,
    ]
}
```

### **Exponential Backoff Example:**

```
Attempt 1: Immediate
Attempt 2: Wait 1 second
Attempt 3: Wait 2 seconds
Attempt 4: Wait 4 seconds
Attempt 5: Wait 8 seconds (capped at max_delay)
```

### **Where to Implement Retries?**

**Option 1: In Payment Service Layer**
- Retry at the Authorize.Net API call level
- Good for handling transient API failures

**Option 2: In API Endpoints**
- Retry at the HTTP request level
- Good for handling network errors

**Recommendation: Option 1** - Retry at the payment service level, close to the source of failures

---

## 7. Implementation Plan

### **Phase 1: Idempotency (MVP)**

1. ✅ Create `IdempotencyStore` class (in-memory)
2. ✅ Create FastAPI dependency for idempotency checking
3. ✅ Add `Idempotency-Key` header support to all POST endpoints
4. ✅ Add cleanup mechanism (remove expired keys)
5. ✅ Return cached responses for duplicate keys

**Files to create:**
- `idempotency.py` - Idempotency store and dependency

**Files to modify:**
- `api/main.py` - Add idempotency dependency to endpoints

---

### **Phase 2: Retries**

1. ✅ Create `RetryConfig` class
2. ✅ Add retry logic to `PaymentService._execute_transaction()`
3. ✅ Implement exponential backoff
4. ✅ Add retry logging

**Files to modify:**
- `payment_service.py` - Add retry logic

---

## 8. Example API Usage

### **Request with Idempotency Key:**

```bash
curl -X POST http://localhost:8000/purchase \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000" \
  -d '{
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'
```

### **First Request:**
- Processes transaction
- Stores response with key
- Returns: `{"status": "success", "data": {...}}`

### **Duplicate Request (same key):**
- Finds cached response
- Returns: Same response as first request
- **Does NOT create duplicate transaction**

---

## 9. Error Handling

### **Idempotency Key Issues:**

| Scenario | Response |
|----------|----------|
| Missing key (optional) | Process normally |
| Invalid key format | 400 Bad Request |
| Key too long | 400 Bad Request |
| Storage error | 500 Internal Server Error (log error, process normally) |

### **Retry Exhausted:**

```json
{
  "error": "Transaction failed after 3 retries",
  "last_error": "...",
  "retry_count": 3
}
```

---

## 10. Testing Strategy

### **Idempotency Tests:**

1. ✅ Same key, same request → Same response
2. ✅ Same key, different request → 409 Conflict (optional)
3. ✅ Different key, same request → Different transaction
4. ✅ Expired key → New transaction
5. ✅ Missing key → Normal processing

### **Retry Tests:**

1. ✅ Transient error → Retries and succeeds
2. ✅ Permanent error → Fails immediately (no retry)
3. ✅ Network timeout → Retries with backoff
4. ✅ Max retries exceeded → Returns error

---

## 11. Questions to Discuss

1. **Should idempotency keys be required or optional?**
   - Recommendation: Optional for now, make required later if needed

2. **What TTL should we use for idempotency keys?**
   - Recommendation: 24 hours (standard practice)

3. **Should we allow same key with different request data?**
   - Recommendation: No - return 409 Conflict

4. **Where should retry logic live?**
   - Recommendation: Payment service layer (close to API calls)

5. **Should we add retry metrics/logging?**
   - Recommendation: Yes, log retry attempts

---

## 12. Future Enhancements

- **Database-backed storage**: For production multi-instance deployments
- **Redis integration**: For distributed systems
- **Idempotency key rotation**: Automatic cleanup of old keys
- **Retry metrics**: Track retry rates and success rates
- **Circuit breaker**: Stop retrying if service is consistently failing

---

## Recommendation Summary

1. **Start Simple**: In-memory idempotency store
2. **Client-provided keys**: `Idempotency-Key` header
3. **24-hour TTL**: Automatic cleanup of old keys
4. **Retry in service layer**: Close to Authorize.Net API calls
5. **Exponential backoff**: 3 retries max with backoff
6. **Optional keys**: Don't require, but support them

This gives us a solid foundation that can be enhanced later without breaking changes.
