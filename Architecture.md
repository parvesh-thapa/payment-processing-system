# Architecture Documentation

This document provides a comprehensive overview of the payment integration application architecture, including flows, design decisions, trade-offs, and compliance considerations.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Flow Diagrams](#flow-diagrams)
4. [Database Schema & Entity Relationships](#database-schema--entity-relationships)
5. [Design Trade-offs](#design-trade-offs)
6. [Compliance Considerations](#compliance-considerations)
7. [Technology Stack](#technology-stack)
8. [Scaling Considerations](#scaling-considerations)

---

## System Overview

The Authorize.Net Payment Integration Application is a three-tier architecture consisting of:

1. **Presentation Layer** - Streamlit web frontend
2. **Application Layer** - FastAPI REST API backend
3. **Integration Layer** - Authorize.Net payment processing services

### Key Features Implemented

- ✅ Payment Operations (Purchase, Authorize, Capture, Refund, Void)
- ✅ Subscription/Recurring Billing (ARB API)
- ✅ Idempotency (in-memory, 24-hour TTL)
- ✅ Retry Logic (exponential backoff, 3 retries)
- ✅ Error Handling and Validation
- ✅ CORS-enabled API for frontend integration

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Interface                           │
│                    (Streamlit Frontend)                          │
│                     http://localhost:8501                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP/REST API
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                      FastAPI Application                         │
│                    http://localhost:8000                         │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                    API Endpoints                          │  │
│  │  • POST /purchase         • POST /subscriptions           │  │
│  │  • POST /authorize        • GET  /subscriptions/{id}      │  │
│  │  • POST /capture          • PUT  /subscriptions/{id}      │  │
│  │  • POST /refund           • POST /subscriptions/{id}/...  │  │
│  │  • POST /void                                              │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Idempotency Store (In-Memory)                │  │
│  │  • Thread-safe dictionary                                │  │
│  │  • 24-hour TTL                                           │  │
│  │  • Request hash validation                               │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  Service Layer                            │  │
│  │  • PaymentService        • SubscriptionService            │  │
│  │    - Retry logic           - ARB API integration          │  │
│  │    - Response parsing      - Subscription management      │  │
│  │    - Error handling        - Payment schedule handling    │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                  Authorize.Net Payment Gateway                  │
│                                                                   │
│  • Transaction API (Payment Processing)                         │
│  • ARB API (Recurring Billing)                                  │
│  • Sandbox Environment (Development/Testing)                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Flow Diagrams

### 1. Purchase Flow (Authorize + Capture)

```
┌──────────┐
│  User    │
│(Streamlit)
└────┬─────┘
     │
     │ 1. POST /purchase
     │    {amount, card_number, exp_date}
     │    Headers: Idempotency-Key (optional)
     ▼
┌─────────────────────┐
│   FastAPI Endpoint  │
│  /purchase          │
└────┬────────────────┘
     │
     │ 2. Check Idempotency Store
     │    └─ If key exists → Return cached response
     │
     │ 3. Validate Request (Pydantic)
     │
     │ 4. Call PaymentService.purchase()
     ▼
┌─────────────────────┐
│  PaymentService     │
│  .purchase()        │
└────┬────────────────┘
     │
     │ 5. Create TransactionRequest
     │    (authCaptureTransaction)
     │
     │ 6. Call _execute_transaction()
     │    └─ With retry logic (3 attempts)
     ▼
┌─────────────────────┐
│ Authorize.Net API   │
│ (Transaction API)   │
└────┬────────────────┘
     │
     │ 7. Process Payment
     │    └─ Validate card
     │    └─ Authorize amount
     │    └─ Capture amount
     │
     │ 8. Return Response
     │    {transaction_id, response_code, ...}
     ▼
┌─────────────────────┐
│  PaymentService     │
│  _parse_response()  │
└────┬────────────────┘
     │
     │ 9. Parse & Normalize Response
     │    └─ Extract transaction_id
     │    └─ Determine success/failure
     │
     │ 10. Return Result Dict
     ▼
┌─────────────────────┐
│   FastAPI Endpoint  │
└────┬────────────────┘
     │
     │ 11. Save to Idempotency Store
     │     (if Idempotency-Key provided)
     │
     │ 12. Return JSON Response
     ▼
┌──────────┐
│  User    │
│(Streamlit)
└──────────┘
```

### 2. Authorization + Capture Flow (Two-Step)

```
┌──────────┐
│  User    │
└────┬─────┘
     │
     │ 1. POST /authorize
     │    {amount, card_number, exp_date}
     ▼
┌─────────────────────┐
│  FastAPI /authorize │
└────┬────────────────┘
     │
     │ 2. PaymentService.authorize()
     │    └─ authOnlyTransaction
     ▼
┌─────────────────────┐
│ Authorize.Net API   │
└────┬────────────────┘
     │
     │ 3. Authorize (Hold Funds)
     │    Return: transaction_id
     ▼
┌──────────┐
│  User    │
│(Streamlit)
└────┬─────┘
     │
     │ 4. POST /capture
     │    {transaction_id, amount}
     ▼
┌─────────────────────┐
│  FastAPI /capture   │
└────┬────────────────┘
     │
     │ 5. PaymentService.capture()
     │    └─ priorAuthCaptureTransaction
     │    └─ Uses authnet_transaction_id
     ▼
┌─────────────────────┐
│ Authorize.Net API   │
└────┬────────────────┘
     │
     │ 6. Capture Authorized Amount
     │    Return: transaction_id
     ▼
┌──────────┐
│  User    │
└──────────┘
```

### 3. Subscription Creation Flow

```
┌──────────┐
│  User    │
└────┬─────┘
     │
     │ 1. POST /subscriptions
     │    {plan_name, amount, interval, card_number, ...}
     │    Headers: Idempotency-Key (optional)
     ▼
┌─────────────────────┐
│  FastAPI /subscriptions │
└────┬────────────────┘
     │
     │ 2. Check Idempotency Store
     │
     │ 3. Parse start_date (ISO format)
     │
     │ 4. Call SubscriptionService.create_subscription()
     ▼
┌─────────────────────┐
│ SubscriptionService │
│ .create_subscription│
└────┬────────────────┘
     │
     │ 5. Build ARB Subscription Object
     │    └─ Payment schedule (interval, start_date)
     │    └─ Payment (credit card)
     │    └─ Customer info (name, email)
     │
     │ 6. Call ARBCreateSubscriptionController
     ▼
┌─────────────────────┐
│ Authorize.Net ARB   │
│      API            │
└────┬────────────────┘
     │
     │ 7. Create Subscription
     │    └─ Validate payment method
     │    └─ Set up recurring schedule
     │
     │ 8. Return subscription_id
     ▼
┌─────────────────────┐
│ SubscriptionService │
│  Parse Response     │
└────┬────────────────┘
     │
     │ 9. Calculate next_billing_date
     │
     │ 10. Return Result Dict
     ▼
┌─────────────────────┐
│   FastAPI Endpoint  │
└────┬────────────────┘
     │
     │ 11. Save to Idempotency Store
     │
     │ 12. Return JSON Response
     ▼
┌──────────┐
│  User    │
└──────────┘
```

### 4. Idempotency Flow

```
┌──────────┐
│  Client  │
└────┬─────┘
     │
     │ 1. POST /purchase
     │    Headers: Idempotency-Key: "abc123"
     │    Body: {amount: 10.00, card_number: "..."}
     ▼
┌─────────────────────┐
│  FastAPI Endpoint   │
└────┬────────────────┘
     │
     │ 2. Extract Idempotency-Key from headers
     │
     │ 3. Validate key format (1-255 chars)
     │
     │ 4. IdempotencyStore.get(key, method, path, body)
     ▼
┌─────────────────────┐
│  Idempotency Store  │
│  (In-Memory)        │
└────┬────────────────┘
     │
     │ 5. Check if key exists
     │    └─ If not found → Continue to step 6
     │    └─ If found:
     │       ├─ Check if expired (24h TTL)
     │       ├─ Generate request hash
     │       ├─ Compare with stored hash
     │       ├─ If match → Return cached response (200)
     │       └─ If mismatch → Return 409 Conflict
     │
     │ 6. Process Request (PaymentService)
     │
     │ 7. Store Response in Idempotency Store
     │    └─ Key: "abc123"
     │    └─ Value: {response, request_hash, expires_at}
     │
     │ 8. Return Response to Client
     ▼
┌──────────┐
│  Client  │
└──────────┘
```

### 5. Retry Logic Flow

```
┌─────────────────────┐
│ PaymentService      │
│ _execute_transaction│
└────┬────────────────┘
     │
     │ Attempt 1: Call Authorize.Net API
     ▼
┌─────────────────────┐
│   Success?          │
│   ┌──────────────┐  │
│   │  YES         │──┼──▶ Return Response
│   │  NO          │  │
│   └──────┬───────┘  │
│          │          │
│          ▼          │
│  ┌──────────────┐  │
│  │ Is Retryable?│  │
│  │ (Network/    │  │
│  │  Timeout)    │  │
│  └──────┬───────┘  │
│         │          │
│    ┌────┴────┐     │
│    │  YES    │     │
│    │  NO     │─────┼──▶ Raise Exception (Non-retryable)
│    └────┬────┘     │
│         │          │
│         ▼          │
│  ┌──────────────┐  │
│  │ Retry Count  │  │
│  │ < 3?         │  │
│  └──────┬───────┘  │
│         │          │
│    ┌────┴────┐     │
│    │  YES    │     │
│    │  NO     │─────┼──▶ Raise Exception (Max retries)
│    └────┬────┘     │
│         │          │
│         ▼          │
│  Calculate Delay   │
│  (Exponential)     │
│  Attempt 1: 1s     │
│  Attempt 2: 2s     │
│  Attempt 3: 4s     │
│         │          │
│         ▼          │
│  Sleep (Delay)     │
│         │          │
│         └──────────┼──▶ Retry (Attempt 2, 3...)
└────────────────────┘
```

---

## Database Schema & Entity Relationships

### Current State: No Database (MVP)

The current implementation does not use a database. The architecture relies on:

1. **In-Memory Storage**: Idempotency keys stored in Python dictionary
2. **Authorize.Net as Source of Truth**: Transactions and subscriptions stored in Authorize.Net systems
3. **Session State**: Streamlit frontend stores transaction/subscription history in session state (ephemeral)

### Future Database Schema (Planned)

When implementing database persistence, the following schema is proposed:

#### Entity Relationship Diagram

```
┌──────────────────────┐
│    Transactions      │
├──────────────────────┤
│ PK id (UUID)         │
│    reference_id      │
│    authnet_trans_id  │
│    type              │
│    amount            │
│    status            │
│    response_code     │
│    created_at        │
│    updated_at        │
│ FK subscription_id   │────┐
└──────────────────────┘    │
                             │
┌──────────────────────┐    │
│   Subscriptions      │    │
├──────────────────────┤    │
│ PK id (UUID)         │    │
│    authnet_sub_id    │◄───┘
│    plan_name         │
│    amount            │
│    interval          │
│    status            │
│    start_date        │
│    next_billing_date │
│    created_at        │
│    updated_at        │
│ FK customer_id       │────┐
└──────────────────────┘    │
                             │
┌──────────────────────┐    │
│     Customers        │    │
├──────────────────────┤    │
│ PK id (UUID)         │    │
│    email             │◄───┘
│    first_name        │
│    last_name         │
│    created_at        │
└──────────────────────┘

┌──────────────────────┐
│  Idempotency Keys    │
├──────────────────────┤
│ PK id (UUID)         │
│    key (string)      │
│    request_hash      │
│    response          │
│    expires_at        │
│    created_at        │
│    INDEX key         │
│    INDEX expires_at  │
└──────────────────────┘

┌──────────────────────┐
│  Audit Logs          │
├──────────────────────┤
│ PK id (UUID)         │
│    operation         │
│    endpoint          │
│    request_data      │
│    response_data     │
│    status_code       │
│    ip_address        │
│    correlation_id    │
│    created_at        │
│    INDEX correlation │
│    INDEX created_at  │
└──────────────────────┘
```

#### Tables Description

**1. Transactions**
- Stores all payment transactions (purchase, authorize, capture, refund, void)
- Links to subscriptions if part of recurring billing
- Tracks both internal reference_id and Authorize.Net transaction_id

**2. Subscriptions**
- Stores subscription metadata
- Links to customers
- Tracks billing schedule and status
- Authorize.Net subscription ID is stored for API operations

**3. Customers**
- Customer information (email, name)
- Future: Link to payment profiles (CIM integration)

**4. Idempotency Keys**
- Persisted idempotency key storage
- Replaces in-memory store for production
- Supports distributed systems

**5. Audit Logs**
- All API requests/responses
- Compliance and debugging
- Correlation ID tracking

---

## Design Trade-offs

### 1. Synchronous vs. Asynchronous Processing

**Current Choice**: Synchronous (Request-Response)

**Rationale**:
- ✅ Simpler implementation and error handling
- ✅ Immediate feedback to users
- ✅ No queue management complexity
- ✅ Authorize.Net API is synchronous

**Trade-offs**:
- ❌ API calls block request thread
- ❌ Slower response times under load
- ❌ Limited scalability for high-volume scenarios

**Future Consideration**:
- Async/await for concurrent requests (FastAPI supports)
- Background tasks for non-critical operations (webhooks, notifications)
- Queue-based processing for bulk operations

---

### 2. Retry Strategy: Service Layer vs. API Layer

**Current Choice**: Service Layer (PaymentService)

**Rationale**:
- ✅ Close to external API calls (Authorize.Net)
- ✅ Automatic retry without client awareness
- ✅ Consistent retry behavior across all operations
- ✅ Service-level control over retry logic

**Trade-offs**:
- ❌ All requests get same retry behavior
- ❌ No per-endpoint retry customization
- ❌ Retries consume API rate limits

**Alternative Considered**: API Layer (Middleware)
- More granular control per endpoint
- Client can control retries via headers
- More complex implementation

**Decision**: Service layer provides better encapsulation and simpler client experience.

---

### 3. Idempotency Storage: In-Memory vs. Persistent

**Current Choice**: In-Memory (Python Dictionary)

**Rationale**:
- ✅ No external dependencies
- ✅ Fast lookups (O(1))
- ✅ Simple implementation
- ✅ Sufficient for MVP/single-instance

**Trade-offs**:
- ❌ Lost on server restart
- ❌ Doesn't work with multiple instances
- ❌ Memory grows over time (mitigated with TTL cleanup)

**Future Upgrade Path**:
- Redis for distributed systems
- PostgreSQL for persistence and multi-instance support
- Hybrid: Redis for hot keys, PostgreSQL for audit

---

### 4. Database: None vs. SQLite vs. PostgreSQL

**Current Choice**: No Database (Authorize.Net as Source of Truth)

**Rationale**:
- ✅ Simpler architecture (no DB setup, migrations)
- ✅ Authorize.Net stores all transaction/subscription data
- ✅ No data synchronization issues
- ✅ Faster MVP development

**Trade-offs**:
- ❌ Slower lookups (must query Authorize.Net API)
- ❌ No local caching or analytics
- ❌ Dependent on external API availability
- ❌ Limited query capabilities

**Future Consideration**:
- PostgreSQL for production (transactional integrity, complex queries)
- SQLite for development/testing (simpler setup)
- Caching layer (Redis) for frequently accessed data

---

### 5. Queueing: None vs. In-Memory vs. Message Broker

**Current Choice**: None (Direct Processing)

**Rationale**:
- ✅ MVP simplicity
- ✅ No queue management overhead
- ✅ Immediate processing
- ✅ Authorize.Net ARB handles recurring billing automatically

**Trade-offs**:
- ❌ No custom retry logic for subscription payments
- ❌ No delayed processing capabilities
- ❌ Limited scalability for high-volume scenarios

**Future Consideration**:
- Celery + Redis/RabbitMQ for background jobs
- Custom retry logic for failed subscription payments
- Webhook processing queue
- Scheduled tasks (subscription reminders, retries)

---

### 6. Error Handling: Generic vs. Specific

**Current Choice**: Specific Error Responses

**Rationale**:
- ✅ Better debugging and user experience
- ✅ Structured error responses with codes
- ✅ Appropriate HTTP status codes (400, 500, etc.)

**Trade-offs**:
- ❌ More code to maintain
- ❌ Potential information leakage (security consideration)

**Implementation**:
- FastAPI HTTPException for client errors (400)
- Generic 500 for unexpected server errors
- Detailed error messages in development, sanitized in production

---

### 7. Frontend: Streamlit vs. React/Vue vs. Server-Side

**Current Choice**: Streamlit (Python-based)

**Rationale**:
- ✅ Single language (Python) for full stack
- ✅ Rapid development and prototyping
- ✅ Built-in UI components
- ✅ Good for internal tools and demos

**Trade-offs**:
- ❌ Limited customization and styling
- ❌ Less performant for complex UIs
- ❌ Not ideal for production customer-facing apps

**Future Consideration**:
- React/Vue for production customer portal
- Streamlit for admin/internal tools
- Keep FastAPI as backend API

---

## Compliance Considerations

### 1. PCI DSS (Payment Card Industry Data Security Standard)

#### Current Status: **Non-Compliant (Development/Sandbox Only)**

**Important**: This application is designed for **development and testing** using Authorize.Net's **sandbox environment**. It is **NOT** PCI DSS compliant for production use.

#### PCI DSS Requirements

**Level 1 Requirements** (for large merchants):
1. ✅ **Secure Network** - HTTPS in production (planned)
2. ❌ **Card Data Storage** - Currently handled by Authorize.Net (compliant approach)
3. ❌ **Vulnerability Management** - Not implemented
4. ❌ **Access Control** - No authentication/authorization
5. ❌ **Network Monitoring** - Not implemented
6. ❌ **Security Policy** - Not documented

#### PCI DSS Compliance Strategy

**For Production Deployment**:

1. **Never Store Full Card Numbers**
   - ✅ Current: Card numbers passed directly to Authorize.Net, not stored
   - ✅ Future: Use tokenization (payment profiles via CIM)

2. **Minimize Card Data Exposure**
   - ✅ Current: Card numbers only in request payload, not logged
   - ⚠️ Future: Implement data masking in logs
   - ⚠️ Future: Remove card numbers from error messages

3. **Secure Transmission**
   - ⚠️ Current: HTTP (development only)
   - ✅ Future: HTTPS/TLS 1.2+ in production
   - ✅ Future: Certificate pinning for Authorize.Net API

4. **Access Controls**
   - ❌ Current: No authentication
   - ✅ Future: API key authentication
   - ✅ Future: Role-based access control (RBAC)

5. **Audit Logging**
   - ❌ Current: Basic logging
   - ✅ Future: Comprehensive audit logs (without card data)
   - ✅ Future: Log retention policies

6. **Encryption**
   - ⚠️ Current: No encryption at rest (no persistent storage)
   - ✅ Future: Encrypt sensitive data in database
   - ✅ Future: Encrypt credentials in environment variables

7. **Vulnerability Management**
   - ✅ Future: Regular dependency updates
   - ✅ Future: Security scanning (OWASP, Snyk)
   - ✅ Future: Penetration testing

---

### 2. Secrets Management

#### Current Approach
- **Development**: Hardcoded credentials in `config.py` (⚠️ **Not secure**)
- **Production**: Environment variables (recommended)

#### Recommended Approach

**1. Environment Variables**
```bash
# .env file (never commit to git)
AUTHNET_API_LOGIN_ID=your_login_id
AUTHNET_TRANSACTION_KEY=your_transaction_key
```

**2. Secrets Management Services** (Production)
- AWS Secrets Manager
- Azure Key Vault
- HashiCorp Vault
- Kubernetes Secrets

**3. Credential Rotation**
- Regular rotation of API keys
- Automated rotation scripts
- Audit trail for key changes

---

### 3. Rate Limiting

#### Current Status: **Not Implemented**

**Recommendation**:
- Implement rate limiting per API key/IP address
- Prevent abuse and DoS attacks
- Protect Authorize.Net API quota

**Implementation Options**:
- FastAPI middleware with `slowapi` or `limits` library
- Redis-based rate limiting (distributed)
- API Gateway rate limiting (AWS API Gateway, Kong)

**Suggested Limits**:
- 100 requests/minute per API key
- 1000 requests/hour per IP address
- Burst allowance: 10 requests/second

---

### 4. Audit Logging

#### Current Status: **Basic Logging**

**What to Log** (without card data):
- ✅ API endpoint accessed
- ✅ Request timestamp
- ✅ Response status code
- ✅ Error messages (sanitized)
- ❌ IP address (not logged)
- ❌ User identity (not logged)
- ❌ Request/response payloads (not logged - contains card data)

**Future Enhancements**:
- Structured logging (JSON format)
- Correlation IDs for request tracking
- Log aggregation (ELK stack, Splunk)
- Retention policies (90 days minimum)
- Immutable log storage

**Card Data Handling**:
- ❌ Never log full card numbers
- ✅ Log only last 4 digits if needed
- ✅ Mask card numbers in error messages
- ✅ Redact card data from audit logs

---

### 5. Data Privacy (GDPR/CCPA)

#### Current Status: **Minimal Data Collection**

**Data Collected**:
- Card numbers (transient, not stored)
- Transaction amounts and metadata
- Subscription information

**Compliance Requirements**:
- ✅ Data minimization (only collect necessary data)
- ⚠️ Data retention policies (not implemented)
- ❌ User consent mechanisms (not implemented)
- ❌ Data deletion requests (not implemented)
- ❌ Privacy policy (not provided)

**Future Implementation**:
- Customer data deletion endpoint
- Data export functionality
- Consent tracking
- Privacy policy integration

---

### 6. API Security

#### Current Status: **Development Mode**

**Security Measures Needed**:
1. **Authentication**
   - API key authentication
   - OAuth 2.0 / JWT tokens
   - Rate limiting per authenticated user

2. **Authorization**
   - Role-based access control
   - Endpoint-level permissions
   - Subscription access control

3. **Input Validation**
   - ✅ Pydantic models (current)
   - ✅ Type validation
   - ✅ Range validation (amount > 0)
   - ⚠️ SQL injection (N/A - no database)
   - ⚠️ XSS prevention (frontend)

4. **Output Sanitization**
   - Sanitize error messages
   - Mask sensitive data
   - Prevent information leakage

---

### 7. Network Security

#### Current: **HTTP (Development Only)**

**Production Requirements**:
- ✅ HTTPS/TLS 1.2+ for all communications
- ✅ Certificate validation
- ✅ HSTS headers
- ✅ CORS configuration (restrict origins)
- ✅ API Gateway/WAF for DDoS protection

---

### 8. Compliance Checklist

#### For Production Deployment

- [ ] **PCI DSS**
  - [ ] Never store full card numbers
  - [ ] Use tokenization/payment profiles
  - [ ] Implement HTTPS
  - [ ] Access controls and authentication
  - [ ] Audit logging
  - [ ] Security scanning and penetration testing

- [ ] **Secrets Management**
  - [ ] Remove hardcoded credentials
  - [ ] Use environment variables or secret management service
  - [ ] Implement credential rotation

- [ ] **Rate Limiting**
  - [ ] Per-API-key limits
  - [ ] Per-IP limits
  - [ ] Burst protection

- [ ] **Audit Logging**
  - [ ] Structured logging
  - [x] Correlation IDs (✅ Implemented)
  - [ ] Log retention (90+ days)
  - [ ] Card data redaction

- [ ] **API Security**
  - [ ] Authentication (API keys/OAuth)
  - [ ] Authorization (RBAC)
  - [ ] Input validation
  - [ ] Error message sanitization

- [ ] **Network Security**
  - [ ] HTTPS/TLS
  - [ ] CORS restrictions
  - [ ] WAF/DDoS protection

- [ ] **Data Privacy**
  - [ ] Data retention policies
  - [ ] Data deletion capabilities
  - [ ] Privacy policy
  - [ ] Consent mechanisms

---

## Technology Stack

### Backend
- **FastAPI** 0.104.1 - Modern Python web framework
- **Uvicorn** 0.24.0 - ASGI server
- **Pydantic** 2.5.0 - Data validation
- **Authorize.Net SDK** 1.0.7 - Payment processing

### Frontend
- **Streamlit** 1.28.1 - Python web UI framework

### Utilities
- **python-dotenv** 1.0.0 - Environment variable management
- **requests** 2.31.0 - HTTP client

### Future Considerations
- **PostgreSQL** - Database (when needed)
- **Redis** - Caching and idempotency (distributed systems)
- **Celery** - Background job processing
- **Docker** - Containerization
- **Kubernetes** - Orchestration (production)

---

## Scaling Considerations

### Current Limitations

1. **Single Instance**: In-memory idempotency store doesn't support multiple instances
2. **No Load Balancing**: Single FastAPI server instance
3. **No Caching**: Every subscription lookup queries Authorize.Net API
4. **Synchronous Processing**: All requests block until complete

### Scaling Strategies

#### Horizontal Scaling

**Requirements**:
- Redis for shared idempotency store
- PostgreSQL for shared state
- Load balancer (nginx, AWS ALB)
- Session affinity (if using session state)

**Architecture**:
```
Load Balancer
    ├── FastAPI Instance 1
    ├── FastAPI Instance 2
    └── FastAPI Instance N
         │
         ├── Redis (Idempotency)
         ├── PostgreSQL (State)
         └── Authorize.Net API
```

#### Vertical Scaling

- Increase server resources (CPU, memory)
- Optimize code (async/await, connection pooling)
- Database indexing and query optimization

#### Caching Strategy

- **Redis** for frequently accessed data
- **Subscription metadata** cache (TTL: 5 minutes)
- **Transaction history** cache (TTL: 1 minute)

#### Performance Optimization

- Async/await for concurrent requests
- Connection pooling for external APIs
- Database query optimization
- CDN for static assets (if applicable)

---

## Summary

This architecture document provides a comprehensive overview of the payment integration application. The current implementation prioritizes simplicity and MVP functionality, with clear paths for scaling and compliance improvements in production.

Key takeaways:
- ✅ Simple, maintainable architecture
- ✅ Separation of concerns (service layer, API layer, frontend)
- ✅ Idempotency and retry logic for reliability
- ⚠️ Non-compliant for production (development/sandbox only)
- 🔄 Clear upgrade path for production deployment

