# Detailed Explanation: authorize() Function

## Overview

The `authorize()` function performs an **authorization-only** transaction with Authorize.Net. This reserves funds on the customer's card but does **NOT** charge them. The funds are held until you either:
1. **Capture** the authorization (using `capture()`) - charges the card
2. The authorization expires (typically 30 days)
3. The authorization is **voided** (using `void()`)

---

## Function Signature

```python
def authorize(
    self, 
    amount: float, 
    card_number: str, 
    exp_date: str, 
    card_code: Optional[str] = None
) -> Dict[str, Any]:
```

### Parameters:
- **`amount`**: The amount to authorize (e.g., `100.00`)
- **`card_number`**: Credit card number (e.g., `"4111111111111111"`)
- **`exp_date`**: Expiration date in `MMYY` or `YYYY-MM` format (e.g., `"1225"` or `"2025-12"`)
- **`card_code`**: CVV/CVC code (optional but recommended for security)

---

## Step-by-Step Flow

### **Step 1: Generate Unique Reference ID**

```python
reference_id = self._generate_reference_id()
```

**What happens:**
- Generates a UUID4 (e.g., `"550e8400-e29b-41d4-a716-446655440000"`)
- This ID is used to track the transaction in our system
- Ensures every transaction has a unique identifier, even if Authorize.Net doesn't return one

**Why:** Provides traceability and helps with debugging/logging

---

### **Step 2: Create Payment Object**

```python
payment = self._create_payment_with_card(card_number, exp_date, card_code)
```

**What happens internally:**

1. **Normalize Card Number:**
   ```python
   # Removes spaces and dashes: "4111-1111-1111-1111" → "4111111111111111"
   card_number = self._normalize_card_number(card_number)
   ```

2. **Create Credit Card Object:**
   ```python
   credit_card = apicontractsv1.creditCardType()
   credit_card.cardNumber = normalized_card_number
   credit_card.expirationDate = exp_date  # e.g., "1225"
   credit_card.cardCode = card_code  # If provided
   ```

3. **Wrap in Payment Object:**
   ```python
   payment = apicontractsv1.paymentType()
   payment.creditCard = credit_card
   ```

**Why:** Authorize.Net SDK requires structured objects, not raw strings

---

### **Step 3: Create Transaction Request**

```python
transaction_request = self._create_transaction_request(
    transaction_type=TransactionType.AUTH_ONLY,  # "authOnlyTransaction"
    amount=amount,
    payment=payment
)
```

**What happens:**

1. Creates a `transactionRequestType` object
2. Sets the transaction type to `"authOnlyTransaction"` (authorization only, no capture)
3. Sets the amount (e.g., `100.00`)
4. Attaches the payment object with card details

