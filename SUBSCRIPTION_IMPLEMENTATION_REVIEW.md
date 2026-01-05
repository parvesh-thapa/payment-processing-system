# Subscription / Recurring Billing - Implementation Review

## Overview

This document reviews all the changes needed to implement Subscriptions/Recurring Billing using Authorize.Net's Automated Recurring Billing (ARB) API.

---

## 1. Authorize.Net ARB API Integration

### 1.1 What is ARB?
- **Automated Recurring Billing (ARB)** - Authorize.Net's service for managing subscriptions
- Handles automatic recurring charges based on billing intervals
- Supports multiple billing intervals (daily, weekly, monthly, quarterly, annually)
- Manages subscription lifecycle (active, suspended, canceled, expired)

### 1.2 Key ARB Operations

| Operation | Description | API Endpoint |
|-----------|-------------|--------------|
| **Create Subscription** | Set up a new recurring billing subscription | `ARBCreateSubscriptionRequest` |
| **Get Subscription** | Retrieve subscription details | `ARBGetSubscriptionStatusRequest` |
| **Update Subscription** | Modify subscription (amount, interval, dates) | `ARBUpdateSubscriptionRequest` |
| **Cancel Subscription** | Cancel/terminate a subscription | `ARBCancelSubscriptionRequest` |

### 1.3 Required SDK Imports
```python
from authorizenet import apicontractsv1
from authorizenet.apicontrollers import (
    ARBCreateSubscriptionController,
    ARBGetSubscriptionStatusController,
    ARBUpdateSubscriptionController,
    ARBCancelSubscriptionController
)
```

---

## 2. Changes Required

### 2.1 **New Files to Create**

#### A. `subscription_service.py` (NEW)
**Purpose**: Service layer for subscription operations

**Key Methods:**
- `create_subscription()` - Create new subscription via ARB API
- `get_subscription()` - Retrieve subscription status from ARB
- `update_subscription()` - Update subscription details
- `cancel_subscription()` - Cancel subscription
- `pause_subscription()` - Pause subscription (update to suspended)
- `resume_subscription()` - Resume subscription (update to active)

**Dependencies:**
- Uses existing `PaymentService` for authentication
- Integrates with ARB API controllers
- Returns standardized response format

---

#### B. `subscription_scheduler.py` (NEW - Optional for MVP)
**Purpose**: Background job scheduler for processing recurring charges

**Key Methods:**
- `schedule_recurring_charges()` - Check and process due subscriptions
- `process_subscription_payment()` - Charge a subscription
- `handle_failed_payment()` - Retry logic for failed charges

**Note**: 
- For MVP, we can use a simple approach (manual trigger or cron job)
- Advanced: Use APScheduler or Celery for production

---

#### C. `models.py` (NEW - If we want database)
**Purpose**: Database models for subscription tracking

**Key Models:**
```python
class Subscription:
    subscription_id: str (PK)  # Authorize.Net subscription ID
    customer_id: str
    plan_name: str
    amount: float
    interval: str  # daily, weekly, monthly, yearly
    status: str  # active, paused, cancelled, expired
    start_date: datetime
    next_billing_date: datetime
    trial_end_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime
```

**Note**: 
- For MVP without database, we can skip this and rely on ARB API
- Database provides local caching and faster lookups
- Decision needed: Store locally or query ARB API each time?

---

#### D. Update `api/main.py`
**New Endpoints to Add:**

```python
POST   /subscriptions                    # Create subscription
GET    /subscriptions                    # List subscriptions (optional)
GET    /subscriptions/{id}               # Get subscription details
PUT    /subscriptions/{id}               # Update subscription
POST   /subscriptions/{id}/pause         # Pause subscription
POST   /subscriptions/{id}/resume        # Resume subscription
POST   /subscriptions/{id}/cancel        # Cancel subscription
GET    /subscriptions/{id}/history       # Get billing history (optional)
```

**New Pydantic Models:**
```python
class CreateSubscriptionRequest(BaseModel):
    plan_name: str
    amount: float
    interval: str  # daily, weekly, monthly, yearly
    card_number: str
    exp_date: str
    card_code: Optional[str]
    start_date: Optional[datetime]  # Default: today
    trial_days: Optional[int]  # Default: 0
    customer_email: Optional[str]
    customer_first_name: Optional[str]
    customer_last_name: Optional[str]

class UpdateSubscriptionRequest(BaseModel):
    amount: Optional[float]
    interval: Optional[str]
    next_billing_date: Optional[datetime]

class SubscriptionResponse(BaseModel):
    subscription_id: str
    status: str
    amount: float
    interval: str
    next_billing_date: datetime
    # ... other fields
```

