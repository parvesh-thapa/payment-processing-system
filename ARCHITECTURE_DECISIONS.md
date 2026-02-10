# Architecture Decisions & Trade-offs

## Overview

This document explains the architectural decisions made for the payment processing system, focusing on async processing, state management, and reliability patterns.

## Decision 1: Event-Driven Architecture with Redis

### Context
Payment systems must handle:
- Async webhook notifications from payment gateway
- Network failures and timeouts
- Out-of-order event delivery
- Duplicate webhook deliveries

### Decision
Use Redis as an event queue between webhook receipt and processing.

### Alternatives Considered

| Approach | Pros | Cons | Decision |
|----------|------|------|----------|
| **Synchronous Processing** | Simple, immediate feedback | Blocks webhook endpoint, no retry buffer | ❌ Rejected |
| **Redis Queue** | Fast, simple, good for high throughput | No persistence guarantees, events lost on crash | ✅ **Selected** |
| **RabbitMQ** | Persistent, reliable, complex routing | Heavier, more complex setup | ⚠️ Consider for scale |
| **Kafka** | High throughput, persistent, replay | Overkill for this scale, complex | ⚠️ Consider for enterprise |

### Trade-offs

**Why Redis over RabbitMQ?**
- **Simplicity:** Redis is simpler to deploy and operate
- **Speed:** Sub-millisecond latency for our use case
- **Acceptable risk:** Webhook redelivery covers lost events
- **Scale:** Handles 10K+ events/sec (sufficient for most use cases)

**Risks Accepted:**
- Events in Redis queue lost if Redis crashes before processing
- **Mitigation:** Authorize.Net redelivers webhooks after timeout
- **Mitigation:** Reconciliation job catches missed events after 24h

**When to Upgrade to RabbitMQ:**
- Processing >50K transactions/day
- Need guaranteed event delivery
- Require complex routing (multiple consumers)
- Need dead letter queues

## Decision 2: PostgreSQL for Transaction State

### Context
Payment transactions require:
- ACID guarantees (no lost money)
- Audit trails (compliance)
- Complex queries (reporting, reconciliation)
- Concurrent access (multiple workers)

### Decision
Use PostgreSQL with indexed transaction table.

### Alternatives Considered

| Approach | Pros | Cons | Decision |
|----------|------|------|----------|
| **In-Memory (Dict)** | Fast, simple | Lost on restart, no audit trail | ❌ Rejected |
| **SQLite** | Simple, file-based | No concurrent writes, limited scale | ❌ Rejected |
| **PostgreSQL** | ACID, scalable, rich queries | Requires separate service | ✅ **Selected** |
| **MongoDB** | Flexible schema, horizontal scale | No ACID (older versions), overkill | ⚠️ Consider for scale |
| **DynamoDB** | Serverless, auto-scale | Vendor lock-in, complex queries | ⚠️ Consider for AWS |

### Trade-offs

**Why PostgreSQL?**
- **ACID guarantees:** Critical for financial data
- **Mature:** Battle-tested for 25+ years
- **Rich queries:** Supports complex reconciliation logic
- **Indexing:** Fast lookups by transaction_id, status, date
- **Open source:** No vendor lock-in

**Risks Accepted:**
- Single point of failure (without replication)
- **Mitigation:** Use managed PostgreSQL (RDS, Cloud SQL) in production
- **Mitigation:** Daily backups with point-in-time recovery

**Schema Design:**
```sql
CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    reference_id VARCHAR(255) UNIQUE NOT NULL,  -- Our UUID
    authnet_transaction_id VARCHAR(255),        -- Gateway ID
    status VARCHAR(50) NOT NULL,                -- Lifecycle state
    transaction_type VARCHAR(50) NOT NULL,
    amount FLOAT NOT NULL,
    card_last_four VARCHAR(4),
    response_code VARCHAR(10),
    auth_code VARCHAR(50),
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_reference_id ON transactions(reference_id);
CREATE INDEX idx_authnet_transaction_id ON transactions(authnet_transaction_id);
CREATE INDEX idx_status ON transactions(status);
CREATE INDEX idx_status_created ON transactions(status, created_at);
```

