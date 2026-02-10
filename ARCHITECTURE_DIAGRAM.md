# System Architecture Diagram

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          CLIENT APPLICATION                              │
│                    (Browser, Mobile App, Backend)                        │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             │ HTTPS
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         FASTAPI REST API                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                  │
│  │   Purchase   │  │  Authorize   │  │   Capture    │                  │
│  │   Endpoint   │  │   Endpoint   │  │   Endpoint   │                  │
│  └──────────────┘  └──────────────┘  └──────────────┘                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                  │
│  │    Refund    │  │     Void     │  │  Webhooks    │                  │
│  │   Endpoint   │  │   Endpoint   │  │   Endpoint   │                  │
│  └──────────────┘  └──────────────┘  └──────────────┘                  │
└────────────┬────────────────────────────────┬──────────────────────────┘
             │                                 │
             │ Sync API Call                   │ Async Webhook
             ▼                                 ▼
┌─────────────────────────┐         ┌─────────────────────────┐
│   AUTHORIZE.NET         │         │   WEBHOOK EVENTS        │
│   PAYMENT GATEWAY       │         │   (Idempotent Store)    │
│                         │         │                         │
│  • Authorization        │         │  • event_id (unique)    │
│  • Capture              │         │  • event_type           │
│  • Refund               │         │  • payload              │
│  • Void                 │         │  • processed flag       │
└─────────────────────────┘         └────────┬────────────────┘
             │                                │
             │                                │ Publish Event
             ▼                                ▼
┌─────────────────────────┐         ┌─────────────────────────┐
│   POSTGRESQL DATABASE   │         │    REDIS EVENT QUEUE    │
│   (Transaction State)   │         │   (Async Processing)    │
│                         │         │                         │
│  • transactions         │         │  • payment_events       │
│  • webhook_events       │         │  • FIFO queue           │
│  • ACID guarantees      │         │  • Sub-ms latency       │
│  • Indexed queries      │         └────────┬────────────────┘
└────────┬────────────────┘                  │
         │                                    │ Consume Events
         │                                    ▼
         │                          ┌─────────────────────────┐
         │                          │   EVENT WORKER          │
         │                          │   (Async Processor)     │
         │                          │                         │
         │                          │  • Process webhooks     │
         │                          │  • Update transactions  │
         │                          │  • Retry on failure     │
         │                          └────────┬────────────────┘
         │                                   │
         │ Update Status                     │ Update Status
         └───────────────────────────────────┘
                             │
                             │ Hourly Reconciliation
                             ▼
                  ┌─────────────────────────┐
                  │  RECONCILIATION JOB     │
                  │  (Cron Container)       │
                  │                         │
                  │  • Find stuck txns      │
                  │  • Query gateway        │
                  │  • Update local state   │
                  │  • Retry failed txns    │
                  └─────────────────────────┘
```

## Request Flow: Synchronous Purchase

```
1. Client Request
   │
   ├─▶ POST /purchase
   │   {amount: 10.00, card_number: "4111...", ...}
   │
2. API Processing
   │
   ├─▶ Generate correlation_id (UUID)
   │
   ├─▶ Save to DB: status=PROCESSING
   │   └─▶ transactions table
   │
   ├─▶ Call Authorize.Net API
   │   └─▶ authCaptureTransaction
   │       ├─▶ Success: Get authnet_transaction_id
   │       └─▶ Failure: Get error message
   │
   ├─▶ Update DB: status=CAPTURED/FAILED
   │   └─▶ Store authnet_transaction_id
   │
3. API Response
   │
   └─▶ Return to client
       {
         "success": true,
         "transaction_id": "60123456789",
         "reference_id": "550e8400-e29b-...",
         "authnet_transaction_id": "60123456789"
       }
```

## Request Flow: Async Webhook Processing

```
1. Authorize.Net Event
   │
   ├─▶ Payment captured/refunded/voided
   │
2. Webhook Delivery
   │
   ├─▶ POST /webhooks/authnet
   │   {
   │     "webhookId": "abc123",
   │     "eventType": "net.authorize.payment.capture.created",
   │     "payload": {"id": "60123456789"}
   │   }
   │
3. Webhook Endpoint
   │
   ├─▶ Verify signature (HMAC-SHA512)
   │
   ├─▶ Check for duplicate (idempotent)
   │   └─▶ Query webhook_events by event_id
   │       ├─▶ Exists: Return "already_processed"
   │       └─▶ New: Continue
   │
   ├─▶ Store webhook event
   │   └─▶ webhook_events table
   │       └─▶ processed=0
   │
   ├─▶ Publish to Redis queue
   │   └─▶ RPUSH payment_events
   │
4. Event Worker (Async)
   │
   ├─▶ BLPOP payment_events (blocking)
   │
   ├─▶ Process event
   │   ├─▶ Extract transaction_id
   │   ├─▶ Determine status from event_type
   │   └─▶ Update transactions table
   │       └─▶ status=CAPTURED/REFUNDED/VOIDED
   │
   ├─▶ Mark webhook as processed
   │   └─▶ webhook_events.processed=1
   │
5. Client Query (Optional)
   │
   └─▶ GET /transactions/{reference_id}
       └─▶ Returns updated status
```

## Failure Recovery Flow

```
Scenario: API Timeout During Purchase
─────────────────────────────────────

1. Client Request
   │
   ├─▶ POST /purchase
   │
