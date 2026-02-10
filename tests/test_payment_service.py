"""Unit tests for payment service."""
import pytest
from unittest.mock import Mock, patch
from payment_service import PaymentService, TransactionType


@pytest.fixture
def payment_service():
    return PaymentService()


def test_normalize_card_number(payment_service):
    assert payment_service._normalize_card_number("4111 1111 1111 1111") == "4111111111111111"
    assert payment_service._normalize_card_number("4111-1111-1111-1111") == "4111111111111111"


def test_generate_reference_id(payment_service):
    ref_id = payment_service._generate_reference_id()
    assert len(ref_id) == 36
    assert ref_id.count('-') == 4


@patch('payment_service.createTransactionController')
def test_purchase_success(mock_controller, payment_service):
    mock_response = Mock()
    mock_response.messages.resultCode = "Ok"
    mock_response.transactionResponse.transId = "12345"
    mock_response.transactionResponse.responseCode = "1"
    mock_response.transactionResponse.authCode = "ABC123"
    
    mock_ctrl = Mock()
    mock_ctrl.getresponse.return_value = mock_response
    mock_controller.return_value = mock_ctrl
    
    result = payment_service.purchase(10.00, "4111111111111111", "1225", "123")
    
    assert result["success"] == True
    assert "transaction_id" in result


def test_is_retryable_exception(payment_service):
    timeout_error = Exception("Connection timeout")
    assert payment_service._is_retryable_exception(timeout_error) == True
    
    declined_error = Exception("Card declined")
    assert payment_service._is_retryable_exception(declined_error) == False
