# Capture Transaction ID Guide

## ⚠️ Important: Using Correct Transaction ID for Capture

When you authorize a transaction, the response contains **two different transaction IDs**:

1. **`authnet_transaction_id`** - Authorize.Net's actual transaction ID (numeric, e.g., "12345678")
2. **`reference_id`** - Our internal UUID for tracking (e.g., "550e8400-...")
3. **`transaction_id`** - Primary ID (Authorize.Net's ID if available, else reference_id)

## The Problem

For **capture**, **void**, and **refund** operations, you **MUST use Authorize.Net's transaction ID**, not our UUID reference_id.

### ❌ Wrong (will fail):
```python
# Using reference_id (UUID)
capture(transaction_id="550e8400-e29b-41d4-a716-446655440000")
# Error: "A valid transaction ID is required"
```

### ✅ Correct:
```python
# Using Authorize.Net's transaction ID
capture(transaction_id="12345678")  # From authnet_transaction_id field
# Success!
```

## How to Get the Correct Transaction ID

### From Authorize Response:
```json
{
  "success": true,
  "transaction_id": "12345678",              // ← Can use this (if it's Authorize.Net's ID)
  "authnet_transaction_id": "12345678",      // ← ALWAYS use this for capture!
  "reference_id": "550e8400-...",            // ← Don't use this for capture
  "message": "Authorization approved"
}
```

### Best Practice:
**Always use `authnet_transaction_id` for capture/void/refund operations.**

## Example Workflow

### Step 1: Authorize
```python
response = authorize(
    amount=100.00,
    card_number="4111111111111111",
    exp_date="1225",
    card_code="123"
)

# Response:
{
    "success": true,
    "authnet_transaction_id": "60021754321",  // ← Save this!
    "transaction_id": "60021754321",
    "reference_id": "550e8400-..."
}
```

### Step 2: Capture (using correct ID)
```python
# ✅ CORRECT: Use authnet_transaction_id
capture(
    transaction_id=response["authnet_transaction_id"],  // "60021754321"
    amount=100.00  // Optional
)

# ❌ WRONG: Using reference_id
capture(
    transaction_id=response["reference_id"],  // "550e8400-..." - Will fail!
)
```

## Updated Streamlit UI

The Streamlit interface now automatically uses the correct transaction ID:

- When you authorize, it stores `authnet_transaction_id` in session state
- When you go to the Capture page, it pre-fills with the correct ID
- If `authnet_transaction_id` is not available, it shows a warning

## Troubleshooting

### Error: "A valid transaction ID is required"

**Cause:** Using UUID reference_id instead of Authorize.Net's transaction ID

**Solution:** 
1. Check the authorization response
2. Use the `authnet_transaction_id` field (not `reference_id`)
3. Ensure it's not None or empty

### Error: "Transaction ID is required"

**Cause:** Empty or None transaction ID passed to capture

**Solution:**
1. Make sure authorization was successful
2. Extract `authnet_transaction_id` from the response
3. Pass it to capture() function

## Response Fields Explained

| Field | Description | Use For |
|-------|-------------|---------|
| `authnet_transaction_id` | Authorize.Net's actual transaction ID | ✅ Capture, Void, Refund |
| `reference_id` | Our UUID for internal tracking | ✅ Logging, database records |
| `transaction_id` | Primary ID (Authorize.Net's if available) | ✅ Display, general use |

## Code Example

```python
from payment_service import PaymentService

ps = PaymentService()

# 1. Authorize
auth_result = ps.authorize(
    amount=100.00,
    card_number="4111111111111111",
    exp_date="1225",
    card_code="123"
)

if auth_result["success"]:
    # 2. Get the correct transaction ID
    authnet_trans_id = auth_result["authnet_transaction_id"]
    
    if authnet_trans_id:
        # 3. Capture using Authorize.Net's transaction ID
        capture_result = ps.capture(
            transaction_id=authnet_trans_id,  # Use authnet_transaction_id!
            amount=100.00
        )
        
        if capture_result["success"]:
            print("Capture successful!")
        else:
            print(f"Capture failed: {capture_result['error']}")
    else:
        print("Error: No Authorize.Net transaction ID in authorization response")
else:
    print(f"Authorization failed: {auth_result['error']}")
```

## Summary

✅ **Always use `authnet_transaction_id` for capture/void/refund**  
❌ **Never use `reference_id` (UUID) for capture/void/refund**  
✅ **`transaction_id` field is fine IF it contains Authorize.Net's ID**  
⚠️ **Check that `authnet_transaction_id` is not None before using it**
