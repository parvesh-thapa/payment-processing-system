# Authorize.Net Sandbox Test Card Numbers

## ⚠️ Important: Sandbox Validation Rules

**YES, Authorize.Net sandbox has a specific set of test card numbers that it validates. Any other card numbers will FAIL.**

### Key Points:
- ✅ **Only specific test card numbers work** in sandbox
- ❌ **Real card numbers will be rejected** in sandbox
- ❌ **Random/invalid card numbers will fail**
- ✅ **Any future expiration date works**
- ✅ **Any CVV works** (3 digits for most, 4 for Amex)

---

## Complete List of Test Card Numbers

### Visa Cards
```
4111111111111111  (Most commonly used)
4007000000027
4012888818888
```

**CVV:** Any 3-digit number (e.g., `123`, `999`, `000`)

---

### Mastercard Cards
```
5424000000000015  (Most commonly used)
2223000010309703
2223000010309711
```

**CVV:** Any 3-digit number

---

### American Express
```
370000000000002
```

**CVV:** Any 4-digit number (e.g., `1234`, `9999`)

---

### Discover
```
6011000000000012
```

**CVV:** Any 3-digit number

---

### JCB
```
3088000000000017
```

**CVV:** Any 3-digit number

---

### Diners Club / Carte Blanche
```
38000000000006
```

**CVV:** Any 3-digit number

---

## Test Card Requirements

### Expiration Date
- ✅ **Any future date** works
- Format: `MMYY` (e.g., `1225` for December 2025)
- Format: `YYYY-MM` (e.g., `2025-12`)
- ❌ Past dates will fail

### CVV / Card Code
- **Visa, Mastercard, Discover, JCB, Diners Club:** Any 3-digit number
- **American Express:** Any 4-digit number
- Examples: `123`, `999`, `000`, `456`

### Amount
- ✅ Any positive amount works
- ✅ Can test with small amounts (e.g., `0.01`, `1.00`)
- ✅ Can test with larger amounts (e.g., `1000.00`)

---

## What Happens with Invalid Cards?

### Real Card Numbers
```
Card: 4532-1234-5678-9010 (real card)
Result: ❌ DECLINED - "The credit card number is invalid"
```

### Random Numbers
```
Card: 1234567890123456
Result: ❌ DECLINED - "The credit card number is invalid"
```

### Wrong Test Card Format
```
Card: 4111111111111112 (one digit off)
Result: ❌ DECLINED - "The credit card number is invalid"
```

---

## Testing Different Scenarios

### Successful Authorization
```json
{
  "card_number": "4111111111111111",
  "exp_date": "1225",
  "card_code": "123",
  "amount": 100.00
}
Result: ✅ APPROVED
```

### Declined Transaction (Invalid Card)
```json
{
  "card_number": "1234567890123456",  // Invalid
  "exp_date": "1225",
  "card_code": "123",
  "amount": 100.00
}
Result: ❌ DECLINED - "The credit card number is invalid"
```

### Expired Card
```json
{
  "card_number": "4111111111111111",
  "exp_date": "1220",  // Past date
  "card_code": "123",
  "amount": 100.00
}
Result: ❌ DECLINED - "The credit card has expired"
```

---

## Special Test Scenarios

Authorize.Net sandbox also supports testing specific error scenarios using certain test card numbers. However, the basic test cards listed above will always return successful transactions.

### Testing Declines
- Use invalid card numbers (not in the test list)
- Use expired dates
- Use invalid CVV formats

---

## Best Practices for Testing

1. **Use the standard test cards** listed above
2. **Most common:** `4111111111111111` (Visa) - easiest to remember
3. **Test different card types** to ensure your code handles all formats
4. **Test with different amounts** to verify amount handling
5. **Test error scenarios** with invalid cards

---

## Example Test Cases

### Test Case 1: Visa Purchase
```python
{
    "amount": 50.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
}
Expected: ✅ Success
```

### Test Case 2: Mastercard Authorization
```python
{
    "amount": 100.00,
    "card_number": "5424000000000015",
    "exp_date": "2025-12",
    "card_code": "456"
}
Expected: ✅ Success
```

### Test Case 3: Amex Purchase
```python
{
    "amount": 75.50,
    "card_number": "370000000000002",
    "exp_date": "1225",
    "card_code": "1234"  # 4 digits for Amex
}
Expected: ✅ Success
```

### Test Case 4: Invalid Card (Should Fail)
```python
{
    "amount": 50.00,
    "card_number": "1234567890123456",  # Not a test card
    "exp_date": "1225",
    "card_code": "123"
}
Expected: ❌ Declined
```

---

## Summary

| Question | Answer |
|----------|--------|
| **Does sandbox validate specific cards?** | ✅ YES - Only specific test cards work |
| **Will other cards fail?** | ✅ YES - Real cards and random numbers fail |
| **Can I use any expiration date?** | ✅ YES - Any future date works |
| **Can I use any CVV?** | ✅ YES - Any valid CVV works |
| **Most common test card?** | `4111111111111111` (Visa) |

---

## References

- [Authorize.Net Testing Guide](https://developer.authorize.net/hello_world/testing_guide.html)
- [Authorize.Net Developer Documentation](https://developer.authorize.net/)