---

#### E. Update `payment_service.py`
**Changes:**
- No changes needed - subscription service will be separate
- Can reuse authentication methods (`_get_merchant_auth()`)
- Or extract shared utilities to a base class

---

### 2.2 **Dependencies to Add**

#### Option 1: Simple Approach (No Database, No Scheduler)
```python
# No new dependencies needed
# Use existing: authorizenet SDK (already installed)
```

#### Option 2: With Database (SQLite)
```python
# Add to requirements.txt:
sqlalchemy==2.0.23  # Already had this before, may need to add back
```

#### Option 3: With Scheduler (Production-Ready)
```python
# Add to requirements.txt:
apscheduler==3.10.4  # For background job scheduling
# OR
celery==5.3.4  # More robust, requires message broker (Redis/RabbitMQ)
```

**Recommendation**: Start with Option 1 (Simple), add database/scheduler later if needed.

---

### 2.3 **Configuration Changes**

#### Update `config.py` (Optional)
```python
# Add subscription-related config if needed:
SUBSCRIPTION_RETRY_ATTEMPTS = 3
SUBSCRIPTION_GRACE_PERIOD_DAYS = 7
```

---

## 3. Implementation Approach

### 3.1 **MVP Approach (Simplest)**

**What We'll Build:**
1. ✅ Subscription Service (`subscription_service.py`)
   - CRUD operations using ARB API
   - No local database (query ARB API directly)
   - Basic error handling

2. ✅ API Endpoints (`api/main.py`)
   - Create, Get, Update, Cancel subscriptions
   - Idempotency support (reuse existing idempotency code)
   - Standardized responses

3. ❌ **NO** Background Scheduler (for MVP)
   - Authorize.Net ARB handles automatic billing
   - No need for local scheduler

4. ❌ **NO** Database (for MVP)
   - Store subscription IDs only if needed
   - Query ARB API for details

**Pros:**
- Simple and fast to implement
- Leverages Authorize.Net's built-in scheduling
- Less code to maintain

**Cons:**
- Requires API call to ARB for every subscription lookup
- No local caching
- Limited customization of billing logic

---

### 3.2 **Advanced Approach (Future Enhancement)**

**What We'd Add:**
1. Database storage for subscriptions (local cache + history)
2. Background scheduler for custom billing logic
3. Retry logic for failed payments
4. Email notifications
5. Subscription analytics

---

## 4. Detailed Component Changes

### 4.1 **Subscription Service Structure**

```python
class SubscriptionService:
    def __init__(self):
        # Reuse credentials from Config
        self.api_login_id = Config.API_LOGIN_ID
        self.transaction_key = Config.TRANSACTION_KEY
    
    def _get_merchant_auth(self):
        # Reuse or extract from PaymentService
    
    def create_subscription(
        self,
        plan_name: str,
        amount: float,
        interval: str,
        card_number: str,
        exp_date: str,
        card_code: Optional[str] = None,
        start_date: Optional[datetime] = None,
        trial_days: Optional[int] = None,
        customer_info: Optional[dict] = None
    ) -> Dict[str, Any]:
        """
        Create a subscription using ARB API.
        
        Returns:
            {
                "success": bool,
                "subscription_id": str,  # Authorize.Net subscription ID
                "status": str,
                "next_billing_date": datetime,
                "error": str (if failed)
            }
        """
    
    def get_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Get subscription status from ARB API."""
    
    def update_subscription(
        self,
        subscription_id: str,
        amount: Optional[float] = None,
        interval: Optional[str] = None,
        next_billing_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Update subscription details."""
    
    def cancel_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Cancel subscription."""
    
    def pause_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Pause subscription (update status to suspended)."""
    
    def resume_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Resume subscription (update status to active)."""
```

---

### 4.2 **ARB API Integration Details**

#### Creating a Subscription

**Required Fields:**
- Merchant authentication (API Login ID + Transaction Key)
- Subscription name
- Payment schedule (interval, length, start date)
- Amount
- Payment method (credit card)
- Customer information (optional but recommended)

**ARB Request Structure:**
```python
subscription = apicontractsv1.ARBSubscriptionType()
subscription.name = "Monthly Subscription"
subscription.paymentSchedule = payment_schedule  # interval, length, startDate
subscription.amount = 29.99
subscription.payment = payment  # creditCard + billing info
subscription.billTo = bill_to  # customer info
```

---

