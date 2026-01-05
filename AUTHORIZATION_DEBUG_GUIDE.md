# Authorization Debug Guide

## Problem: authnet_transaction_id is None

If you're seeing `authnet_transaction_id: None` in your authorization response, this means Authorize.Net did not return a transaction ID. **You cannot capture a transaction without a transaction ID.**

## Common Causes

### 1. Authorization Actually Failed
Even if `success: True`, if `response_code` is not `"1"`, the authorization may have failed:
- Response Code `1` = Approved ✅
- Response Code `2` = Declined ❌
- Response Code `3` = Error ❌
- Response Code `4` = Held for Review ⚠️

### 2. Sandbox Issues
Sometimes Authorize.Net sandbox doesn't return a transaction ID even for successful transactions. This is a known issue in sandbox mode.

### 3. Test Mode vs Live Mode
If your sandbox account is in "Test Mode" instead of "Live Mode", transactions may not return IDs.

## How to Check Your Authorization Response

Look for these fields:

```json
{
  "success": true/false,
  "response_code": "1",  // ← Check this! Should be "1" for approved
  "authnet_transaction_id": "12345678" or null,  // ← Must have value
  "message": "...",
  "error": "..."
}
```

## Solutions

### Solution 1: Check Response Code
If `response_code` is not `"1"`, the authorization failed. Fix the authorization issue first.

### Solution 2: Verify Sandbox Settings
1. Log into https://sandbox.authorize.net/
2. Check your account settings
3. Ensure you're using sandbox API credentials
4. Try a different test card number

### Solution 3: Use Purchase Instead
If authorization keeps failing, use `purchase()` (auth + capture) instead of separate authorize + capture:

```python
# Instead of:
authorize() → capture()

# Use:
purchase()  # Does both in one step
```

### Solution 4: Check Transaction in Merchant Interface
1. Log into https://sandbox.authorize.net/
2. Go to Unsettled Transactions
3. Check if your authorization appears there
4. If it does, use that transaction ID for capture

## What NOT to Do

❌ **Don't use UUID for capture:**
```python
# This will fail:
capture(transaction_id="5b8014ad-abbe-4fff-b8ef-60a0f7c2d9a4")  # UUID won't work!
```

✅ **Use Authorize.Net's transaction ID:**
```python
# This will work:
capture(transaction_id="60021754321")  # Numeric ID from Authorize.Net
```

## Debugging Steps

1. **Check the full authorization response:**
   ```python
   result = authorize(...)
   print(result)  # Check all fields
   ```

2. **Verify response_code:**
   ```python
   if result.get("response_code") == "1":
       print("Approved")
   else:
       print(f"Failed with code: {result.get('response_code')}")
   ```

3. **Check authnet_transaction_id:**
   ```python
   if result.get("authnet_transaction_id"):
       print(f"Transaction ID: {result['authnet_transaction_id']}")
   else:
       print("WARNING: No transaction ID returned!")
   ```

4. **Test with a simple purchase:**
   ```python
   # Try purchase instead to see if it works
   result = purchase(amount=10.00, card_number="4111111111111111", ...)
   ```

## Updated Code Behavior

The code now:
- ✅ Detects UUIDs and prevents capture with them
- ✅ Warns when transaction ID is None
- ✅ Validates response codes
- ✅ Provides clear error messages

## Example: Proper Authorization Flow

```python
# Step 1: Authorize
auth_result = authorize(
    amount=100.00,
    card_number="4111111111111111",
    exp_date="1225",
    card_code="123"
)

# Step 2: Check if successful AND has transaction ID
if auth_result.get("success") and auth_result.get("authnet_transaction_id"):
    trans_id = auth_result["authnet_transaction_id"]
    
    # Step 3: Capture
    capture_result = capture(transaction_id=trans_id)
    
    if capture_result.get("success"):
        print("Capture successful!")
    else:
        print(f"Capture failed: {capture_result.get('error')}")
else:
    print("Authorization failed or no transaction ID returned")
    print(f"Response code: {auth_result.get('response_code')}")
    print(f"Error: {auth_result.get('error')}")
```

## If Nothing Works

1. Try using `purchase()` instead of authorize + capture
2. Check Authorize.Net merchant interface for the transaction
3. Verify your API credentials are correct
4. Try a different test card number
5. Check Authorize.Net status page for any service issues

