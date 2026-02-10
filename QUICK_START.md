# Quick Start Guide - Production-Ready Payment System

## What's New? 🚀

This payment system is now **production-ready** with:

✅ **Persistent Database** - PostgreSQL for transaction state  
✅ **Async Webhooks** - Event-driven architecture with Redis  
✅ **Failure Recovery** - Automatic retry and reconciliation  
✅ **Complete Infrastructure** - 6-service Docker stack  
✅ **Production Docs** - Operations guide and architecture decisions  

## 5-Minute Quick Start

### 1. Start All Services

```bash
# Clone and navigate to project
cd payment-processing-system

# Start complete stack (6 services)
docker-compose up -d

# Verify all services are healthy
docker-compose ps
```

**Expected Output:**
```
NAME                    STATUS              PORTS
payment-api             Up (healthy)        0.0.0.0:8000->8000/tcp
payment-postgres        Up (healthy)        0.0.0.0:5432->5432/tcp
payment-redis           Up (healthy)        0.0.0.0:6379->6379/tcp
payment-worker          Up                  
payment-reconciliation  Up                  
payment-streamlit       Up (healthy)        0.0.0.0:8501->8501/tcp
```

### 2. Test Basic Transaction

```bash
# Create a purchase
curl -X POST http://localhost:8000/purchase \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'
```

**Expected Response:**
```json
{
  "status": "success",
  "data": {
    "success": true,
    "transaction_id": "60123456789",
    "reference_id": "550e8400-e29b-41d4-a716-446655440000",
    "authnet_transaction_id": "60123456789",
    "response_code": "1",
    "message": "This transaction has been approved.",
    "auth_code": "ABC123"
  }
}
```

### 3. Query Transaction Status

```bash
# Use reference_id from previous response
curl http://localhost:8000/transactions/550e8400-e29b-41d4-a716-446655440000
```

**Expected Response:**
```json
{
  "reference_id": "550e8400-e29b-41d4-a716-446655440000",
  "authnet_transaction_id": "60123456789",
  "status": "captured",
  "transaction_type": "purchase",
  "amount": 10.0,
  "card_last_four": "1111",
  "response_code": "1",
  "auth_code": "ABC123",
  "created_at": "2024-01-15T10:30:00",
  "updated_at": "2024-01-15T10:30:01"
}
```

### 4. Test Webhook Processing

```bash
# Send test webhook
curl -X POST http://localhost:8000/webhooks/authnet \
  -H "Content-Type: application/json" \
  -d '{
    "webhookId": "test-webhook-123",
    "eventType": "net.authorize.payment.capture.created",
    "payload": {
      "id": "60123456789"
    }
  }'

# Check webhook was processed
curl http://localhost:8000/webhooks/events/test-webhook-123
```

### 5. Access Web UI

Open browser: http://localhost:8501

The Streamlit UI provides a user-friendly interface for all payment operations.

## Key Endpoints

### Payment Operations
- `POST /purchase` - Authorize and capture in one step
- `POST /authorize` - Authorize only (capture later)
- `POST /capture` - Capture previously authorized transaction
- `POST /refund` - Refund a captured transaction
- `POST /void` - Cancel a transaction (same day)

### Transaction Queries
- `GET /transactions/{reference_id}` - Get transaction details
- `GET /transactions?status=pending` - List transactions by status

### Webhooks
- `POST /webhooks/authnet` - Receive Authorize.Net webhooks
- `GET /webhooks/events/{event_id}` - Query webhook event status

### System
- `GET /health` - Health check
- `GET /metrics` - System metrics
- `GET /docs` - Interactive API documentation (Swagger)

## Architecture Overview

```
Client → API → Authorize.Net Gateway
         ↓           ↓
    PostgreSQL ← Webhooks
         ↓           ↓
    Redis Queue → Worker
         ↓
  Reconciliation Job (hourly)
```

**6 Services:**
1. **API** - FastAPI REST endpoints
2. **PostgreSQL** - Transaction persistence
3. **Redis** - Event queue for async processing
4. **Worker** - Processes webhooks asynchronously
5. **Reconciliation** - Hourly job to catch missed events
6. **Streamlit** - Web UI

## Common Use Cases

### Use Case 1: Immediate Payment

```bash
# One-step purchase (authorize + capture)
curl -X POST http://localhost:8000/purchase \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 25.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'
```

### Use Case 2: Two-Step Payment (Authorize, then Capture)

```bash
# Step 1: Authorize (reserve funds)
curl -X POST http://localhost:8000/authorize \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 50.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'

# Response includes authnet_transaction_id: "60123456789"

# Step 2: Capture (charge the card)
curl -X POST http://localhost:8000/capture \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "60123456789",
    "amount": 50.00
  }'
```

### Use Case 3: Refund

```bash
# Refund a captured transaction
curl -X POST http://localhost:8000/refund \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "60123456789",
    "amount": 50.00,
    "card_number": "4111111111111111"
  }'
```

### Use Case 4: Void (Same Day Cancellation)

