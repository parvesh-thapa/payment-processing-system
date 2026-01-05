"""Authorize.Net Payment Service for handling payment operations."""
import re
import uuid
import time
import logging
from datetime import datetime
from authorizenet import apicontractsv1
from authorizenet.apicontrollers import createTransactionController
from typing import Dict, Optional, Any
from config import Config

# Configure logger
logger = logging.getLogger(__name__)


# Transaction type constants
class TransactionType:
    """Constants for Authorize.Net transaction types."""
    AUTH_CAPTURE = "authCaptureTransaction"
    AUTH_ONLY = "authOnlyTransaction"
    PRIOR_AUTH_CAPTURE = "priorAuthCaptureTransaction"
    REFUND = "refundTransaction"
    VOID = "voidTransaction"


class PaymentService:
    """Service class for Authorize.Net payment operations."""
    
    def __init__(self):
        """Initialize payment service with credentials."""
        Config.validate()
        self.api_login_id = Config.API_LOGIN_ID
        self.transaction_key = Config.TRANSACTION_KEY
        self.sandbox = Config.SANDBOX
        
        # Note: Authorize.Net SDK handles environment automatically
        # Sandbox/production is determined by the API endpoint used by the SDK
    
    def _normalize_card_number(self, card_number: str) -> str:
        """
        Normalize card number by removing spaces and dashes.
        
        Args:
            card_number: Raw card number string
            
        Returns:
            Normalized card number (digits only)
        """
        return re.sub(r'[\s-]', '', card_number)
    
    def _get_merchant_auth(self) -> apicontractsv1.merchantAuthenticationType:
        """
        Create merchant authentication object.
        
        Returns:
            Configured merchant authentication object
        """
        merchant_auth = apicontractsv1.merchantAuthenticationType()
        merchant_auth.name = self.api_login_id
        merchant_auth.transactionKey = self.transaction_key
        return merchant_auth
    
    def _get_credit_card(
        self, 
        card_number: str, 
        exp_date: str, 
        card_code: Optional[str] = None
    ) -> apicontractsv1.creditCardType:
        """
        Create credit card object with normalized card number.
        
        Args:
            card_number: Credit card number
            exp_date: Expiration date (MMYY or YYYY-MM)
            card_code: CVV code (optional)
            
        Returns:
            Configured credit card object
        """
        credit_card = apicontractsv1.creditCardType()
        credit_card.cardNumber = self._normalize_card_number(card_number)
        credit_card.expirationDate = exp_date
        if card_code:
            credit_card.cardCode = card_code
        return credit_card
    
    def _create_payment_with_card(
        self,
        card_number: str,
        exp_date: str,
        card_code: Optional[str] = None
    ) -> apicontractsv1.paymentType:
        """
        Create payment object with credit card.
        
        Args:
            card_number: Credit card number
            exp_date: Expiration date
            card_code: CVV code (optional)
            
        Returns:
            Configured payment object
        """
        payment = apicontractsv1.paymentType()
        payment.creditCard = self._get_credit_card(card_number, exp_date, card_code)
        return payment
    
    def _create_transaction_request(
        self,
        transaction_type: str,
        amount: Optional[float] = None,
        payment: Optional[apicontractsv1.paymentType] = None,
        ref_trans_id: Optional[str] = None
    ) -> apicontractsv1.transactionRequestType:
        """
        Create a transaction request object.
        
        Args:
            transaction_type: Type of transaction (use TransactionType constants)
            amount: Transaction amount (optional)
            payment: Payment object (optional)
            ref_trans_id: Reference transaction ID (optional)
            
        Returns:
            Configured transaction request object
        """
        transaction_request = apicontractsv1.transactionRequestType()
        transaction_request.transactionType = transaction_type
        
        if amount is not None:
            transaction_request.amount = amount
        if payment is not None:
            transaction_request.payment = payment
        if ref_trans_id is not None:
            transaction_request.refTransId = ref_trans_id
        
        return transaction_request
    
    def _execute_transaction(
        self,
        transaction_request: apicontractsv1.transactionRequestType,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 10.0,
        exponential_base: float = 2.0
    ) -> Dict[str, Any]:
        """
        Execute a transaction request with retry logic and return the response.
        
        Implements exponential backoff retry strategy:
        - Retries on network errors, timeouts, and transient failures
        - Does NOT retry on 4xx client errors or payment declines
        - Exponential backoff: 1s → 2s → 4s → 8s (capped at max_delay)
        
        Args:
            transaction_request: Configured transaction request
            max_retries: Maximum number of retry attempts (default: 3)
            initial_delay: Initial delay in seconds (default: 1.0)
            max_delay: Maximum delay in seconds (default: 10.0)
            exponential_base: Base for exponential backoff (default: 2.0)
            
        Returns:
            Dictionary containing:
            - response: Controller response object (if successful)
            - retry_info: Dictionary with retry attempt information (if retries occurred)
            
        Raises:
            Exception: If all retries are exhausted or non-retryable error occurs
        """
        merchant_auth = self._get_merchant_auth()
        retry_info = {
            "retry_count": 0,
            "retries_attempted": False,
            "total_delay": 0.0,
            "errors": []
        }
        
        last_exception = None
        
        for attempt in range(max_retries + 1):  # +1 for initial attempt
            try:
                api_request = apicontractsv1.createTransactionRequest()
                api_request.merchantAuthentication = merchant_auth
                api_request.transactionRequest = transaction_request
                
                controller = createTransactionController(api_request)
                controller.execute()
                
                response = controller.getresponse()
                
                # Success - return response (Authorize.Net responses are handled in _parse_transaction_response)
                if retry_info["retries_attempted"]:
                    logger.info(
                        f"Transaction succeeded after {retry_info['retry_count']} retries. "
                        f"Total delay: {retry_info['total_delay']:.2f}s"
                    )
                
                return {
                    "response": response,
                    "retry_info": retry_info if retry_info["retries_attempted"] else None
                }
                
            except Exception as e:
                last_exception = e
                error_msg = str(e)
                
                # Check if exception is retryable
                if self._is_retryable_exception(e) and attempt < max_retries:
                    delay = min(initial_delay * (exponential_base ** attempt), max_delay)
                    retry_info["retry_count"] += 1
                    retry_info["retries_attempted"] = True
                    retry_info["total_delay"] += delay
                    retry_info["errors"].append(f"Attempt {attempt + 1}: {error_msg}")
                    
                    logger.warning(
                        f"Retryable exception on attempt {attempt + 1}/{max_retries + 1}: {error_msg}. "
                        f"Retrying in {delay:.2f}s...",
                        extra={
                            "retry_attempt": attempt + 1,
                            "max_retries": max_retries,
                            "delay_seconds": round(delay, 2),
                            "error_message": error_msg
                        }
                    )
                    
                    time.sleep(delay)
                    continue
                else:
                    # Non-retryable exception or max retries exceeded
                    if retry_info["retries_attempted"]:
                        raise Exception(
                            f"Transaction failed after {retry_info['retry_count']} retries. "
                            f"Last error: {error_msg}"
                        )
                    else:
                        # Non-retryable, raise immediately
                        raise
        
        # Should not reach here, but handle edge case
        if last_exception:
            raise last_exception
        raise Exception("Transaction failed: Unknown error")
    
    def _is_retryable_error(self, response: Any) -> bool:
        """
        Check if a response indicates a retryable error.
        
        Retryable errors:
        - 5xx server errors (500, 502, 503, 504)
        - Timeout errors
        - Network/connection errors
        
        Non-retryable errors:
        - 4xx client errors (400, 401, 403, 404)
        - Payment declines (response code 2)
        - Validation errors
        - Invalid credentials
        
        Args:
            response: Controller response object
            
        Returns:
            True if error is retryable, False otherwise
        """
        if response is None:
            return True  # No response is retryable
        
        # Check result code
        if hasattr(response, 'messages') and response.messages:
            result_code = getattr(response.messages, 'resultCode', None)
            
            # "Ok" means success, not retryable
            if result_code == "Ok":
                return False
            
            # "Error" might be retryable if it's a server error
            # "Declined" is not retryable (business logic failure)
            if result_code == "Declined":
                return False
            
            # Check transaction response for error codes
            if hasattr(response, 'transactionResponse') and response.transactionResponse:
                trans_response = response.transactionResponse
                response_code_raw = getattr(trans_response, 'responseCode', None)
                
                if response_code_raw is not None:
                    response_code = str(response_code_raw)
                    # Response code 2 = Declined (not retryable)
                    # Response code 3 = Error (might be retryable)
                    # Response code 4 = Held for Review (not retryable)
                    if response_code == "2":  # Declined
                        return False
                    elif response_code == "4":  # Held for Review
                        return False
                    # Response code 3 (Error) might be retryable depending on error type
                    # For safety, we'll be conservative and not retry on code 3
                    # unless we can determine it's a transient error
                    if response_code == "3":
                        # Check error messages for transient indicators
                        error_text = self._extract_error_from_response(response).lower()
                        transient_indicators = ["timeout", "temporarily", "unavailable", "service", "server"]
                        if any(indicator in error_text for indicator in transient_indicators):
                            return True
                        return False
        
        # Default: assume non-retryable if we can't determine
        return False
    
    def _is_retryable_exception(self, exception: Exception) -> bool:
        """
        Check if an exception is retryable.
        
        Args:
            exception: Exception to check
            
        Returns:
            True if exception is retryable, False otherwise
        """
        error_type = type(exception).__name__
        error_msg = str(exception).lower()
        
        # Retryable exceptions (network/timeout errors)
        retryable_types = [
            "ConnectionError",
            "Timeout",
            "TimeoutError",
            "ConnectionTimeout",
            "ReadTimeout",
            "ConnectTimeout",
        ]
        
        retryable_messages = [
            "timeout",
            "connection",
            "network",
            "temporarily unavailable",
            "service unavailable",
            "bad gateway",
            "gateway timeout",
            "internal server error",
        ]
        
        # Check exception type
        if any(retryable_type in error_type for retryable_type in retryable_types):
            return True
        
        # Check error message
        if any(retryable_msg in error_msg for retryable_msg in retryable_messages):
            return True
        
        return False
    
    def _extract_error_from_response(self, response: Any) -> str:
        """
        Extract error message from response object.
        
        Args:
            response: Controller response object
            
        Returns:
            Error message string
        """
        if response is None:
            return "No response from server"
        
        # Try to get error from transaction response
        if hasattr(response, 'transactionResponse') and response.transactionResponse:
            trans_response = response.transactionResponse
            if hasattr(trans_response, 'errors') and trans_response.errors:
                if hasattr(trans_response.errors, 'error') and trans_response.errors.error:
                    return trans_response.errors.error[0].errorText
        
        # Try to get error from messages
        if hasattr(response, 'messages') and response.messages:
            if hasattr(response.messages, 'message') and response.messages.message:
                return response.messages.message[0].text
        
        return "Unknown error"
    
    def _extract_error_message(self, trans_response: Any, default_msg: str) -> str:
        """
        Extract error message from transaction response.
        
        Args:
            trans_response: Transaction response object
            default_msg: Default error message if none found
            
        Returns:
            Error message string
        """
        if hasattr(trans_response, 'errors') and trans_response.errors:
            return trans_response.errors.error[0].errorText
        return default_msg
    
    def _get_response_message(self, trans_response: Any, default_msg: str) -> str:
        """
        Extract success message from transaction response.
        
        Args:
            trans_response: Transaction response object
            default_msg: Default message if none found
            
        Returns:
            Message string
        """
        if (hasattr(trans_response, 'messages') and 
            trans_response.messages and 
            hasattr(trans_response.messages, 'message') and
            trans_response.messages.message):
            return trans_response.messages.message[0].description
        return default_msg
    
    def _generate_reference_id(self) -> str:
        """
        Generate a unique reference ID for tracking transactions.
        
        Returns:
            UUID string (e.g., "550e8400-e29b-41d4-a716-446655440000")
        """
        return str(uuid.uuid4())
    
    def _parse_transaction_response(
        self,
        response: Any,
        operation_name: str = "Transaction",
        reference_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Parse transaction response into a standardized dictionary.
        
        Args:
            response: Response object from Authorize.Net
            operation_name: Name of the operation for default messages
            reference_id: Unique reference ID for this transaction (generated if not provided)
            
        Returns:
            Dictionary with parsed response data
        """
        # Generate reference ID if not provided
        if reference_id is None:
            reference_id = self._generate_reference_id()
        
        if response is None:
            return {
                "success": False,
                "error": "No response from Authorize.Net",
                "reference_id": reference_id,
                "transaction_id": reference_id  # Use reference ID as fallback
            }
        
        # Check if we have a transaction response
        if not (hasattr(response, 'transactionResponse') and response.transactionResponse):
            error_msg = response.messages.message[0].text if (
                hasattr(response, 'messages') and
                response.messages and
                hasattr(response.messages, 'message') and
                response.messages.message
            ) else "Unknown error"
            
            return {
                "success": False,
                "error": "No transaction response",
                "message": error_msg,
                "reference_id": reference_id,
                "transaction_id": reference_id  # Use reference ID as fallback
            }
        
        trans_response = response.transactionResponse
        is_success = response.messages.resultCode == "Ok"
        
        # Get Authorize.Net transaction ID (may be None, empty, or numeric)
        authnet_trans_id_raw = getattr(trans_response, 'transId', None)
        
        # Convert to string and handle None/empty/zero cases
        authnet_trans_id = None
        if authnet_trans_id_raw is not None:
            authnet_trans_id_str = str(authnet_trans_id_raw).strip()
            # Check if it's a valid non-zero transaction ID
            if authnet_trans_id_str and authnet_trans_id_str != '' and authnet_trans_id_str != '0':
                authnet_trans_id = authnet_trans_id_str
        
        # For capture/void/refund operations, we MUST use Authorize.Net's transaction ID
        # transaction_id should be Authorize.Net's ID when available (required for capture)
        transaction_id = authnet_trans_id if authnet_trans_id else reference_id
        
        # Get response code (may be int or string)
        response_code_raw = getattr(trans_response, 'responseCode', None)
        # Convert to string for consistency (Authorize.Net may return as int or string)
        response_code = str(response_code_raw) if response_code_raw is not None else None
        
        # Base response data
        result = {
            "transaction_id": transaction_id,  # Primary ID (Authorize.Net's ID if available, else reference_id)
            "reference_id": reference_id,  # Our unique reference ID for tracking
            "authnet_transaction_id": authnet_trans_id,  # Authorize.Net's transaction ID (CRITICAL: use this for capture/void/refund!)
            "response_code": response_code,
        }
        
        if is_success:
            # If resultCode is "Ok", the transaction succeeded
            # Response code 1 = Approved, 2 = Declined, 3 = Error, 4 = Held for Review
            # But we trust resultCode == "Ok" as the primary indicator of success
            result.update({
                "success": True,
                "message": self._get_response_message(
                    trans_response,
                    f"{operation_name} approved"
                ),
                "auth_code": getattr(trans_response, 'authCode', None)
            })
            
            # Add warning if no transaction ID (capture may not be possible)
            if not authnet_trans_id:
                result["warning"] = "Transaction approved but no transaction ID was returned. Capture may not be possible."
        else:
            result.update({
                "success": False,
                "error": self._extract_error_message(
                    trans_response,
                    f"{operation_name} failed"
                ),
                "message": (
                    response.messages.message[0].text
                    if (hasattr(response, 'messages') and
                        response.messages and
                        hasattr(response.messages, 'message') and
                        response.messages.message)
                    else "Unknown error"
                )
            })
        
        return result
    
    def purchase(
        self, 
        amount: float, 
        card_number: str, 
        exp_date: str, 
        card_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process a purchase transaction (authorize and capture in one step).
        
        Args:
            amount: Transaction amount (must be > 0)
            card_number: Credit card number
            exp_date: Expiration date (MMYY or YYYY-MM format)
            card_code: CVV code (optional)
            
        Returns:
            Dictionary with transaction result containing:
            - success: Boolean indicating if transaction succeeded
            - transaction_id: Primary transaction ID (Authorize.Net ID or our reference ID)
            - reference_id: Our unique reference ID for tracking
            - authnet_transaction_id: Authorize.Net's transaction ID (if available)
            - response_code: Response code from Authorize.Net
            - message: Success or error message
            - auth_code: Authorization code (if available)
            - error: Error message (if failed)
        """
        # Generate unique reference ID for this transaction
        reference_id = self._generate_reference_id()
        
        try:
            payment = self._create_payment_with_card(card_number, exp_date, card_code)
            transaction_request = self._create_transaction_request(
                transaction_type=TransactionType.AUTH_CAPTURE,
                amount=amount,
                payment=payment
            )
            result = self._execute_transaction(transaction_request)
            response = result["response"]
            retry_info = result.get("retry_info")
            parsed_response = self._parse_transaction_response(response, "Purchase", reference_id)
            # Add retry information if retries occurred
            if retry_info:
                parsed_response["retry_info"] = retry_info
            return parsed_response
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Purchase failed: {str(e)}",
                "reference_id": reference_id,
                "transaction_id": reference_id
            }
    
    def authorize(
        self, 
        amount: float, 
        card_number: str, 
        exp_date: str, 
        card_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Authorize a transaction (authorize only, no capture).
        
        This reserves funds but does not charge the card. Use capture() to complete.
        
        Args:
            amount: Authorization amount (must be > 0)
            card_number: Credit card number
            exp_date: Expiration date (MMYY or YYYY-MM format)
            card_code: CVV code (optional)
            
        Returns:
            Dictionary with authorization result including reference_id and transaction_id
        """
        # Generate unique reference ID for this transaction
        reference_id = self._generate_reference_id()
        
        try:
            payment = self._create_payment_with_card(card_number, exp_date, card_code)
            transaction_request = self._create_transaction_request(
                transaction_type=TransactionType.AUTH_ONLY,
                amount=amount,
                payment=payment
            )
            result = self._execute_transaction(transaction_request)
            response = result["response"]
            retry_info = result.get("retry_info")
            parsed_response = self._parse_transaction_response(response, "Authorization", reference_id)
            # Add retry information if retries occurred
            if retry_info:
                parsed_response["retry_info"] = retry_info
            return parsed_response
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Authorization failed: {str(e)}",
                "reference_id": reference_id,
                "transaction_id": reference_id
            }
    
    def capture(
        self, 
        transaction_id: str, 
        amount: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Capture a previously authorized transaction.
        
        Args:
            transaction_id: Transaction ID from authorization (MUST be Authorize.Net's transaction ID)
                           Use the 'authnet_transaction_id' field from authorize() response
            amount: Amount to capture (optional, defaults to full authorized amount)
            
        Returns:
            Dictionary with capture result including reference_id and transaction_id
            
        Note:
            The transaction_id MUST be Authorize.Net's actual transaction ID (numeric string).
            Do NOT use the UUID reference_id - use authnet_transaction_id from the authorization response.
        """
        # Validate and clean transaction ID
        if not transaction_id:
            return {
                "success": False,
                "error": "Transaction ID is required for capture",
                "reference_id": None,
                "transaction_id": None
            }
        
        # Strip whitespace and convert to string
        transaction_id = str(transaction_id).strip()
        
        # Validate it's not empty or just whitespace
        if not transaction_id or transaction_id == '':
            return {
                "success": False,
                "error": "A valid Authorize.Net transaction ID is required for capture. Use the 'authnet_transaction_id' from the authorization response.",
                "reference_id": None,
                "transaction_id": None
            }
        
        # Check if it's a UUID (our reference_id) - UUIDs won't work for capture
        # UUIDs have format: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx (36 chars with hyphens)
        if len(transaction_id) == 36 and transaction_id.count('-') == 4:
            return {
                "success": False,
                "error": "Invalid transaction ID. You cannot use a UUID reference_id for capture. You must use Authorize.Net's transaction ID (authnet_transaction_id) from the authorization response. If authorization returned None for authnet_transaction_id, the authorization may have failed or the transaction was not created.",
                "reference_id": None,
                "transaction_id": transaction_id
            }
        
        # Generate unique reference ID for this capture transaction
        reference_id = self._generate_reference_id()
        
        try:
            transaction_request = self._create_transaction_request(
                transaction_type=TransactionType.PRIOR_AUTH_CAPTURE,
                amount=amount,
                ref_trans_id=transaction_id
            )
            result = self._execute_transaction(transaction_request)
            response = result["response"]
            retry_info = result.get("retry_info")
            parsed_response = self._parse_transaction_response(response, "Capture", reference_id)
            # Add retry information if retries occurred
            if retry_info:
                parsed_response["retry_info"] = retry_info
            return parsed_response
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Capture failed: {str(e)}",
                "reference_id": reference_id,
                "transaction_id": reference_id
            }
    
    def refund(
        self, 
        transaction_id: str, 
        amount: float, 
        card_number: str, 
        exp_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Refund a transaction.
        
        Args:
            transaction_id: Original transaction ID
            amount: Refund amount (must be > 0)
            card_number: Credit card number (last 4 digits may be sufficient)
            exp_date: Expiration date (optional, may not be required)
            
        Returns:
            Dictionary with refund result including reference_id and transaction_id
        """
        # Generate unique reference ID for this refund transaction
        reference_id = self._generate_reference_id()
        
        try:
            # Create credit card for refund (card code not needed for refunds)
            credit_card = apicontractsv1.creditCardType()
            credit_card.cardNumber = self._normalize_card_number(card_number)
            if exp_date:
                credit_card.expirationDate = exp_date
            
            payment = apicontractsv1.paymentType()
            payment.creditCard = credit_card
            
            transaction_request = self._create_transaction_request(
                transaction_type=TransactionType.REFUND,
                amount=amount,
                payment=payment,
                ref_trans_id=transaction_id
            )
            result = self._execute_transaction(transaction_request)
            response = result["response"]
            retry_info = result.get("retry_info")
            parsed_response = self._parse_transaction_response(response, "Refund", reference_id)
            # Add retry information if retries occurred
            if retry_info:
                parsed_response["retry_info"] = retry_info
            return parsed_response
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Refund failed: {str(e)}",
                "reference_id": reference_id,
                "transaction_id": reference_id
            }
    
    def void(
        self, 
        transaction_id: str
    ) -> Dict[str, Any]:
        """
        Void/Cancel a transaction.
        
        Must be done on the same day as the original transaction, before settlement.
        After settlement, use refund() instead.
        
        Args:
            transaction_id: Transaction ID to void
            
        Returns:
            Dictionary with void result including reference_id and transaction_id
        """
        # Generate unique reference ID for this void transaction
        reference_id = self._generate_reference_id()
        
        try:
            transaction_request = self._create_transaction_request(
                transaction_type=TransactionType.VOID,
                ref_trans_id=transaction_id
            )
            result = self._execute_transaction(transaction_request)
            response = result["response"]
            retry_info = result.get("retry_info")
            parsed_response = self._parse_transaction_response(response, "Void", reference_id)
            # Add retry information if retries occurred
            if retry_info:
                parsed_response["retry_info"] = retry_info
            return parsed_response
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Void failed: {str(e)}",
                "reference_id": reference_id,
                "transaction_id": reference_id
            }