**Transaction Type Explained:**
- `AUTH_ONLY` = Authorization only (reserves funds, doesn't charge)
- Different from `AUTH_CAPTURE` (authorizes AND charges in one step)

---

### **Step 4: Execute Transaction with Authorize.Net**

```python
response = self._execute_transaction(transaction_request)
```

**What happens internally:**

1. **Create Merchant Authentication:**
   ```python
   merchant_auth = apicontractsv1.merchantAuthenticationType()
   merchant_auth.name = self.api_login_id  # Your API Login ID
   merchant_auth.transactionKey = self.transaction_key  # Your Transaction Key
   ```

2. **Create API Request:**
   ```python
   api_request = apicontractsv1.createTransactionRequest()
   api_request.merchantAuthentication = merchant_auth
   api_request.transactionRequest = transaction_request
   ```

3. **Execute via Controller:**
   ```python
   controller = createTransactionController(api_request)
   controller.execute()  # Sends request to Authorize.Net API
   response = controller.getresponse()  # Gets response
   ```

**What Authorize.Net Does:**
- Validates your credentials
- Validates the card (card number, expiration, CVV if provided)
- Checks if funds are available
- **Reserves the amount** (but doesn't charge it)
- Returns a transaction response with status

---

### **Step 5: Parse Response**

```python
return self._parse_transaction_response(response, "Authorization", reference_id)
```

**What happens:**

1. **Extract Transaction ID:**
   ```python
   authnet_trans_id = getattr(trans_response, 'transId', None)
   # If Authorize.Net provides ID, use it; otherwise use our reference_id
   transaction_id = authnet_trans_id if authnet_trans_id else reference_id
   ```

2. **Build Response Dictionary:**
   ```python
   result = {
       "transaction_id": transaction_id,  # Primary ID for tracking
       "reference_id": reference_id,  # Our UUID
       "authnet_transaction_id": authnet_trans_id,  # Authorize.Net's ID (if available)
       "response_code": trans_response.responseCode,  # "1" = approved, "2" = declined
       "success": True/False,
       "message": "Authorization approved" / error message,
       "auth_code": authorization_code  # If successful
   }
   ```

---

## Example Flow Diagram

```
User calls authorize(amount=100.00, card="4111...", exp="1225", cvv="123")
    │
    ├─► Generate UUID: "550e8400-e29b-41d4-a716-446655440000"
    │
    ├─► Create Payment Object
    │   ├─► Normalize card: "4111-1111-1111" → "4111111111111111"
    │   └─► Create creditCardType object
    │
    ├─► Create Transaction Request
    │   ├─► Type: "authOnlyTransaction"
    │   ├─► Amount: 100.00
    │   └─► Payment: [card object]
    │
    ├─► Execute with Authorize.Net
    │   ├─► Authenticate with API credentials
    │   ├─► Send request to Authorize.Net
    │   ├─► Authorize.Net validates card
    │   ├─► Authorize.Net reserves $100 (doesn't charge)
    │   └─► Returns response
    │
    └─► Parse & Return Response
        ├─► Extract transaction ID
        ├─► Check success/error
        └─► Return formatted dictionary
```

---

## Success Response Example

```json
{
  "success": true,
  "transaction_id": "12345678",  // Authorize.Net's transaction ID
  "reference_id": "550e8400-e29b-41d4-a716-446655440000",  // Our UUID
  "authnet_transaction_id": "12345678",  // Authorize.Net's ID
  "response_code": "1",  // 1 = approved
  "message": "This transaction has been approved.",
  "auth_code": "AUTH123"  // Authorization code
}
```

---

## Error Response Example

```json
{
  "success": false,
  "transaction_id": "550e8400-e29b-41d4-a716-446655440000",  // Falls back to our UUID
  "reference_id": "550e8400-e29b-41d4-a716-446655440000",
  "authnet_transaction_id": null,
  "response_code": "2",  // 2 = declined
  "error": "The credit card number is invalid.",
  "message": "This transaction has been declined."
}
```

---

## Exception Handling

```python
except Exception as e:
    return {
        "success": False,
        "error": f"Authorization failed: {str(e)}",
        "reference_id": reference_id,
        "transaction_id": reference_id
    }
```

**What happens:**
- Catches any unexpected errors (network issues, API errors, etc.)
- Returns error response with reference ID
- Ensures the transaction is traceable even if it fails

---

## Key Concepts

### **Authorization vs Purchase**

| Operation | What It Does | When to Use |
|-----------|-------------|-------------|
| **Authorize** | Reserves funds, doesn't charge | When you want to verify funds before shipping products |
| **Purchase** | Authorizes AND charges immediately | When you want to complete payment right away |

### **Two-Step Process**

```
Step 1: authorize() → Reserves funds
Step 2: capture() → Charges the reserved funds
```

**Use Case:** E-commerce where you want to:
1. Authorize when customer places order
2. Capture when you ship the product
3. Void if order is cancelled before shipping

---

## Security Features

1. **CVV Validation:** Optional but recommended (`card_code` parameter)
2. **Card Number Normalization:** Removes spaces/dashes for consistency
3. **API Credentials:** Stored securely in config, never in code
4. **Sandbox Mode:** Can test without real transactions

---

## Next Steps After Authorization

1. **Capture:** Call `capture(transaction_id, amount)` to charge the card
2. **Void:** Call `void(transaction_id)` to cancel (same day, before settlement)
3. **Let Expire:** Authorization expires after ~30 days if not captured

---

## Important Notes

⚠️ **Authorization holds funds** but doesn't charge them  
⚠️ **Authorizations expire** after ~30 days  
⚠️ **Must capture or void** to complete the transaction  
⚠️ **Use transaction_id** from response for capture/void operations