2. API Processing
   │
   ├─▶ Save to DB: status=PROCESSING
   │
   ├─▶ Call Authorize.Net API
   │   └─▶ Network timeout (no response)
   │
   ├─▶ Retry with exponential backoff
   │   ├─▶ Attempt 1: Wait 1s, retry
   │   ├─▶ Attempt 2: Wait 2s, retry
   │   └─▶ Attempt 3: Wait 4s, retry
   │       └─▶ All failed
   │
   ├─▶ Update DB: status=PENDING
   │   └─▶ (Not FAILED, might succeed)
   │
3. API Response
   │
   └─▶ Return 500 error to client
       {
         "error": "Transaction timeout",
         "reference_id": "550e8400-...",
         "message": "Use reference_id to check status"
       }

4. Recovery Path A: Webhook Arrives
   │
   ├─▶ Authorize.Net sends webhook
   │   └─▶ (Transaction actually succeeded)
   │
   ├─▶ Worker processes webhook
   │   └─▶ Updates status=CAPTURED
   │
   └─▶ Client queries status
       └─▶ GET /transactions/{reference_id}
           └─▶ Returns status=CAPTURED ✓

5. Recovery Path B: Reconciliation
   │
   ├─▶ Transaction stuck in PENDING for >24h
   │
   ├─▶ Reconciliation job runs (hourly)
   │   ├─▶ Query Authorize.Net Transaction Details API
   │   └─▶ Get actual status
   │
   ├─▶ Update DB to match gateway
   │   └─▶ status=CAPTURED/FAILED
   │
   └─▶ Client queries status
       └─▶ GET /transactions/{reference_id}
           └─▶ Returns actual status ✓
```

## Data Flow: Transaction Lifecycle

```
┌─────────────┐
│  PENDING    │  Initial state when transaction created
└──────┬──────┘
       │
       ├─▶ Authorization successful
       │
┌──────▼──────┐
│ AUTHORIZED  │  Funds reserved, not captured
└──────┬──────┘
       │
       ├─▶ Capture called
       │
┌──────▼──────┐
│  CAPTURED   │  Funds transferred (final state)
└──────┬──────┘
       │
       ├─▶ Refund called
       │
┌──────▼──────┐
│  REFUNDED   │  Funds returned (final state)
└─────────────┘

Alternative paths:
┌─────────────┐
│  PENDING    │
└──────┬──────┘
       │
       ├─▶ Authorization failed
       │
┌──────▼──────┐
│   FAILED    │  Transaction declined (final state)
└─────────────┘

┌─────────────┐
│ AUTHORIZED  │
└──────┬──────┘
       │
       ├─▶ Void called (same day)
       │
┌──────▼──────┐
│   VOIDED    │  Transaction cancelled (final state)
└─────────────┘
```

## Service Dependencies

```
┌─────────────┐
│   API       │  Depends on: postgres, redis
└──────┬──────┘
       │
       ├─▶ postgres (required)
       │   └─▶ Transaction persistence
       │
       └─▶ redis (required)
           └─▶ Event queue

┌─────────────┐
│   Worker    │  Depends on: postgres, redis
└──────┬──────┘
       │
       ├─▶ postgres (required)
       │   └─▶ Update transaction status
       │
       └─▶ redis (required)
           └─▶ Consume events

┌─────────────┐
│Reconciliation│ Depends on: postgres
└──────┬──────┘
       │
       └─▶ postgres (required)
           └─▶ Query and update transactions

┌─────────────┐
│ Streamlit   │  Depends on: api
└──────┬──────┘
       │
       └─▶ api (required)
           └─▶ HTTP requests
```

## Scaling Strategy

```
Low Traffic (<1K txn/day)
─────────────────────────
┌─────┐  ┌─────┐  ┌─────┐
│ API │  │Redis│  │ DB  │
│ x1  │  │ x1  │  │ x1  │
└─────┘  └─────┘  └─────┘
┌─────┐
│Work │
│ x1  │
└─────┘

Medium Traffic (1K-50K txn/day)
────────────────────────────────
┌─────┐  ┌─────┐  ┌─────┐
│ API │  │Redis│  │ DB  │
│ x3  │  │ x1  │  │ x1  │
└─────┘  └─────┘  └─────┘
┌─────┐
│Work │
│ x3  │
└─────┘

High Traffic (>50K txn/day)
───────────────────────────
┌─────┐  ┌─────┐  ┌─────┐
│ API │  │Redis│  │ DB  │
│ x10 │  │Clust│  │Repl │
└─────┘  └─────┘  └─────┘
┌─────┐
│Work │
│ x10 │
└─────┘
+ Load Balancer
+ RabbitMQ (replace Redis)
+ Database sharding
```

## Monitoring Points

```
┌─────────────────────────────────────────────────────────┐
│                    MONITORING LAYER                      │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  API Metrics:                                            │
│  • Request rate (req/s)                                  │
│  • Error rate (%)                                        │
│  • Latency (p50, p95, p99)                               │
│  • Active connections                                    │
│                                                          │
│  Database Metrics:                                       │
│  • Connection pool usage                                 │
│  • Query latency                                         │
│  • Transaction count by status                           │
│  • Pending transactions >24h                             │
│                                                          │
│  Queue Metrics:                                          │
│  • Queue depth (events waiting)                          │
│  • Processing rate (events/s)                            │
│  • Failed events                                         │
│                                                          │
│  Worker Metrics:                                         │
│  • Events processed                                      │
│  • Processing latency                                    │
│  • Retry count                                           │
│                                                          │
│  Business Metrics:                                       │
│  • Transaction success rate                              │
│  • Average transaction amount                            │
│  • Refund rate                                           │
│  • Fraud detection rate                                  │
│                                                          │
└─────────────────────────────────────────────────────────┘
```