```bash
# Void a transaction (before settlement)
curl -X POST http://localhost:8000/void \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "60123456789"
  }'
```

### Use Case 5: Idempotent Retry

```bash
# Use Idempotency-Key to safely retry
curl -X POST http://localhost:8000/purchase \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: my-unique-key-123" \
  -d '{
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'

# Retry with same key (returns cached response)
curl -X POST http://localhost:8000/purchase \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: my-unique-key-123" \
  -d '{
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'
```

## Monitoring & Debugging

### Check Service Health

```bash
# API health
curl http://localhost:8000/health

# Database connection
docker exec payment-postgres pg_isready -U payment_user

# Redis connection
docker exec payment-redis redis-cli ping
```

### View Logs

```bash
# API logs
docker logs payment-api -f

# Worker logs (webhook processing)
docker logs payment-worker -f

# Reconciliation logs
docker logs payment-reconciliation -f

# All logs
docker-compose logs -f
```

### Query Database

```bash
# Connect to database
docker exec -it payment-postgres psql -U payment_user -d payment_db

# Query transactions
SELECT reference_id, status, amount, created_at 
FROM transactions 
ORDER BY created_at DESC 
LIMIT 10;

# Count by status
SELECT status, COUNT(*) 
FROM transactions 
GROUP BY status;

# Find pending transactions
SELECT * FROM transactions 
WHERE status = 'pending' 
AND created_at < NOW() - INTERVAL '1 hour';
```

### Check Redis Queue

```bash
# Queue depth
docker exec payment-redis redis-cli LLEN payment_events

# View queue contents (first 10)
docker exec payment-redis redis-cli LRANGE payment_events 0 9
```

## Test Cards (Sandbox)

**Visa:**
- `4111111111111111` (most common)
- `4007000000027`

**Mastercard:**
- `5424000000000015`

**American Express:**
- `370000000000002`

**Expiration:** Any future date (e.g., `1225` = Dec 2025)  
**CVV:** Any 3-digit number (e.g., `123`)

## Troubleshooting

### Issue: Services won't start

```bash
# Check Docker is running
docker --version

# Check ports are available
netstat -an | findstr "8000 8501 5432 6379"

# Restart services
docker-compose down
docker-compose up -d
```

### Issue: Transaction stuck in PENDING

```bash
# Check worker is running
docker ps | findstr worker

# Check worker logs for errors
docker logs payment-worker --tail 50

# Run reconciliation manually
docker exec payment-reconciliation python reconciliation.py
```

### Issue: Webhook not processing

```bash
# Check Redis queue
docker exec payment-redis redis-cli LLEN payment_events

# Restart worker
docker restart payment-worker

# Check webhook events table
docker exec -it payment-postgres psql -U payment_user -d payment_db \
  -c "SELECT * FROM webhook_events WHERE processed = 0;"
```

## Next Steps

### For Development
1. Read `ARCHITECTURE_DIAGRAM.md` - Visual system overview
2. Read `ARCHITECTURE_DECISIONS.md` - Design choices and trade-offs
3. Explore API docs: http://localhost:8000/docs

### For Production
1. Read `PRODUCTION_OPERATIONS.md` - Complete operations guide
2. Configure Authorize.Net webhooks (see guide)
3. Set production credentials in `.env`
4. Enable SSL/TLS
5. Set up monitoring and alerts
6. Complete production checklist

## Documentation Index

| Document | Purpose |
|----------|---------|
| `README.md` | Project overview and basic setup |
| `QUICK_START.md` | This file - 5-minute getting started |
| `IMPROVEMENTS.md` | Summary of all improvements made |
| `ARCHITECTURE_DIAGRAM.md` | Visual system architecture |
| `ARCHITECTURE_DECISIONS.md` | Design decisions and trade-offs |
| `PRODUCTION_OPERATIONS.md` | Complete production operations guide |

## Support

### Common Questions

**Q: How do I know if a transaction succeeded?**  
A: Check the `success` field in the response. Also query `/transactions/{reference_id}` for current status.

**Q: What if the API times out?**  
A: Use the `reference_id` to query transaction status. The system will automatically reconcile via webhooks or hourly job.

**Q: Can I retry a failed transaction?**  
A: Yes, use the `Idempotency-Key` header to safely retry. Same key returns cached response.

**Q: How do I test webhooks locally?**  
A: Use the test webhook endpoint (see "Test Webhook Processing" above). For real webhooks, use ngrok or similar tunnel.

**Q: Where are transactions stored?**  
A: PostgreSQL database. Data persists across restarts. Use `/transactions` endpoints to query.

### Getting Help

- **API Documentation:** http://localhost:8000/docs
- **Authorize.Net Docs:** https://developer.authorize.net/
- **GitHub Issues:** [Your repo URL]
- **Production Support:** See `PRODUCTION_OPERATIONS.md`

## Success! 🎉

You now have a **production-ready payment processing system** with:

✅ Persistent transaction storage  
✅ Async webhook processing  
✅ Automatic failure recovery  
✅ Complete monitoring and observability  
✅ Production-grade documentation  

**Ready to process payments at scale!**
