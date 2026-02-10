# Production Operations Guide

## Architecture Overview

This payment system is designed as a **distributed, event-driven architecture** for production reliability:

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐
│   Client    │─────▶│  FastAPI     │─────▶│ Authorize.  │
│             │◀─────│  (Sync API)  │◀─────│ Net Gateway │
└─────────────┘      └──────────────┘      └─────────────┘
                            │                      │
                            ▼                      │
                     ┌──────────────┐              │
                     │  PostgreSQL  │              │
                     │  (State)     │              │
                     └──────────────┘              │
                            │                      │
                            │                      ▼
                     ┌──────────────┐      ┌─────────────┐
                     │    Redis     │◀─────│  Webhooks   │
                     │  (Events)    │      │  (Async)    │
                     └──────────────┘      └─────────────┘
                            │
                            ▼
                     ┌──────────────┐
                     │Event Worker  │
                     │(Async Proc.) │
                     └──────────────┘
```

## Key Components

### 1. Transaction State Management

**Database Schema:**
- `transactions` table: Persistent storage for all payment transactions
- Indexed by: `reference_id`, `authnet_transaction_id`, `status`, `created_at`
- Tracks full lifecycle: PENDING → AUTHORIZED → CAPTURED → FAILED/VOIDED/REFUNDED

**Why This Matters:**
- Survives application restarts
- Enables audit trails
- Supports reconciliation
- Required for PCI compliance

### 2. Async Webhook Processing

**Webhook Endpoint:** `POST /webhooks/authnet`

**Supported Events:**
- `net.authorize.payment.authorization.created`
- `net.authorize.payment.capture.created`
- `net.authorize.payment.refund.created`
- `net.authorize.payment.void.created`
- `net.authorize.payment.fraud.declined`

**Processing Flow:**
1. Webhook received → Signature verified
2. Event stored in `webhook_events` table (idempotent)
3. Event published to Redis queue
4. Worker processes event asynchronously
5. Transaction state updated in database

**Idempotency:**
- Each webhook has unique `event_id`
- Duplicate webhooks are detected and ignored
- Safe to retry webhook delivery

### 3. Event-Driven Architecture

**Redis Queue:**
- Decouples webhook receipt from processing
- Enables horizontal scaling of workers
- Provides retry buffer for failed processing

**Event Worker:**
- Runs as separate container (`payment-worker`)
- Consumes events from Redis queue
- Updates transaction state based on webhook events
- Implements retry logic for transient failures

### 4. Reconciliation & Recovery

**Reconciliation Job:**
- Runs hourly via cron container
- Identifies stale PENDING transactions (>24h)
- Queries Authorize.Net for actual status
- Updates local state to match gateway
- Marks abandoned transactions as FAILED after 7 days

**Retry Logic:**
- Failed transactions retried up to 3 times
- Exponential backoff: 1s → 2s → 4s → 8s
- Only retries transient errors (network, timeout, 5xx)
- Never retries business failures (declined, invalid card)

## Deployment

### Prerequisites
- Docker & Docker Compose
- Authorize.Net Sandbox/Production credentials
- SSL certificate (production)

### Environment Variables

```bash
# Authorize.Net
AUTHNET_API_LOGIN_ID=your_api_login_id
AUTHNET_TRANSACTION_KEY=your_transaction_key
AUTHNET_SANDBOX=False  # Set to False for production

# Database
DATABASE_URL=postgresql://user:pass@postgres:5432/payment_db

# Redis
REDIS_URL=redis://redis:6379/0

# Webhook Security
WEBHOOK_SECRET=your_webhook_signature_key
```

### Start Services

```bash
# Development
docker-compose up -d

# Production (with resource limits)
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Service Health Checks

```bash
# API Health
curl http://localhost:8000/health

# Database Connection
docker exec payment-postgres pg_isready -U payment_user

# Redis Connection
docker exec payment-redis redis-cli ping

# Worker Status
docker logs payment-worker --tail 50
```

## Webhook Setup

