# Advanced Payment Features - Specification Document

## Document Information
- **Version:** 1.0
- **Date:** December 2024
- **Status:** Specification Phase
- **Author:** Payment Integration Team

---

## Table of Contents
1. [Executive Summary](#executive-summary)
2. [Feature Overview](#feature-overview)
3. [Feature 1: Subscriptions / Recurring Billing](#feature-1-subscriptions--recurring-billing)
4. [Feature 2: Webhooks](#feature-2-webhooks)
5. [Feature 3: Distributed Tracing](#feature-3-distributed-tracing)
6. [Feature 4: Scalability Considerations](#feature-4-scalability-considerations)
7. [Feature 5: Compliance Considerations](#feature-5-compliance-considerations)
8. [Architecture Overview](#architecture-overview)
9. [Data Models](#data-models)
10. [API Specifications](#api-specifications)
11. [Implementation Phases](#implementation-phases)
12. [Testing Strategy](#testing-strategy)
13. [Risk Assessment](#risk-assessment)

---

## Executive Summary

This specification document outlines the requirements, architecture, and implementation approach for five advanced features to enhance the Authorize.Net payment integration application:

1. **Subscriptions/Recurring Billing** - Automated recurring payment processing
2. **Webhooks** - Asynchronous event handling for payment events
3. **Distributed Tracing** - End-to-end request tracking with correlation IDs
4. **Scalability** - Queue-based event processing for high-volume scenarios
5. **Compliance** - PCI DSS considerations, security, and audit requirements

### Goals
- Enable subscription-based business models
- Provide real-time payment event notifications
- Ensure full request traceability
- Support horizontal scaling
- Maintain compliance with payment industry standards

### Success Criteria
- Successful subscription creation and management
- Reliable webhook delivery and processing
- 100% request traceability with correlation IDs
- Ability to handle 1000+ concurrent requests
- Compliance with PCI DSS Level 1 requirements

---

## Feature Overview

### Current State
- ✅ Basic payment operations (Purchase, Authorize, Capture, Refund, Void)
- ✅ REST API with FastAPI
- ✅ Streamlit frontend
- ✅ UUID-based transaction tracking
- ✅ Authorize.Net SDK integration

### Target State
- ✅ Subscription management
- ✅ Recurring billing automation
- ✅ Webhook endpoints for payment events
- ✅ Correlation ID tracking across all operations
- ✅ Queue-based event processing
- ✅ Comprehensive audit logging
- ✅ PCI DSS compliant architecture

---

## Feature 1: Subscriptions / Recurring Billing

### 1.1 Requirements

#### Functional Requirements
1. **Subscription Creation**
   - Create subscriptions with billing intervals (daily, weekly, monthly, yearly)
   - Support trial periods
   - Support setup fees
   - Support discount codes/promotions

2. **Subscription Management**
   - Update subscription (amount, interval, next billing date)
   - Pause/resume subscriptions
   - Cancel subscriptions (immediate or end of period)
   - View subscription status and history

3. **Recurring Billing**
   - Automatic charge processing based on billing schedule
   - Retry logic for failed payments (configurable retry attempts)
   - Email notifications for payment failures
   - Grace period handling

4. **Subscription Lifecycle**
   - Active, Paused, Cancelled, Expired states
   - Automatic expiration handling
   - Renewal management

#### Technical Requirements
- Integrate with Authorize.Net Customer Information Manager (CIM) API
- Store subscription data in database (SQLite for MVP, PostgreSQL for production)
- Background job scheduler for recurring billing (Celery/APScheduler)
- Transaction history linked to subscriptions

### 1.2 Architecture

#### Components
```
Subscription Service
├── Subscription Manager (CRUD operations)
├── Billing Scheduler (recurring charge trigger)
├── Payment Processor (charge execution)
└── Notification Service (email/SMS alerts)
```

#### Data Flow
```
1. Create Subscription → Authorize.Net CIM Profile → Local DB
2. Scheduler → Check Due Subscriptions → Process Payment
3. Payment Result → Update Subscription → Send Notification
```

### 1.3 API Specifications

#### Endpoints
```
POST   /subscriptions                    Create subscription
GET    /subscriptions                    List subscriptions
GET    /subscriptions/{id}               Get subscription details
PUT    /subscriptions/{id}               Update subscription
POST   /subscriptions/{id}/pause         Pause subscription
POST   /subscriptions/{id}/resume        Resume subscription
POST   /subscriptions/{id}/cancel        Cancel subscription
GET    /subscriptions/{id}/history       Get billing history
POST   /subscriptions/{id}/retry-payment Retry failed payment
```

#### Request/Response Models
```python
# Create Subscription
{
  "customer_id": "string",
  "plan_name": "string",
  "amount": 99.99,
  "interval": "monthly",  # daily, weekly, monthly, yearly
  "start_date": "2024-01-01",
  "trial_days": 7,
  "setup_fee": 0.00,
  "billing_day": 1,  # Day of month for monthly/yearly
  "payment_profile_id": "string"  # Authorize.Net payment profile
}

# Subscription Response
{
  "subscription_id": "sub_xxx",
  "status": "active",
  "current_period_start": "2024-01-01",
  "current_period_end": "2024-02-01",
  "next_billing_date": "2024-02-01",
  "cancel_at_period_end": false
}
```

### 1.4 Implementation Approach

#### Phase 1: Core Subscription Management
- Database schema for subscriptions
- CRUD operations for subscriptions
- Authorize.Net CIM integration
- Basic subscription state management

#### Phase 2: Recurring Billing
- Background scheduler integration
- Payment processing for subscriptions
- Retry logic implementation
- Notification system

#### Phase 3: Advanced Features
- Trial periods
- Proration handling
- Discount codes
- Usage-based billing

---

## Feature 2: Webhooks

### 2.1 Requirements

#### Functional Requirements
1. **Webhook Endpoints**
   - Payment success/failure events
   - Refund completion events
   - Subscription lifecycle events (created, cancelled, renewed)
   - Chargeback events

2. **Webhook Delivery**
   - Reliable delivery with retries
   - Webhook signature verification
   - Idempotency handling
   - Event queuing for processing

3. **Webhook Management**
   - Webhook URL configuration
   - Webhook event logging
   - Webhook retry management
   - Webhook testing endpoint

#### Technical Requirements
- HMAC-SHA256 signature verification
- Idempotency keys for duplicate event handling
- Queue-based processing (in-memory or Redis/RabbitMQ)
- Webhook event storage
- Retry mechanism with exponential backoff

### 2.2 Architecture

#### Components
```
Webhook Service
├── Webhook Receiver (HTTP endpoints)
├── Signature Verifier (HMAC validation)
├── Event Queue (in-memory/Redis/RabbitMQ)
├── Event Processor (async processing)
└── Event Store (database/audit log)
```

#### Data Flow
```
1. Payment Event → Authorize.Net → Webhook Endpoint
2. Signature Verification → Queue Event → Process Async
3. Update Transaction/Subscription → Store Event → Acknowledge
```

### 2.3 API Specifications

#### Endpoints
```
POST   /webhooks/authorizenet           Authorize.Net webhook endpoint
GET    /webhooks/events                 List webhook events
GET    /webhooks/events/{id}            Get webhook event details
POST   /webhooks/test                   Test webhook endpoint
GET    /webhooks/config                 Get webhook configuration
PUT    /webhooks/config                 Update webhook configuration
```

#### Webhook Event Types
```python
WEBHOOK_EVENTS = {
    "payment.succeeded": "Payment completed successfully",
    "payment.failed": "Payment failed",
    "refund.completed": "Refund processed",
    "subscription.created": "Subscription created",
    "subscription.updated": "Subscription updated",
    "subscription.cancelled": "Subscription cancelled",
    "subscription.renewed": "Subscription renewed",
    "chargeback.created": "Chargeback initiated"
}
```

#### Webhook Payload Structure
```python
{
  "event_id": "evt_xxx",
  "event_type": "payment.succeeded",
  "timestamp": "2024-01-01T12:00:00Z",
  "correlation_id": "corr_xxx",
  "data": {
    "transaction_id": "80049759100",
    "amount": 100.00,
    "status": "approved"
  },
  "signature": "hmac_signature_hash"
}
```

### 2.4 Implementation Approach

#### Phase 1: Basic Webhook Infrastructure
- Webhook endpoint setup
- Signature verification
- Event storage
- Basic event processing

#### Phase 2: Queue Integration
- Queue system integration
- Async processing
- Retry mechanism
- Dead letter queue

#### Phase 3: Webhook Management
- Webhook configuration UI
- Event replay functionality
- Webhook monitoring
- Alerting for failures

---

## Feature 3: Distributed Tracing

### 3.1 Requirements

#### Functional Requirements
1. **Correlation ID Generation**
   - Unique correlation ID per request
   - Propagate correlation ID across all services
   - Include in all logs, responses, and database records

2. **Request Tracing**
   - Track request from API → Service → Authorize.Net → Response
   - Link related operations (e.g., authorize → capture)
   - Track async operations (webhooks, background jobs)

3. **Logging**
   - Structured logging with correlation IDs
   - Log levels (DEBUG, INFO, WARN, ERROR)
   - Request/response logging
   - Performance metrics (latency, timing)

#### Technical Requirements
- Correlation ID middleware for FastAPI
- Structured logging (JSON format)
- Log aggregation capability
- Trace context propagation

### 3.2 Architecture

#### Components
```
Tracing Middleware
├── Correlation ID Generator
├── Request Context Manager
├── Log Formatter (structured JSON)
└── Trace Context Propagator
```

#### Flow
```
1. Request → Generate Correlation ID → Add to Context
2. Service Calls → Include Correlation ID → Authorize.Net Request
3. Response → Include Correlation ID → Log with Correlation ID
4. Async Operations → Inherit Correlation ID → Link in Logs
```

### 3.3 Implementation Specifications

#### Correlation ID Format
```python
# Format: {service}-{timestamp}-{random}
# Example: "api-20240101120000-abc123def456"
CORRELATION_ID_PATTERN = "{service}-{timestamp}-{uuid_short}"

# Or use UUID with service prefix
# Example: "api-550e8400-e29b-41d4-a716-446655440000"
```

#### Log Structure
```json
{
  "timestamp": "2024-01-01T12:00:00.123Z",
  "level": "INFO",
  "correlation_id": "api-20240101120000-abc123",
  "service": "payment-service",
  "operation": "authorize",
  "transaction_id": "80049759100",
  "message": "Authorization successful",
  "metadata": {
    "amount": 100.00,
    "duration_ms": 234
  }
}
```

#### Middleware Implementation
```python
@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID") or generate_correlation_id()
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    return response
```

### 3.4 Database Schema Updates
- Add `correlation_id` column to all transaction/subscription tables
- Index correlation_id for querying
- Store correlation_id in audit logs

---

## Feature 4: Scalability Considerations

### 4.1 Requirements

#### Performance Requirements
- Support 1000+ concurrent requests
- Process webhooks within 5 seconds
- Handle 10,000+ subscriptions
- 99.9% uptime

#### Scalability Patterns
1. **Queue-Based Processing**
   - Decouple webhook/event processing from API
   - Horizontal scaling of workers
   - Load balancing

2. **Database Optimization**
   - Indexing strategy
   - Connection pooling
   - Query optimization
   - Read replicas (future)

3. **Caching Strategy**
   - Cache subscription data
   - Cache API responses (where safe)
   - Redis for distributed caching

### 4.2 Architecture Options

#### Option 1: In-Memory Queue (Simple)
```python
# Using asyncio.Queue for single-instance deployment
from asyncio import Queue

event_queue = Queue(maxsize=1000)
```

**Pros:**
- Simple implementation
- No external dependencies
- Fast for low volume

**Cons:**
- Single instance only
- No persistence
- No distributed processing

#### Option 2: Redis Queue (Recommended)
```python
# Using Redis for distributed queue
import redis
from rq import Queue

redis_conn = redis.Redis()
event_queue = Queue('webhooks', connection=redis_conn)
```

**Pros:**
- Distributed processing
- Persistence
- Horizontal scaling
- Reliable delivery

**Cons:**
- External dependency
- Additional infrastructure
- More complex setup

#### Option 3: RabbitMQ (Enterprise)
```python
# Using RabbitMQ for advanced messaging
import pika

connection = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
channel = connection.channel()
channel.queue_declare(queue='webhooks')
```

**Pros:**
- Advanced routing
- High reliability
- Enterprise features

**Cons:**
- Complex setup
- Resource intensive
- Overkill for MVP

### 4.3 Recommended Approach

**Phase 1 (MVP):** In-memory queue with asyncio
**Phase 2 (Production):** Redis queue for distributed processing

### 4.4 Implementation Specifications

#### Queue Configuration
```python
QUEUE_CONFIG = {
    "type": "redis",  # or "memory"
    "max_size": 10000,
    "workers": 4,
    "retry_attempts": 3,
    "retry_delay": 60,  # seconds
    "dead_letter_queue": True
}
```

#### Worker Pool
```python
# Background workers for processing events
from multiprocessing import Pool

worker_pool = Pool(processes=4)
```

---

## Feature 5: Compliance Considerations

### 5.1 PCI DSS Requirements

#### PCI DSS Level 1 Compliance
1. **Data Security**
   - Never store full card numbers
   - Use tokenization (Authorize.Net handles)
   - Encrypt sensitive data at rest
   - Use TLS 1.2+ for data in transit

2. **Access Control**
   - Role-based access control (RBAC)
   - Multi-factor authentication (MFA)
   - Audit logs for all access
   - Principle of least privilege

3. **Network Security**
   - Firewall configuration
   - Network segmentation
   - Regular security updates
   - Vulnerability scanning

#### Implementation Guidelines
- Use Authorize.Net tokenization - never store PAN
- Store only last 4 digits for display
- Encrypt sensitive fields in database
- Use environment variables for secrets
- Implement API rate limiting
- Regular security audits

### 5.2 Secrets Management

#### Requirements
- Never commit secrets to code
- Use environment variables or secret management service
- Rotate secrets regularly
- Separate secrets per environment

#### Implementation
```python
# Use python-dotenv for development
# Use AWS Secrets Manager / Azure Key Vault / HashiCorp Vault for production

SECRETS_CONFIG = {
    "development": "dotenv",
    "production": "vault"  # or "aws-secrets-manager"
}
```

### 5.3 Rate Limiting

#### Requirements
- Prevent API abuse
- Protect against DDoS
- Fair usage policies
- Configurable limits per endpoint

#### Implementation
```python
# Using slowapi or similar
from slowapi import Limiter

limiter = Limiter(key_func=get_remote_address)

@app.post("/purchase")
@limiter.limit("100/minute")
async def purchase(request: Request, ...):
    ...
```

#### Rate Limit Configuration
```python
RATE_LIMITS = {
    "/purchase": "100/minute",
    "/authorize": "100/minute",
    "/refund": "50/minute",
    "/subscriptions/*": "200/minute",
    "/webhooks/*": "1000/minute"
}
```

### 5.4 Audit Logging

#### Requirements
- Log all payment operations
- Log all subscription changes
- Log all access attempts
- Immutable audit trail
- Retention policy (7 years for financial records)

#### Audit Log Schema
```python
AUDIT_LOG_SCHEMA = {
    "timestamp": "ISO 8601",
    "correlation_id": "string",
    "user_id": "string",
    "action": "string",  # create, update, delete, read
    "resource_type": "string",  # transaction, subscription, webhook
    "resource_id": "string",
    "ip_address": "string",
    "user_agent": "string",
    "request_data": "json",
    "response_data": "json",
    "status": "success|failure",
    "error_message": "string (if failure)"
}
```

#### Implementation
```python
# Audit log service
class AuditLogger:
    def log(self, action, resource_type, resource_id, request_data, response_data):
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "correlation_id": get_correlation_id(),
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "request_data": sanitize_data(request_data),
            "response_data": sanitize_data(response_data)
        }
        # Store in database or log file
```

### 5.5 Compliance Documentation

#### Required Documentation
1. **PCI DSS Self-Assessment Questionnaire (SAQ)**
2. **Data Flow Diagrams**
3. **Security Policies**
4. **Incident Response Plan**
5. **Vendor Compliance Documentation** (Authorize.Net PCI compliance)

---

## Architecture Overview

### High-Level Architecture

```
┌─────────────────┐
│   FastAPI API   │
│   (REST)        │
└────────┬────────┘
         │
         ├─── Payment Service
         ├─── Subscription Service
         ├─── Webhook Service
         │
         ▼
┌─────────────────┐
│  Authorize.Net  │
│      API        │
└─────────────────┘

┌─────────────────┐
│  Webhook Queue  │───► Worker Pool
│  (Redis/Memory) │
└─────────────────┘

┌─────────────────┐
│    Database     │
│  (SQLite/PostgreSQL) │
└─────────────────┘

┌─────────────────┐
│  Audit Logs     │
│  (Database/File)│
└─────────────────┘
```

### Component Interaction

```
API Request → Correlation ID Middleware
           → Service Layer
           → Authorize.Net SDK
           → Response (with Correlation ID)
           → Audit Log

Webhook → Signature Verification
       → Queue
       → Worker Processing
       → Update Database
       → Audit Log
```

---

## Data Models

### Subscription Model
```python
class Subscription:
    subscription_id: str (PK)
    customer_id: str
    plan_name: str
    amount: decimal
    interval: str  # daily, weekly, monthly, yearly
    status: str  # active, paused, cancelled, expired
    current_period_start: datetime
    current_period_end: datetime
    next_billing_date: datetime
    trial_end: datetime (optional)
    cancel_at_period_end: bool
    payment_profile_id: str  # Authorize.Net profile ID
    correlation_id: str
    created_at: datetime
    updated_at: datetime
```

### Webhook Event Model
```python
class WebhookEvent:
    event_id: str (PK)
    event_type: str
    correlation_id: str
    payload: json
    signature: str
    status: str  # pending, processed, failed
    retry_count: int
    processed_at: datetime (optional)
    error_message: str (optional)
    created_at: datetime
```

### Audit Log Model
```python
class AuditLog:
    log_id: str (PK)
    timestamp: datetime
    correlation_id: str
    user_id: str (optional)
    action: str
    resource_type: str
    resource_id: str
    ip_address: str
    user_agent: str
    request_data: json
    response_data: json
    status: str
    error_message: str (optional)
```

---

## API Specifications

### Enhanced Endpoints Summary

#### Payment Endpoints (Existing)
- POST /purchase
- POST /authorize
- POST /capture
- POST /refund
- POST /void

#### Subscription Endpoints (New)
- POST /subscriptions
- GET /subscriptions
- GET /subscriptions/{id}
- PUT /subscriptions/{id}
- POST /subscriptions/{id}/pause
- POST /subscriptions/{id}/resume
- POST /subscriptions/{id}/cancel
- GET /subscriptions/{id}/history
- POST /subscriptions/{id}/retry-payment

#### Webhook Endpoints (New)
- POST /webhooks/authorizenet
- GET /webhooks/events
- GET /webhooks/events/{id}
- POST /webhooks/test
- GET /webhooks/config
- PUT /webhooks/config

#### Health & Monitoring (Enhanced)
- GET /health
- GET /metrics
- GET /traces/{correlation_id}

---

## Implementation Phases

### Phase 1: Foundation (Week 1-2)
- [ ] Database schema design and migration
- [x] Correlation ID middleware implementation (✅ Implemented)
- [ ] Structured logging setup
- [ ] Audit logging infrastructure
- [ ] Basic queue implementation (in-memory)

### Phase 2: Subscriptions (Week 3-4)
- [ ] Authorize.Net CIM integration
- [ ] Subscription CRUD operations
- [ ] Subscription state management
- [ ] Billing scheduler implementation
- [ ] Payment processing for subscriptions

### Phase 3: Webhooks (Week 5-6)
- [ ] Webhook endpoint implementation
- [ ] Signature verification
- [ ] Event queue integration
- [ ] Event processing workers
- [ ] Webhook management API

### Phase 4: Scalability (Week 7)
- [ ] Redis queue integration
- [ ] Worker pool optimization
- [ ] Caching strategy
- [ ] Database optimization
- [ ] Load testing

### Phase 5: Compliance (Week 8)
- [ ] Secrets management implementation
- [ ] Rate limiting
- [ ] Security hardening
- [ ] Compliance documentation
- [ ] Security audit

### Phase 6: Testing & Documentation (Week 9-10)
- [ ] Integration testing
- [ ] End-to-end testing
- [ ] Performance testing
- [ ] Documentation updates
- [ ] Deployment preparation

---

## Testing Strategy

### Unit Testing
- Service layer functions
- Business logic validation
- Utility functions
- Mock external dependencies

### Integration Testing
- API endpoint testing
- Database integration
- Authorize.Net sandbox integration
- Queue processing

### End-to-End Testing
- Complete payment flows
- Subscription lifecycle
- Webhook delivery and processing
- Error handling scenarios

### Performance Testing
- Load testing (1000+ concurrent requests)
- Stress testing
- Queue throughput testing
- Database query performance

### Security Testing
- SQL injection testing
- XSS testing
- Authentication/authorization
- Rate limiting validation
- Webhook signature verification

---

## Risk Assessment

### Technical Risks
1. **Authorize.Net API Changes**
   - Risk: Medium
   - Mitigation: Version pinning, monitoring, abstraction layer

2. **Queue Processing Failures**
   - Risk: Medium
   - Mitigation: Retry logic, dead letter queue, monitoring

3. **Database Performance**
   - Risk: Low
   - Mitigation: Indexing, connection pooling, monitoring

### Compliance Risks
1. **PCI DSS Non-Compliance**
   - Risk: High
   - Mitigation: Regular audits, security reviews, vendor compliance

2. **Data Breach**
   - Risk: High
   - Mitigation: Encryption, access control, monitoring, incident response plan

3. **Regulatory Changes**
   - Risk: Low
   - Mitigation: Regular compliance reviews, legal consultation

### Operational Risks
1. **Service Downtime**
   - Risk: Medium
   - Mitigation: Monitoring, alerting, backup systems

2. **Scalability Issues**
   - Risk: Low
   - Mitigation: Load testing, auto-scaling, performance monitoring

---

## Dependencies

### Required Packages
```python
# Existing
fastapi
uvicorn
streamlit
authorizenet
pydantic
python-dotenv
requests

# New Dependencies
sqlalchemy          # ORM for database
alembic             # Database migrations
apscheduler         # Job scheduling (for recurring billing)
redis               # Queue system (optional)
slowapi             # Rate limiting
python-jose         # JWT tokens (if adding auth)
cryptography        # Encryption utilities
structlog           # Structured logging
```

### Infrastructure Requirements
- Database (SQLite for dev, PostgreSQL for production)
- Redis (optional, for distributed queue)
- Message broker (RabbitMQ, optional)
- Log aggregation (optional, ELK stack, CloudWatch, etc.)

---

## Success Metrics

### Performance Metrics
- API response time < 500ms (p95)
- Webhook processing < 5 seconds
- 99.9% uptime
- Zero data loss

### Business Metrics
- Subscription creation success rate > 99%
- Recurring payment success rate > 95%
- Webhook delivery rate > 99.5%
- Zero compliance violations

---

## Next Steps

1. **Review & Approval** - Review this specification with stakeholders
2. **Architecture Review** - Technical architecture review session
3. **Prototype** - Build minimal prototypes for critical components
4. **Development** - Begin Phase 1 implementation
5. **Testing** - Continuous testing throughout development
6. **Deployment** - Staged deployment (dev → staging → production)

---

## Appendices

### Appendix A: Authorize.Net API References
- [Authorize.Net CIM API](https://developer.authorize.net/api/reference/index.html#customer-profiles)
- [Authorize.Net Webhooks](https://developer.authorize.net/api/reference/index.html#webhooks)
- [Authorize.Net Testing Guide](https://developer.authorize.net/hello_world/testing_guide.html)

### Appendix B: PCI DSS Resources
- [PCI DSS Requirements](https://www.pcisecuritystandards.org/document_library/)
- [PCI DSS Self-Assessment Questionnaire](https://www.pcisecuritystandards.org/pci_security/completing_self_assessment)

### Appendix C: Glossary
- **CIM**: Customer Information Manager (Authorize.Net feature)
- **PAN**: Primary Account Number (credit card number)
- **SAQ**: Self-Assessment Questionnaire (PCI DSS)
- **RBAC**: Role-Based Access Control
- **HMAC**: Hash-based Message Authentication Code

---

**Document Status:** Ready for Review  
**Next Review Date:** TBD  
**Approval Required From:** Technical Lead, Security Team, Product Owner