### 4.3 **Subscription Status Values**

Authorize.Net ARB subscription statuses:
- `active` - Subscription is active and billing
- `suspended` - Subscription is paused
- `canceled` - Subscription is canceled
- `expired` - Subscription has expired
- `terminated` - Subscription was terminated

---

### 4.4 **Billing Intervals**

Supported intervals in ARB:
- `days` - Daily billing
- `months` - Monthly billing
- `days` (with specific number) - Custom interval (e.g., every 14 days)

**Note**: Weekly billing requires "7 days", yearly requires "12 months"

---

## 5. Error Handling

### 5.1 **Common ARB API Errors**

| Error Code | Description | Handling |
|------------|-------------|----------|
| `E00003` | Invalid credit card | Return 400 Bad Request |
| `E00027` | Duplicate subscription | Return 409 Conflict (use idempotency) |
| `E00039` | Invalid subscription ID | Return 404 Not Found |
| `E00040` | Cannot cancel expired subscription | Return 400 Bad Request |

### 5.2 **Retry Logic**
- Apply same retry logic as payment service
- Network errors → retry with exponential backoff
- Business logic errors → don't retry

---

## 6. Idempotency Support

### 6.1 **Idempotency for Subscriptions**
- Reuse existing `idempotency.py` module
- Apply to `POST /subscriptions` (create)
- Apply to `PUT /subscriptions/{id}` (update)
- Apply to `POST /subscriptions/{id}/cancel` (cancel)

**Idempotency Key Usage:**
```http
POST /subscriptions
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
```

---

## 7. Testing Strategy

### 7.1 **Sandbox Testing**
- Use Authorize.Net sandbox for testing
- Test card numbers work for subscriptions
- Test subscription lifecycle (create → active → cancel)

### 7.2 **Test Cases**

1. **Create Subscription**
   - ✅ Valid subscription creation
   - ✅ Invalid credit card
   - ✅ Duplicate subscription (idempotency)
   - ✅ Missing required fields

2. **Get Subscription**
   - ✅ Valid subscription ID
   - ✅ Invalid subscription ID
   - ✅ Canceled subscription

3. **Update Subscription**
   - ✅ Update amount
   - ✅ Update interval
   - ✅ Update next billing date
   - ✅ Invalid subscription ID

4. **Cancel Subscription**
   - ✅ Cancel active subscription
   - ✅ Cancel already canceled subscription
   - ✅ Invalid subscription ID

---

## 8. API Endpoint Design

### 8.1 **Create Subscription**

```http
POST /subscriptions
Content-Type: application/json
Idempotency-Key: <uuid> (optional)

{
  "plan_name": "Monthly Premium",
  "amount": 29.99,
  "interval": "monthly",
  "card_number": "4111111111111111",
  "exp_date": "1225",
  "card_code": "123",
  "start_date": "2024-01-01T00:00:00Z",  # Optional
  "trial_days": 7,  # Optional
  "customer_email": "customer@example.com",  # Optional
  "customer_first_name": "John",  # Optional
  "customer_last_name": "Doe"  # Optional
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "subscription_id": "123456789",
    "status": "active",
    "plan_name": "Monthly Premium",
    "amount": 29.99,
    "interval": "monthly",
    "next_billing_date": "2024-02-01T00:00:00Z",
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

---

### 8.2 **Get Subscription**

```http
GET /subscriptions/123456789
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "subscription_id": "123456789",
    "status": "active",
    "plan_name": "Monthly Premium",
    "amount": 29.99,
    "interval": "monthly",
    "next_billing_date": "2024-02-01T00:00:00Z",
    "start_date": "2024-01-01T00:00:00Z"
  }
}
```

---

### 8.3 **Update Subscription**

```http
PUT /subscriptions/123456789
Content-Type: application/json
Idempotency-Key: <uuid> (optional)