**Indexing Strategy:**
- `reference_id`: Client lookups (UUID from API response)
- `authnet_transaction_id`: Webhook processing (gateway ID)
- `status`: Reconciliation queries (find PENDING)
- `status + created_at`: Composite for time-based queries

## Decision 3: Idempotent Webhook Processing

### Context
Webhooks can be delivered:
- Multiple times (network retries)
- Out of order (authorization before capture)
- After long delays (minutes to hours)

### Decision
Store webhook events with unique `event_id` before processing.

### Implementation

```python
# 1. Receive webhook
webhook_event = WebhookEvent(
    event_id=payload["webhookId"],  # Unique from Authorize.Net
    event_type=payload["eventType"],
    payload=json.dumps(payload),
    processed=0
)

# 2. Check for duplicate (idempotent)
existing = db.query(WebhookEvent).filter_by(event_id=event_id).first()
if existing:
    return {"status": "already_processed"}

# 3. Store and queue
db.add(webhook_event)
publish_event("webhook.received", payload)
```

### Trade-offs

**Why Store Before Processing?**
- **Idempotency:** Prevents duplicate processing
- **Audit trail:** All webhooks logged
- **Replay:** Can reprocess failed events
- **Debugging:** Inspect raw webhook payloads

**Cost:**
- Extra database write per webhook
- Storage grows over time
- **Mitigation:** Archive old webhooks (>90 days) to cold storage

## Decision 4: Retry Logic with Exponential Backoff

### Context
Payment API calls can fail due to:
- Network timeouts
- Gateway downtime (rare)
- Rate limiting
- Transient errors

### Decision
Retry transient failures with exponential backoff, never retry business failures.

### Implementation

```python
def _execute_transaction(self, request, max_retries=3):
    for attempt in range(max_retries + 1):
        try:
            response = controller.execute()
            return response
        except Exception as e:
            if self._is_retryable(e) and attempt < max_retries:
                delay = min(1.0 * (2 ** attempt), 10.0)  # 1s, 2s, 4s, 8s
                time.sleep(delay)
                continue
            raise
```

### Retryable vs Non-Retryable

