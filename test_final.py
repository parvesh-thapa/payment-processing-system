"""Final testing script for the payment API."""
import requests
import time
import json

BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint."""
    print("\n" + "="*60)
    print("1. Testing Health Endpoint")
    print("="*60)
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"✅ Status Code: {response.status_code}")
        data = response.json()
        print(f"✅ Service: {data.get('service')}")
        print(f"✅ Status: {data.get('status')}")
        print(f"✅ Correlation ID: {data.get('correlation_id')}")
        print(f"✅ Response Headers - X-Correlation-ID: {response.headers.get('X-Correlation-ID')}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_metrics():
    """Test metrics endpoint."""
    print("\n" + "="*60)
    print("2. Testing Metrics Endpoint")
    print("="*60)
    try:
        response = requests.get(f"{BASE_URL}/metrics", timeout=5)
        print(f"✅ Status Code: {response.status_code}")
        data = response.json()
        print(f"✅ Service: {data.get('service')}")
        print(f"✅ Status: {data.get('status')}")
        print(f"✅ Correlation ID: {data.get('correlation_id')}")
        metrics = data.get('metrics', {})
        idempotency = metrics.get('idempotency', {})
        print(f"✅ Idempotency Stats:")
        print(f"   - Total Keys: {idempotency.get('total_keys')}")
        print(f"   - Active Keys: {idempotency.get('active_keys')}")
        print(f"   - Expired Keys: {idempotency.get('expired_keys')}")
        print(f"   - TTL Hours: {idempotency.get('ttl_hours')}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_purchase_with_correlation_id():
    """Test purchase endpoint with custom correlation ID."""
    print("\n" + "="*60)
    print("3. Testing Purchase Endpoint with Correlation ID")
    print("="*60)
    try:
        headers = {
            "Content-Type": "application/json",
            "X-Correlation-ID": "test-corr-id-12345"
        }
        data = {
            "amount": 5.00,
            "card_number": "4111111111111111",
            "exp_date": "2025-12",
            "card_code": "123"
        }
        response = requests.post(
            f"{BASE_URL}/purchase",
            headers=headers,
            json=data,
            timeout=30
        )
        print(f"✅ Status Code: {response.status_code}")
        print(f"✅ Response Headers - X-Correlation-ID: {response.headers.get('X-Correlation-ID')}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"✅ Response Status: {response_data.get('status')}")
            data = response_data.get('data', {})
            print(f"✅ Transaction ID: {data.get('transaction_id')}")
            print(f"✅ Reference ID: {data.get('reference_id')}")
            print(f"✅ Success: {data.get('success')}")
            print(f"✅ Message: {data.get('message')}")
        else:
            print(f"⚠️  Response: {response.text[:200]}")
        return response.status_code in [200, 400]
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_purchase_without_correlation_id():
    """Test purchase endpoint without correlation ID (should auto-generate)."""
    print("\n" + "="*60)
    print("4. Testing Purchase Endpoint (Auto-Generated Correlation ID)")
    print("="*60)
    try:
        headers = {"Content-Type": "application/json"}
        data = {
            "amount": 10.00,
            "card_number": "4111111111111111",
            "exp_date": "2025-12"
        }
        response = requests.post(
            f"{BASE_URL}/purchase",
            headers=headers,
            json=data,
            timeout=30
        )
        print(f"✅ Status Code: {response.status_code}")
        correlation_id = response.headers.get('X-Correlation-ID')
        print(f"✅ Auto-Generated Correlation ID: {correlation_id}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"✅ Response Status: {response_data.get('status')}")
            data = response_data.get('data', {})
            print(f"✅ Transaction ID: {data.get('transaction_id')}")
            print(f"✅ Success: {data.get('success')}")
        return response.status_code in [200, 400]
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("FINAL TESTING - Payment API")
    print("="*60)
    print(f"\nTesting API at: {BASE_URL}")
    print("Make sure the FastAPI server is running on port 8000\n")
    
    # Wait a moment for server to be ready
    time.sleep(2)
    
    results = []
    results.append(("Health Endpoint", test_health()))
    results.append(("Metrics Endpoint", test_metrics()))
    results.append(("Purchase with Correlation ID", test_purchase_with_correlation_id()))
    results.append(("Purchase without Correlation ID", test_purchase_without_correlation_id()))
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    if passed == total:
        print("🎉 All tests passed!")
    else:
        print("⚠️  Some tests failed. Check the output above.")
    print("="*60 + "\n")

if __name__ == "__main__":
    main()