{
  "amount": 39.99,  # Optional
  "interval": "monthly",  # Optional
  "next_billing_date": "2024-02-15T00:00:00Z"  # Optional
}
```

---

### 8.4 **Cancel Subscription**

```http
POST /subscriptions/123456789/cancel
Idempotency-Key: <uuid> (optional)
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "subscription_id": "123456789",
    "status": "canceled",
    "canceled_at": "2024-01-15T10:30:00Z"
  }
}
```

---

### 8.5 **Pause/Resume Subscription**

```http
POST /subscriptions/123456789/pause
POST /subscriptions/123456789/resume
```

---

## 9. Implementation Checklist

### Phase 1: Core Subscription Service (MVP)
- [ ] Create `subscription_service.py`
- [ ] Implement `create_subscription()` method
- [ ] Implement `get_subscription()` method
- [ ] Implement `update_subscription()` method
- [ ] Implement `cancel_subscription()` method
- [ ] Implement `pause_subscription()` method
- [ ] Implement `resume_subscription()` method
- [ ] Add error handling and retry logic
- [ ] Add logging

### Phase 2: API Integration
- [ ] Add subscription endpoints to `api/main.py`
- [ ] Create Pydantic request/response models
- [ ] Add idempotency support to subscription endpoints
- [ ] Add validation for subscription requests
- [ ] Update root endpoint to include subscription routes

### Phase 3: Testing
- [ ] Test subscription creation in sandbox
- [ ] Test subscription retrieval
- [ ] Test subscription updates
- [ ] Test subscription cancellation
- [ ] Test idempotency
- [ ] Test error scenarios

### Phase 4: Documentation (Optional)
- [ ] Update README with subscription endpoints
- [ ] Add subscription examples
- [ ] Document subscription statuses

---

## 10. Design Decisions Needed

### 10.1 **Database Storage**
**Question**: Should we store subscriptions locally?

**Options:**
1. **No Database (MVP)** - Query ARB API each time
   - ✅ Simpler
   - ✅ Single source of truth (ARB)
   - ❌ Slower lookups
   - ❌ API rate limits

2. **With Database** - Cache subscription data locally
   - ✅ Faster lookups
   - ✅ Can store additional metadata
   - ❌ Need to sync with ARB
   - ❌ More complexity

**Recommendation**: Start without database (MVP), add later if needed.

---

### 10.2 **Background Scheduler**
**Question**: Do we need a local scheduler?

**Options:**
1. **No Scheduler (MVP)** - Use ARB's built-in scheduling
   - ✅ Authorize.Net handles all billing
   - ✅ Less code to maintain
   - ❌ Less control over billing logic
   - ❌ Can't customize retry logic

2. **With Scheduler** - Local job scheduler
   - ✅ Full control over billing
   - ✅ Custom retry logic
   - ✅ Can add features (notifications, etc.)
   - ❌ More complexity
   - ❌ Need to ensure no duplicate charges

**Recommendation**: Start without scheduler (MVP), ARB handles billing automatically.

---

### 10.3 **Subscription ID Format**
**Question**: Use Authorize.Net's subscription ID or generate our own?

**Options:**
1. **Use ARB Subscription ID** (Recommended)
   - ✅ Direct mapping to ARB
   - ✅ Simpler
   - ✅ No translation needed

2. **Generate Our Own ID**
   - ✅ Can add prefix/suffix
   - ✅ More control
   - ❌ Need to map to ARB IDs
   - ❌ More complex

**Recommendation**: Use ARB subscription ID directly.

---

## 11. Code Structure Preview

```
project/
├── subscription_service.py       # NEW - Subscription service layer
├── payment_service.py            # Existing - No changes needed
├── idempotency.py                # Existing - Reuse for subscriptions
├── api/
│   └── main.py                   # MODIFY - Add subscription endpoints
├── config.py                     # Existing - No changes needed (or add subscription config)
└── requirements.txt              # Existing - No changes needed (authorizenet already installed)
```

---

## 12. Summary

### What We're Building (MVP)
1. ✅ Subscription Service (`subscription_service.py`)
   - Create, Get, Update, Cancel, Pause, Resume subscriptions
   - Uses Authorize.Net ARB API
   - Standardized response format

2. ✅ API Endpoints (`api/main.py`)
   - 7 new endpoints for subscription management
   - Idempotency support
   - Request/response validation

3. ✅ Error Handling & Retry Logic
   - Reuse retry logic from payment service
   - Handle ARB API errors

4. ❌ **NO** Database (for MVP)
5. ❌ **NO** Background Scheduler (for MVP)
6. ❌ **NO** Webhooks (separate feature)

### Key Benefits
- Leverages Authorize.Net's built-in recurring billing
- Simple implementation (no database, no scheduler)
- Full subscription lifecycle management
- Idempotency support for safe retries

### Estimated Complexity
- **Low-Medium**: ~200-300 lines of new code
- **Time**: 2-4 hours for MVP implementation
- **Dependencies**: No new dependencies (authorizenet SDK already installed)

---

## Next Steps

1. **Review and Approve** this implementation approach
2. **Start Implementation** with subscription service
3. **Test** in sandbox environment
4. **Iterate** based on feedback

Ready to proceed with implementation? 🚀
