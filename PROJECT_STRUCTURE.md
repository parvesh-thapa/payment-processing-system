# Project Structure

This document provides a detailed overview of the project structure, file organization, and responsibilities of each component.

## Directory Structure

```
Assignment_3/
├── api/                          # FastAPI REST API backend
│   ├── __pycache__/             # Python bytecode cache (auto-generated)
│   └── main.py                  # FastAPI application and API endpoints
│
├── __pycache__/                 # Python bytecode cache (auto-generated)
│
├── payment_service.py           # Core payment processing service (Authorize.Net integration)
├── subscription_service.py      # Subscription/recurring billing service (ARB API)
├── idempotency.py               # Idempotency handling and storage
├── config.py                    # Configuration management and environment variables
├── streamlit_app.py             # Streamlit web frontend application
│
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
│
├── start_api.bat               # Windows batch script to start FastAPI server
├── start_streamlit.bat         # Windows batch script to start Streamlit app
│
├── README.md                    # Main project documentation
├── PROJECT_STRUCTURE.md         # This file - project structure documentation
├── Architecture.md              # Architecture and design documentation
│
├── IDEMPOTENCY_RETRY_DESIGN.md # Idempotency and retry strategy design doc
├── SUBSCRIPTION_IMPLEMENTATION_REVIEW.md  # Subscription implementation details
├── FEATURE_SPECIFICATION.md     # Advanced features specification
│
├── AUTHORIZATION_DEBUG_GUIDE.md # Authorization flow debugging guide
├── AUTHORIZE_FUNCTION_EXPLANATION.md  # Detailed authorization explanation
├── CAPTURE_TRANSACTION_ID_GUIDE.md   # Capture operation guide
├── SANDBOX_TEST_CARDS.md        # Authorize.Net sandbox test card numbers
│
└── venv/                        # Python virtual environment (if created)
```

---

## File Descriptions

### Core Application Files

#### `api/main.py`
**Purpose**: FastAPI REST API application with all payment and subscription endpoints

**Key Components**:
- FastAPI app initialization with CORS middleware
- Pydantic request/response models for validation
- API endpoints:
  - `GET /` - Root endpoint with API information
  - `GET /health` - Health check endpoint
  - `POST /purchase` - Purchase transaction (authorize + capture)
  - `POST /authorize` - Authorize transaction only
  - `POST /capture` - Capture previously authorized transaction
  - `POST /refund` - Refund a captured transaction
  - `POST /void` - Void/cancel a transaction
  - `POST /subscriptions` - Create subscription
  - `GET /subscriptions/{id}` - Get subscription details
  - `PUT /subscriptions/{id}` - Update subscription
  - `POST /subscriptions/{id}/cancel` - Cancel subscription
  - `POST /subscriptions/{id}/pause` - Pause subscription
  - `POST /subscriptions/{id}/resume` - Resume subscription
- Idempotency handling for all POST endpoints
- Error handling and HTTP exception management

**Dependencies**:
- `payment_service.py` - Payment processing
- `subscription_service.py` - Subscription operations
- `idempotency.py` - Idempotency key management

---

#### `payment_service.py`
**Purpose**: Core service layer for Authorize.Net payment operations

**Key Components**:
- `PaymentService` class - Main service class
- Transaction operations:
  - `purchase()` - Authorize and capture in one step
  - `authorize()` - Authorize payment only
  - `capture()` - Capture authorized transaction
  - `refund()` - Refund transaction
  - `void()` - Cancel/void transaction
- Internal methods:
  - `_execute_transaction()` - Core transaction execution with retry logic
  - `_is_retryable_exception()` - Determine if exception is retryable
  - `_parse_transaction_response()` - Parse Authorize.Net API responses
  - `_get_merchant_auth()` - Create merchant authentication object
  - `_get_credit_card()` - Create credit card object
  - `_normalize_card_number()` - Normalize card number format
- Retry logic with exponential backoff (3 retries, 1s → 2s → 4s)
- Response parsing and error handling

**Retry Strategy**:
- Automatic retries on network/timeout errors
- Exponential backoff: 1s, 2s, 4s (max 3 retries)
- Retryable: ConnectionError, TimeoutError, transient failures
- Non-retryable: 4xx errors, payment declines, validation errors

---

#### `subscription_service.py`
**Purpose**: Service layer for Authorize.Net ARB (Automated Recurring Billing) operations

**Key Components**:
- `SubscriptionService` class - Main subscription service class
- Subscription operations:
  - `create_subscription()` - Create new subscription via ARB API
  - `get_subscription()` - Retrieve subscription status
  - `update_subscription()` - Update subscription details
  - `cancel_subscription()` - Cancel subscription
  - `pause_subscription()` - Pause subscription (update to suspended)
  - `resume_subscription()` - Resume subscription (update to active)
- Internal methods:
  - `_get_payment_schedule()` - Build payment schedule (daily/weekly/monthly/yearly)
  - `_calculate_next_billing_date()` - Calculate next billing date
  - `_get_merchant_auth()` - Merchant authentication
  - `_get_credit_card()` - Credit card object creation