### Configure Authorize.Net Webhooks

1. Log into Authorize.Net Merchant Interface
2. Navigate to **Account → Webhooks**
3. Add webhook endpoint: `https://your-domain.com/webhooks/authnet`
4. Select events:
   - Payment Authorization Created
   - Payment Capture Created
   - Payment Refund Created
   - Payment Void Created
   - Payment Fraud Declined
5. Copy **Signature Key** → Set as `WEBHOOK_SECRET` env var

### Test Webhook Delivery

```bash
# Simulate webhook (development)
curl -X POST http://localhost:8000/webhooks/authnet \
  -H "Content-Type: application/json" \
  -d '{
    "webhookId": "test-123",
    "eventType": "net.authorize.payment.authorization.created",
    "payload": {
      "id": "60123456789"
    }
  }'

# Check event processing
curl http://localhost:8000/webhooks/events/test-123
```

## Failure Recovery

### Scenario 1: API Timeout During Purchase

**What Happens:**
1. Client calls `POST /purchase`
2. Request sent to Authorize.Net
3. Network timeout (no response)
4. Transaction saved as PENDING in database
5. Client receives 500 error

**Recovery:**
1. Webhook arrives later with actual result
2. Worker processes webhook → Updates transaction to CAPTURED/FAILED
3. Reconciliation job catches any missed webhooks after 24h

**Client Action:**
- Use `Idempotency-Key` header to safely retry
- Query transaction status: `GET /transactions/{reference_id}`

### Scenario 2: Webhook Processing Failure

**What Happens:**
1. Webhook received and stored
2. Worker crashes during processing
3. Event remains in Redis queue

**Recovery:**
1. Worker restarts and reprocesses event
2. Idempotent processing prevents duplicate updates
3. Retry count tracked in `webhook_events` table

### Scenario 3: Database Unavailable

**What Happens:**
1. API cannot persist transaction
2. Request fails immediately
3. No transaction created at Authorize.Net

**Recovery:**
- Client retries with same `Idempotency-Key`
- Database restored → Normal processing resumes

### Scenario 4: Stale Pending Transactions

**What Happens:**
1. Transaction stuck in PENDING (webhook never arrived)
2. Reconciliation job runs hourly

**Recovery:**
1. Job queries Authorize.Net Transaction Details API
2. Updates local state to match gateway
3. Marks as FAILED if >7 days old

## Monitoring & Observability

### Key Metrics

```bash
# Transaction metrics
curl http://localhost:8000/metrics

# Database query
docker exec payment-postgres psql -U payment_user -d payment_db -c \
  "SELECT status, COUNT(*) FROM transactions GROUP BY status;"

# Webhook processing lag
docker exec payment-postgres psql -U payment_user -d payment_db -c \
  "SELECT COUNT(*) FROM webhook_events WHERE processed = 0;"

# Redis queue depth
docker exec payment-redis redis-cli LLEN payment_events
```

### Logging

All services log with correlation IDs:
```bash
# API logs
docker logs payment-api -f

# Worker logs
docker logs payment-worker -f

# Reconciliation logs
docker logs payment-reconciliation -f
```

### Alerts (Recommended)

- Transaction failure rate >5%
- Pending transactions >1000
- Unprocessed webhooks >100
- Worker not processing events for >5 minutes
- Reconciliation job failed

## Load Testing

### Test Scenarios

```bash
# 1. Concurrent purchases (100 req/s)
ab -n 1000 -c 100 -p purchase.json -T application/json \
  http://localhost:8000/purchase

# 2. Webhook flood (1000 webhooks)
for i in {1..1000}; do
  curl -X POST http://localhost:8000/webhooks/authnet \
    -H "Content-Type: application/json" \
    -d "{\"webhookId\": \"test-$i\", ...}" &
done

# 3. Database failover
docker stop payment-postgres
# Wait 30s
docker start payment-postgres
```

### Expected Performance

- API latency: <200ms (p95)
- Webhook processing: <1s (p95)
- Database queries: <50ms (p95)
- Reconciliation: <5 minutes for 10K transactions

