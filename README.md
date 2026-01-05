# Authorize.Net Payment Integration Application

A comprehensive payment integration application using Authorize.Net Sandbox API, built with Python, FastAPI, and Streamlit.

## Features

The application supports the following payment operations:

1. **Purchase** - Authorize and capture in one step
2. **Authorize** - Authorize a transaction (capture separately)
3. **Capture** - Capture a previously authorized transaction
4. **Refund** - Refund a previously captured transaction
5. **Void** - Cancel a transaction (same day, before settlement)

## Tech Stack

- **Python 3.8+**
- **FastAPI** - REST API backend
- **Streamlit** - Web frontend interface
- **Authorize.Net SDK** - Payment processing
- **Uvicorn** - ASGI server

## Project Structure

```
.
├── api/
│   └── main.py              # FastAPI REST API endpoints
├── payment_service.py       # Authorize.Net service layer
├── config.py                # Configuration management
├── streamlit_app.py         # Streamlit frontend
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variables template
└── README.md                # This file
```

## Setup Instructions

### 1. Prerequisites

- Python 3.8 or higher
- Authorize.Net Sandbox account ([Sign up here](https://developer.authorize.net/hello_world/sandbox/))

### 2. Get Authorize.Net Credentials

1. Sign up for a free Authorize.Net sandbox account
2. Log into the [Merchant Interface](https://sandbox.authorize.net/)
3. Navigate to Account → Settings → Security Settings → API Credentials & Keys
4. Copy your **API Login ID** and **Transaction Key**

### 3. Install Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Configure Environment Variables

1. Copy the `.env.example` file to `.env`:
   ```bash
   copy .env.example .env  # Windows
   # or
   cp .env.example .env    # macOS/Linux
   ```

2. Edit `.env` and add your Authorize.Net credentials:
   ```
   AUTHNET_API_LOGIN_ID=your_api_login_id_here
   AUTHNET_TRANSACTION_KEY=your_transaction_key_here
   AUTHNET_SANDBOX=True
   ```

### 5. Run the Application

You need to run both the FastAPI backend and Streamlit frontend:

#### Terminal 1 - Start FastAPI Backend

```bash
# Navigate to api directory
cd api

# Run the FastAPI server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Or from the root directory:
```bash
python -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at: `http://localhost:8000`

API documentation:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

#### Terminal 2 - Start Streamlit Frontend

```bash
# From the root directory
streamlit run streamlit_app.py
```

The frontend will be available at: `http://localhost:8501`

## API Endpoints

All endpoints accept JSON requests and return JSON responses.

### Features

- **Correlation IDs**: All requests automatically receive a correlation ID (or use `X-Correlation-ID` header)
- **Metrics Endpoint**: `/metrics` provides application metrics and observability data
- **Idempotency**: All POST endpoints support idempotency via `Idempotency-Key` header
- **Request Tracing**: All logs include correlation IDs for end-to-end request tracking

### POST /purchase
Process a purchase (authorize and capture).

**Request:**
```json
{
  "amount": 10.00,
  "card_number": "4111111111111111",
  "exp_date": "1225",
  "card_code": "123"
}
```

### POST /authorize
Authorize a transaction (capture separately).

**Request:**
```json
{
  "amount": 10.00,
  "card_number": "4111111111111111",
  "exp_date": "1225",
  "card_code": "123"
}
```

### POST /capture
Capture a previously authorized transaction.

**Request:**
```json
{
  "transaction_id": "12345678",
  "amount": 10.00
}
```

### POST /refund
Refund a transaction.

**Request:**
```json
{
  "transaction_id": "12345678",
  "amount": 10.00,
  "card_number": "4111111111111111",
  "exp_date": "1225"
}
```

### POST /void
Void a transaction.

**Request:**
```json
{
  "transaction_id": "12345678"
}
```

## Test Card Numbers (Sandbox)

⚠️ **IMPORTANT:** Authorize.Net sandbox **ONLY accepts specific test card numbers**. Any other card numbers (real cards or random numbers) will be **REJECTED**.

### Accepted Test Cards:

**Visa:**
- `4111111111111111` (most commonly used)
- `4007000000027`
- `4012888818888`

**Mastercard:**
- `5424000000000015` (most commonly used)
- `2223000010309703`
- `2223000010309711`

**American Express:**
- `370000000000002`

**Discover:**
- `6011000000000012`

**JCB:**
- `3088000000000017`

**Diners Club:**
- `38000000000006`

### Test Card Requirements:

- **Expiration Date:** Any future date (e.g., `"1225"` or `"2025-12"`)
- **CVV:** 
  - Visa/Mastercard/Discover/JCB/Diners: Any 3-digit number (e.g., `123`, `999`)
  - American Express: Any 4-digit number (e.g., `1234`, `9999`)

### ⚠️ What Will Fail:
- ❌ Real credit card numbers
- ❌ Random/invalid card numbers
- ❌ Card numbers not in the test list above
- ❌ Past expiration dates

See `SANDBOX_TEST_CARDS.md` for complete testing guide.

## Usage Examples

### Using the Streamlit Frontend

1. Start both servers (FastAPI and Streamlit)
2. Open `http://localhost:8501` in your browser
3. Select the operation from the sidebar
4. Fill in the required fields
5. Click the action button to process

### Using the API Directly

#### Python Example:
```python
import requests

# Purchase example
response = requests.post("http://localhost:8000/purchase", json={
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
})

print(response.json())
```

#### cURL Example:
```bash
curl -X POST "http://localhost:8000/purchase" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 10.00,
    "card_number": "4111111111111111",
    "exp_date": "1225",
    "card_code": "123"
  }'
```

## Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `AUTHNET_API_LOGIN_ID` | Authorize.Net API Login ID | Yes | - |
| `AUTHNET_TRANSACTION_KEY` | Authorize.Net Transaction Key | Yes | - |
| `AUTHNET_SANDBOX` | Enable sandbox mode | No | `True` |
| `API_HOST` | FastAPI host | No | `0.0.0.0` |
| `API_PORT` | FastAPI port | No | `8000` |
| `STREAMLIT_PORT` | Streamlit port | No | `8501` |

## Security Notes

⚠️ **Important Security Considerations:**

1. **Never commit `.env` file** - It contains sensitive credentials
2. **Use environment variables** - Never hardcode credentials
3. **HTTPS in production** - Always use HTTPS for production
4. **Validate input** - The API includes basic validation, but add more in production
5. **Rate limiting** - Consider adding rate limiting in production
6. **Error handling** - Implement proper error logging and monitoring

## Troubleshooting

### Common Issues

1. **"Cannot connect to API" error in Streamlit**
   - Make sure the FastAPI server is running on port 8000
   - Check that the API_BASE_URL in streamlit_app.py matches your setup

2. **"Invalid credentials" error**
   - Verify your API Login ID and Transaction Key in `.env`
   - Make sure there are no extra spaces in the credentials
   - Confirm you're using sandbox credentials (not production)

3. **Transaction failures**
   - Verify you're using valid test card numbers
   - Check that expiration dates are in the future
   - Ensure amounts are greater than 0

4. **Import errors**
   - Make sure all dependencies are installed: `pip install -r requirements.txt`
   - Verify you're using the correct Python version (3.8+)

## Next Steps / Advanced Features

Potential enhancements for future development:

- [ ] Transaction search and details retrieval
- [ ] Batch transaction processing
- [ ] Recurring billing (subscriptions)
- [ ] Customer profiles management
- [ ] Payment tokenization
- [ ] Webhook handling
- [ ] Transaction reporting and analytics
- [ ] Multi-currency support
- [ ] Enhanced error handling and retry logic
- [ ] Unit and integration tests

## License

This project is for educational/demonstration purposes.

## Resources

- [Authorize.Net Developer Documentation](https://developer.authorize.net/)
- [Authorize.Net API Reference](https://developer.authorize.net/api/reference/)
- [Authorize.Net Sandbox](https://developer.authorize.net/hello_world/sandbox/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Streamlit Documentation](https://docs.streamlit.io/)

## Support

For Authorize.Net API support:
- [Authorize.Net Developer Community](https://community.developer.authorize.net/)
- [Authorize.Net Support](https://support.authorize.net/)