- ARB API integration using Authorize.Net controllers

**Supported Intervals**:
- Daily (every 7 days as ARB minimum is weekly, mapped to daily)
- Weekly (7 days)
- Monthly (1 month)
- Yearly (12 months)

---

#### `idempotency.py`
**Purpose**: Idempotency handling for preventing duplicate operations

**Key Components**:
- `IdempotencyStore` class - In-memory idempotency key storage
- Key features:
  - Thread-safe storage with locks
  - Automatic expiration (24-hour TTL)
  - Request hash validation (detect same key, different request)
  - Conflict detection (409 error on key mismatch)
- Functions:
  - `get_idempotency_store()` - Singleton store instance
- Storage structure:
  - Key: Client-provided idempotency key
  - Value: Cached response + request hash + metadata
  - Auto-cleanup of expired entries

**Idempotency Flow**:
1. Client sends request with `Idempotency-Key` header
2. API checks store for existing key
3. If found: Return cached response (same request) or 409 conflict (different request)
4. If not found: Process request and cache response
5. Keys expire after 24 hours

---

#### `config.py`
**Purpose**: Application configuration and environment variable management

**Key Components**:
- `Config` class - Configuration singleton
- Configuration values:
  - `API_LOGIN_ID` - Authorize.Net API login ID
  - `TRANSACTION_KEY` - Authorize.Net transaction key
  - `SANDBOX` - Sandbox/production mode flag
  - `API_HOST` - FastAPI server host (default: 0.0.0.0)
  - `API_PORT` - FastAPI server port (default: 8000)
  - `STREAMLIT_PORT` - Streamlit port (default: 8501)
- Priority: Environment variables → Hardcoded dev credentials
- `validate()` - Validate required configuration is present

**Security Note**:
- Development credentials are hardcoded for initial testing
- Production should use environment variables only

---

#### `streamlit_app.py`
**Purpose**: Streamlit web frontend for user interface

**Key Components**:
- Main application with sidebar navigation
- Pages/Operations:
  - Purchase - One-step purchase transaction
  - Authorize - Authorization only
  - Capture - Capture authorized transaction
  - Refund - Refund transaction
  - Void - Cancel transaction
  - Subscriptions - Subscription management overview
  - Create Subscription - Create new subscription
  - Manage Subscription - Update/cancel/pause/resume subscriptions
  - Transaction History - View transaction history
- Session state management:
  - `transaction_history` - List of transactions
  - `subscription_history` - List of subscriptions
- Helper functions:
  - `make_api_request()` - HTTP request wrapper with error handling

**UI Features**:
- Form inputs for payment/subscription data
- Test card number information
- Real-time API status display
- Transaction/subscription history tracking
- Error message display

---

### Configuration Files

#### `requirements.txt`
**Purpose**: Python package dependencies

**Dependencies**:
- `fastapi==0.104.1` - FastAPI web framework
- `uvicorn[standard]==0.24.0` - ASGI server
- `streamlit==1.28.1` - Streamlit web UI
- `python-dotenv==1.0.0` - Environment variable loader
- `authorizenet==1.0.7` - Authorize.Net Python SDK
- `pydantic==2.5.0` - Data validation
- `requests==2.31.0` - HTTP client (for Streamlit → FastAPI)

---

#### `.env.example`
**Purpose**: Template for environment variables

**Variables**:
```
AUTHNET_API_LOGIN_ID=your_api_login_id
AUTHNET_TRANSACTION_KEY=your_transaction_key
AUTHNET_SANDBOX=True
API_HOST=0.0.0.0
API_PORT=8000
STREAMLIT_PORT=8501
```

---

### Scripts

#### `start_api.bat`
**Purpose**: Windows batch script to start FastAPI server

**Command**: `python -m uvicorn api.main:app --host 0.0.0.0 --port 8000`

---

#### `start_streamlit.bat`
**Purpose**: Windows batch script to start Streamlit application

**Command**: `streamlit run streamlit_app.py --server.port 8501`

---

### Documentation Files

#### `README.md`
**Purpose**: Main project documentation

**Contents**:
- Project overview and features
- Tech stack
- Setup instructions
- API endpoint documentation
- Usage examples
- Testing information

---

#### `Architecture.md`
**Purpose**: Architecture and design documentation

**Contents**:
- System architecture overview
- Flow diagrams
- Design trade-offs
- Compliance considerations
- Database schema (future/planned)

---

#### `IDEMPOTENCY_RETRY_DESIGN.md`
**Purpose**: Design documentation for idempotency and retry features

**Contents**:
- Idempotency design decisions
- Retry strategy details
- Implementation approach
- Examples and use cases

---

#### `SUBSCRIPTION_IMPLEMENTATION_REVIEW.md`
**Purpose**: Subscription feature implementation details