## Security Considerations

### PCI Compliance

- **Never log full card numbers** (only last 4 digits)
- **Use TLS 1.2+** for all API communication
- **Rotate credentials** every 90 days
- **Encrypt database** at rest
- **Audit all transactions** (immutable logs)

### Webhook Security

- **Verify signatures** on all webhooks
- **Use HTTPS** for webhook endpoints
- **Rate limit** webhook endpoint (100 req/min)
- **Validate event IDs** (prevent replay attacks)

### API Security

- **Require authentication** (API keys, OAuth)
- **Rate limit** API endpoints (1000 req/hour per client)
- **Validate all inputs** (Pydantic models)
- **Use idempotency keys** for all mutations

## Disaster Recovery

### Backup Strategy

```bash
# Database backup (daily)
docker exec payment-postgres pg_dump -U payment_user payment_db > backup.sql

# Restore
docker exec -i payment-postgres psql -U payment_user payment_db < backup.sql
```

### Failover Procedure

1. **Database Failure:**
   - Promote read replica to primary
   - Update `DATABASE_URL` in all services
   - Restart API and worker containers

2. **Redis Failure:**
   - Events lost in queue (acceptable)
   - Webhooks will be redelivered by Authorize.Net
   - Reconciliation job will catch missed events

3. **Complete System Failure:**
   - Restore database from backup
   - Restart all services
   - Run reconciliation job immediately
   - Verify transaction states match Authorize.Net

## Troubleshooting

### Issue: Transactions stuck in PENDING

**Diagnosis:**
```sql
SELECT * FROM transactions 
WHERE status = 'pending' 
AND created_at < NOW() - INTERVAL '1 hour';
```

**Solution:**
- Check webhook delivery in Authorize.Net dashboard
- Verify worker is running: `docker ps | grep worker`
- Check Redis queue: `docker exec payment-redis redis-cli LLEN payment_events`
- Run reconciliation manually: `docker exec payment-reconciliation python reconciliation.py`

### Issue: Webhook processing lag

**Diagnosis:**
```sql
SELECT COUNT(*) FROM webhook_events WHERE processed = 0;
```

**Solution:**
- Scale workers: `docker-compose up -d --scale worker=3`
- Check worker logs for errors
- Verify Redis connectivity

### Issue: High transaction failure rate

**Diagnosis:**
```sql
SELECT error_message, COUNT(*) 
FROM transactions 
WHERE status = 'failed' 
GROUP BY error_message;
```

**Solution:**
- Check Authorize.Net credentials
- Verify test card numbers (sandbox)
- Review error messages for patterns
- Check Authorize.Net service status

## Production Checklist

- [ ] SSL certificate installed
- [ ] Environment variables configured
- [ ] Database backups scheduled
- [ ] Monitoring alerts configured
- [ ] Webhook endpoint registered with Authorize.Net
- [ ] Load testing completed
- [ ] Disaster recovery plan documented
- [ ] PCI compliance audit passed
- [ ] Rate limiting enabled
- [ ] Logging aggregation configured (ELK, Datadog, etc.)
- [ ] Secrets rotated from defaults
- [ ] Health check endpoints verified
- [ ] Reconciliation job tested
- [ ] Worker scaling tested
- [ ] Database connection pooling tuned
- [ ] Redis persistence configured

## Support & Escalation

### Runbook

1. **Payment failures spike:**
   - Check Authorize.Net status page
   - Review recent deployments
   - Check database connection pool
   - Scale API containers if needed

2. **Webhook processing stopped:**
   - Restart worker: `docker restart payment-worker`
   - Check Redis connectivity
   - Verify webhook signature key

3. **Database performance degraded:**
   - Check slow query log
   - Analyze query plans
   - Add missing indexes
   - Scale database resources

### Contact

- **Authorize.Net Support:** https://support.authorize.net/
- **On-call Engineer:** [Your contact info]
- **Incident Management:** [Your ticketing system]