| Error Type | Retryable? | Reason |
|------------|------------|--------|
| Network timeout | ✅ Yes | Transient network issue |
| Connection refused | ✅ Yes | Gateway temporarily down |
| 500 Internal Server Error | ✅ Yes | Gateway transient error |
| 503 Service Unavailable | ✅ Yes | Gateway overloaded |
| 400 Bad Request | ❌ No | Invalid input (won't change) |
| 401 Unauthorized | ❌ No | Invalid credentials |
| Card declined | ❌ No | Business logic failure |
| Insufficient funds | ❌ No | Customer issue |

### Trade-offs

**Why Exponential Backoff?**
- **Reduces load:** Gives gateway time to recover
- **Increases success:** Transient errors often resolve quickly
- **Prevents storms:** Avoids overwhelming gateway with retries

**Risks:**
- Increased latency (up to 15s for 3 retries)
- **Mitigation:** Return 202 Accepted for async processing
- **Mitigation:** Use webhooks for final status

**Why Cap at 3 Retries?**
- Balance between reliability and latency
- Most transient errors resolve within 3 attempts
- Longer retries should be async (reconciliation job)

## Decision 5: Reconciliation Job for Eventual Consistency

### Context
Despite retries and webhooks, transactions can get stuck:
- Webhook never delivered (rare gateway bug)
- Worker crashed during processing
- Network partition during critical window

### Decision
Run hourly reconciliation job to query gateway for actual status.

### Implementation

```python
def reconcile_pending_transactions(max_age_hours=24):
    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
    
    pending = db.query(Transaction).filter(
        Transaction.status == "pending",
        Transaction.created_at < cutoff
    ).all()
    
    for txn in pending:
        # Query Authorize.Net Transaction Details API
        actual_status = query_gateway(txn.authnet_transaction_id)
        
        # Update local state to match gateway
        txn.status = actual_status
        db.commit()
```

### Trade-offs

**Why Hourly?**
- Balance between freshness and API cost
- Most transactions resolve within minutes (via webhook)
- Hourly catches edge cases without excessive API calls

**Why 24h Threshold?**
- Gives webhooks ample time to arrive
- Avoids querying recent transactions unnecessarily
- Authorize.Net webhooks typically arrive within seconds

**API Cost:**
- 1 API call per stuck transaction
- Typical: <10 calls/hour (well within limits)
- Worst case: 1000 calls/hour (still acceptable)

**When to Increase Frequency:**
- High transaction volume (>10K/day)
- Critical SLA requirements (<1h resolution)
- Frequent webhook delivery issues

## Decision 6: Separate Worker Process

### Context
Webhook processing should not block API responses.

### Decision
Run event processor as separate container.

### Alternatives Considered

| Approach | Pros | Cons | Decision |
|----------|------|------|----------|
| **Process in API** | Simple, no extra service | Blocks API, no scaling | ❌ Rejected |
| **Background threads** | Same process, shared memory | Limited by GIL, hard to scale | ❌ Rejected |
| **Separate worker** | Independent scaling, fault isolation | Extra service to manage | ✅ **Selected** |
| **Serverless (Lambda)** | Auto-scale, pay-per-use | Cold starts, vendor lock-in | ⚠️ Consider for AWS |

### Trade-offs

**Why Separate Worker?**
- **Fault isolation:** Worker crash doesn't affect API
- **Independent scaling:** Scale workers based on queue depth
- **Resource allocation:** Workers can use more CPU/memory
- **Deployment:** Deploy worker changes without API downtime

**Operational Complexity:**
- Extra container to monitor
- **Mitigation:** Health checks and auto-restart
- **Mitigation:** Shared codebase (same Docker image)

**Scaling Strategy:**
```bash
# Scale workers based on queue depth
if redis_queue_depth > 1000:
    docker-compose up -d --scale worker=5
```

## Decision 7: Correlation IDs for Request Tracing

### Context
Debugging distributed systems requires tracing requests across services.

### Decision
Generate correlation ID for each API request, propagate through logs.

### Implementation

```python
# Middleware generates correlation ID
correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())

# All logs include correlation ID
logger.info("Processing purchase", extra={"correlation_id": correlation_id})

# Stored in database
transaction.reference_id = correlation_id
```

### Trade-offs

**Benefits:**
- Trace request through API → Database → Worker → Webhook
- Debug production issues without reproducing
- Correlate logs across services

**Cost:**
- Extra UUID generation per request (negligible)
- Extra column in database (36 bytes per transaction)

## Summary: When to Revisit These Decisions

| Decision | Revisit When | Upgrade To |
|----------|--------------|------------|
| Redis queue | >50K txn/day or need guarantees | RabbitMQ or Kafka |
| PostgreSQL | >1M txn/day or need horizontal scale | Sharded PostgreSQL or DynamoDB |
| Hourly reconciliation | >10K stuck txn/hour | Real-time reconciliation |
| 3 retry attempts | >10% transient failures | Adaptive retry with circuit breaker |
| Single worker | Queue depth consistently >1000 | Auto-scaling worker pool |

## AI Collaboration Notes

These decisions were made through iterative discussion with AI, exploring:
- Trade-offs between simplicity and reliability
- Cost vs benefit of each component
- Failure modes and mitigation strategies
- Production operational concerns
- Compliance and security requirements

Key insights from AI collaboration:
1. **Start simple, scale when needed** (Redis before Kafka)
2. **Idempotency is non-negotiable** for payment systems
3. **Eventual consistency is acceptable** with proper reconciliation
4. **Observability is critical** (correlation IDs, metrics, logs)
5. **Failure recovery > failure prevention** (webhooks + reconciliation)