**Contents**:
- ARB API integration approach
- MVP vs. full implementation
- API endpoints specification
- Implementation phases

---

#### `FEATURE_SPECIFICATION.md`
**Purpose**: Advanced features specification document

**Contents**:
- Subscriptions/recurring billing specs
- Webhooks specification
- Distributed tracing design
- Scalability considerations
- Compliance requirements

---

#### `SANDBOX_TEST_CARDS.md`
**Purpose**: Authorize.Net sandbox test card numbers reference

**Contents**:
- Test card numbers for different card types
- Test scenarios (approved, declined, error)
- Card validation examples

---

#### `AUTHORIZATION_DEBUG_GUIDE.md`
**Purpose**: Debugging guide for authorization flows

**Contents**:
- Common authorization issues
- Troubleshooting steps
- Error code reference

---

#### `AUTHORIZE_FUNCTION_EXPLANATION.md`
**Purpose**: Detailed explanation of authorization function

**Contents**:
- Authorization flow explanation
- Code walkthrough
- Examples

---

#### `CAPTURE_TRANSACTION_ID_GUIDE.md`
**Purpose**: Guide for capture operations

**Contents**:
- Transaction ID handling
- Capture flow explanation
- Common issues and solutions

---

## Module Dependencies

```
┌─────────────────┐
│  streamlit_app  │
│      .py        │
└────────┬────────┘
         │ HTTP (REST API)
         ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   api/main.py   │────▶│ payment_service │────▶│ Authorize.Net   │
│                 │     │      .py        │     │      API        │
│                 │     └─────────────────┘     └─────────────────┘
│                 │
│                 │     ┌─────────────────┐
│                 │────▶│subscription_    │
│                 │     │  service.py     │
│                 │     └─────────────────┘
│                 │
│                 │     ┌─────────────────┐
│                 │────▶│  idempotency.py │
│                 │     └─────────────────┘
│                 │
│                 │     ┌─────────────────┐
│                 └────▶│    config.py    │
│                       └─────────────────┘
```

---

## Data Flow

### Purchase Flow
```
1. User (Streamlit) → POST /purchase → FastAPI
2. FastAPI → Check idempotency → PaymentService
3. PaymentService → Authorize.Net API (with retries)
4. Authorize.Net → Response → PaymentService
5. PaymentService → Parse response → FastAPI
6. FastAPI → Cache idempotency response → Return to Streamlit
```

### Subscription Flow
```
1. User (Streamlit) → POST /subscriptions → FastAPI
2. FastAPI → Check idempotency → SubscriptionService
3. SubscriptionService → Authorize.Net ARB API
4. Authorize.Net → Subscription ID → SubscriptionService
5. SubscriptionService → Return subscription data → FastAPI
6. FastAPI → Cache idempotency response → Return to Streamlit
```

---

## Key Design Decisions

### 1. In-Memory Idempotency Store
- **Why**: Simple, fast, no external dependencies
- **Trade-off**: Lost on restart, single-instance only
- **Future**: Upgrade to Redis for multi-instance support

### 2. No Local Database (MVP)
- **Why**: Simpler architecture, leverage Authorize.Net as source of truth
- **Trade-off**: Slower lookups, no local caching
- **Future**: Add PostgreSQL for subscriptions and transactions

### 3. Service Layer Separation
- **Why**: Separation of concerns, testability, reusability
- **Structure**: `payment_service.py` and `subscription_service.py` as separate services

### 4. Retry Logic in Service Layer
- **Why**: Close to API calls, handles transient errors automatically
- **Strategy**: Exponential backoff, 3 retries max

### 5. Direct API Integration (No Background Jobs)
- **Why**: MVP simplicity, Authorize.Net ARB handles recurring billing
- **Trade-off**: No custom retry logic for subscription payments
- **Future**: Add background scheduler for custom retry logic

---

## Development Guidelines

### Adding New Endpoints
1. Add Pydantic model in `api/main.py`
2. Add endpoint function with idempotency support
3. Update service layer if needed
4. Update Streamlit UI if user-facing
5. Update documentation

### Adding New Payment Operations
1. Add method to `PaymentService` class
2. Use `_execute_transaction()` for retry logic
3. Add endpoint in `api/main.py`
4. Parse response with `_parse_transaction_response()`

### Testing
- Use Authorize.Net sandbox test cards
- Test idempotency with duplicate keys
- Test retry logic with network failures
- Test error scenarios (declines, invalid cards)

---

## Future Enhancements

### Planned
- [ ] Database integration (PostgreSQL)
- [ ] Redis for idempotency (multi-instance support)
- [ ] Background job scheduler (Celery/APScheduler)
- [ ] Webhook handlers
- [ ] Distributed tracing
- [ ] Audit logging
- [ ] Rate limiting
- [ ] Authentication/Authorization

### Under Consideration
- [ ] Payment profiles (CIM integration)
- [ ] Multi-currency support
- [ ] Fraud detection integration
- [ ] Recurring payment retry logic
- [ ] Email notifications

