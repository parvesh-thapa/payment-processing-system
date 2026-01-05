"""Authorize.Net Subscription Service for handling recurring billing operations."""
import uuid
import time
import logging
from datetime import datetime, timedelta
from authorizenet import apicontractsv1
from authorizenet.apicontrollers import (
    ARBCreateSubscriptionController,
    ARBGetSubscriptionStatusController,
    ARBUpdateSubscriptionController,
    ARBCancelSubscriptionController
)
from typing import Dict, Optional, Any
from config import Config

# Configure logger
logger = logging.getLogger(__name__)


class SubscriptionService:
    """Service class for Authorize.Net subscription operations using ARB API."""
    
    def __init__(self):
        """Initialize subscription service with credentials."""
        Config.validate()
        self.api_login_id = Config.API_LOGIN_ID
        self.transaction_key = Config.TRANSACTION_KEY
        self.sandbox = Config.SANDBOX
    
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
    
    def _normalize_card_number(self, card_number: str) -> str:
        """
        Normalize card number by removing spaces and dashes.
        
        Args:
            card_number: Raw card number string
            
        Returns:
            Normalized card number (digits only)
        """
        import re
        return re.sub(r'[\s-]', '', card_number)
    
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
    
    def _get_payment_schedule(
        self,
        interval: str,
        start_date: Optional[datetime] = None,
        total_occurrences: Optional[int] = None
    ) -> apicontractsv1.paymentScheduleType:
        """
        Create payment schedule for subscription.
        
        Args:
            interval: Billing interval ('daily', 'weekly', 'monthly', 'yearly')
            start_date: Start date for subscription (default: today)
            total_occurrences: Total number of billing occurrences (None = unlimited)
            
        Returns:
            Configured payment schedule object
        """
        schedule = apicontractsv1.paymentScheduleType()
        
        # Set interval - use intervalLength and intervalUnit properties directly
        if interval.lower() == 'daily':
            interval_unit = apicontractsv1.ARBSubscriptionUnitEnum.days
            interval_length = 1
        elif interval.lower() == 'weekly':
            interval_unit = apicontractsv1.ARBSubscriptionUnitEnum.days
            interval_length = 7
        elif interval.lower() == 'monthly':
            interval_unit = apicontractsv1.ARBSubscriptionUnitEnum.months
            interval_length = 1
        elif interval.lower() == 'yearly':
            interval_unit = apicontractsv1.ARBSubscriptionUnitEnum.months
            interval_length = 12
        else:
            raise ValueError(f"Invalid interval: {interval}. Must be 'daily', 'weekly', 'monthly', or 'yearly'")
        
        # Set interval properties directly on schedule object
        schedule.intervalLength = interval_length
        schedule.intervalUnit = interval_unit
        
        # Set start date (default: today)
        if start_date is None:
            start_date = datetime.now()
        # ARB requires date in YYYY-MM-DD format
        schedule.startDate = start_date.strftime('%Y-%m-%d')
        
        # Set total occurrences (None = unlimited)
        if total_occurrences:
            schedule.totalOccurrences = total_occurrences
        else:
            schedule.totalOccurrences = 9999  # Unlimited (ARB uses 9999 for unlimited)
        
        return schedule
    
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
        customer_email: Optional[str] = None,
        customer_first_name: Optional[str] = None,
        customer_last_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a subscription using ARB API.
        
        Args:
            plan_name: Name of the subscription plan
            amount: Subscription amount per billing period
            interval: Billing interval ('daily', 'weekly', 'monthly', 'yearly')
            card_number: Credit card number
            exp_date: Expiration date (MMYY or YYYY-MM format)
            card_code: CVV code (optional)
            start_date: Start date for subscription (default: today)
            trial_days: Number of trial days (optional)
            customer_email: Customer email (optional)
            customer_first_name: Customer first name (optional)
            customer_last_name: Customer last name (optional)
            
        Returns:
            Dictionary with subscription result containing:
            - success: Boolean indicating if subscription was created
            - subscription_id: Authorize.Net subscription ID
            - status: Subscription status
            - next_billing_date: Next billing date
            - error: Error message (if failed)
        """
        try:
            merchant_auth = self._get_merchant_auth()
            
            # Create subscription object
            subscription = apicontractsv1.ARBSubscriptionType()
            subscription.name = plan_name
            
            # Set payment schedule
            subscription.paymentSchedule = self._get_payment_schedule(
                interval=interval,
                start_date=start_date
            )
            
            # Set amount
            subscription.amount = amount
            
            # Set payment method (credit card)
            credit_card = self._get_credit_card(card_number, exp_date, card_code)
            payment = apicontractsv1.paymentType()
            payment.creditCard = credit_card
            subscription.payment = payment
            
            # Set customer information (if provided)
            if customer_first_name or customer_last_name or customer_email:
                bill_to = apicontractsv1.nameAndAddressType()
                if customer_first_name:
                    bill_to.firstName = customer_first_name
                if customer_last_name:
                    bill_to.lastName = customer_last_name
                if customer_email:
                    bill_to.email = customer_email
                subscription.billTo = bill_to
            
            # Create ARB request
            arb_request = apicontractsv1.ARBCreateSubscriptionRequest()
            arb_request.merchantAuthentication = merchant_auth
            arb_request.subscription = subscription
            
            # Execute request
            controller = ARBCreateSubscriptionController(arb_request)
            controller.execute()
            response = controller.getresponse()
            
            # Parse response
            if response is None:
                return {
                    "success": False,
                    "error": "No response from Authorize.Net",
                    "subscription_id": None
                }
            
            # Log response structure for debugging
            logger.debug(f"ARB Response type: {type(response)}")
            logger.debug(f"ARB Response has messages: {hasattr(response, 'messages')}")
            
            # Check if we have messages and resultCode
            if hasattr(response, 'messages') and response.messages:
                result_code = getattr(response.messages, 'resultCode', None)
                logger.debug(f"ARB Result code: {result_code}")
                
                if result_code == "Ok":
                    subscription_id = getattr(response, 'subscriptionId', None)
                    logger.info(
                        f"Subscription created successfully: {subscription_id}",
                        extra={
                            "subscription_id": str(subscription_id) if subscription_id else None,
                            "plan_name": plan_name,
                            "amount": amount,
                            "interval": interval
                        }
                    )
                    
                    # Calculate next billing date
                    if start_date is None:
                        start_date = datetime.now()
                    next_billing = self._calculate_next_billing_date(start_date, interval)
                    
                    return {
                        "success": True,
                        "subscription_id": str(subscription_id) if subscription_id else None,
                        "status": "active",
                        "plan_name": plan_name,
                        "amount": amount,
                        "interval": interval,
                        "next_billing_date": next_billing.isoformat() if next_billing else None,
                        "start_date": start_date.isoformat() if start_date else None
                    }
                else:
                    # Error occurred - try to extract error message
                    error_msg = "Subscription creation failed"
                    error_code = None
                    
                    # Try to get error message from messages
                    if hasattr(response.messages, 'message'):
                        messages = response.messages.message
                        if messages:
                            # Handle both list and single message
                            if isinstance(messages, list) and len(messages) > 0:
                                error_msg = getattr(messages[0], 'text', 'Unknown error')
                                error_code = getattr(messages[0], 'code', None)
                            elif hasattr(messages, 'text'):
                                error_msg = messages.text
                                error_code = getattr(messages, 'code', None)
                    
                    # Build detailed error message
                    if error_code:
                        error_msg = f"Error {error_code}: {error_msg}"
                    
                    logger.error(
                        f"Subscription creation failed: {error_msg}",
                        extra={
                            "error_message": error_msg,
                            "error_code": error_code,
                            "plan_name": plan_name
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "error_code": error_code,
                        "subscription_id": None
                    }
            else:
                # No messages in response - try to extract any available error info
                error_msg = "Invalid response from Authorize.Net (no messages)"
                logger.error(f"Subscription creation failed: {error_msg}")
                
                # Try to get any available error information
                if hasattr(response, 'messages'):
                    error_msg = f"Invalid response structure: {type(response.messages)}"
                
                return {
                    "success": False,
                    "error": error_msg,
                    "subscription_id": None
                }
                
        except Exception as e:
            # Catch all exceptions and ensure we always return a dict, never raise
            error_msg = f"Subscription creation failed: {str(e)}"
            error_type = type(e).__name__
            logger.error(f"Subscription creation exception ({error_type}): {error_msg}", exc_info=True)
            
            # Return error dict instead of raising
            return {
                "success": False,
                "error": error_msg,
                "error_type": error_type,
                "subscription_id": None
            }
    
    def _calculate_next_billing_date(self, start_date: datetime, interval: str) -> datetime:
        """Calculate next billing date based on interval."""
        if interval.lower() == 'daily':
            return start_date + timedelta(days=1)
        elif interval.lower() == 'weekly':
            return start_date + timedelta(weeks=1)
        elif interval.lower() == 'monthly':
            # Add one month (approximately 30 days)
            return start_date + timedelta(days=30)
        elif interval.lower() == 'yearly':
            return start_date + timedelta(days=365)
        else:
            return start_date
    
    def get_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """
        Get subscription status from ARB API.
        
        Args:
            subscription_id: Authorize.Net subscription ID
            
        Returns:
            Dictionary with subscription details
        """
        try:
            merchant_auth = self._get_merchant_auth()
            
            # Create ARB request
            arb_request = apicontractsv1.ARBGetSubscriptionStatusRequest()
            arb_request.merchantAuthentication = merchant_auth
            arb_request.subscriptionId = subscription_id
            
            # Execute request
            controller = ARBGetSubscriptionStatusController(arb_request)
            controller.execute()
            response = controller.getresponse()
            
            # Parse response
            if response is None:
                return {
                    "success": False,
                    "error": "No response from Authorize.Net",
                    "subscription_id": subscription_id
                }
            
            if (hasattr(response, 'messages') and 
                response.messages and 
                hasattr(response.messages, 'resultCode')):
                result_code = response.messages.resultCode
                
                if result_code == "Ok":
                    status = getattr(response, 'status', None)
                    
                    return {
                        "success": True,
                        "subscription_id": subscription_id,
                        "status": str(status) if status else "unknown"
                    }
                else:
                    error_msg = "Failed to get subscription status"
                    if (hasattr(response.messages, 'message') and 
                        response.messages.message):
                        error_msg = response.messages.message[0].text
                    
                    return {
                        "success": False,
                        "error": error_msg,
                        "subscription_id": subscription_id
                    }
            else:
                return {
                    "success": False,
                    "error": "Invalid response from Authorize.Net",
                    "subscription_id": subscription_id
                }
                
        except Exception as e:
            logger.error(f"Get subscription error: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to get subscription: {str(e)}",
                "subscription_id": subscription_id
            }
    
    def update_subscription(
        self,
        subscription_id: str,
        amount: Optional[float] = None,
        interval: Optional[str] = None,
        next_billing_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Update subscription details.
        
        Args:
            subscription_id: Authorize.Net subscription ID
            amount: New subscription amount (optional)
            interval: New billing interval (optional)
            next_billing_date: New next billing date (optional)
            
        Returns:
            Dictionary with update result
        """
        try:
            merchant_auth = self._get_merchant_auth()
            
            # Create subscription update object
            subscription = apicontractsv1.ARBSubscriptionType()
            subscription.subscriptionId = subscription_id
            
            # Update amount if provided
            if amount is not None:
                subscription.amount = amount
            
            # Update payment schedule if interval or next_billing_date provided
            if interval is not None or next_billing_date is not None:
                subscription.paymentSchedule = self._get_payment_schedule(
                    interval=interval or 'monthly',
                    start_date=next_billing_date
                )
            
            # Create ARB request
            arb_request = apicontractsv1.ARBUpdateSubscriptionRequest()
            arb_request.merchantAuthentication = merchant_auth
            arb_request.subscriptionId = subscription_id
            arb_request.subscription = subscription
            
            # Execute request
            controller = ARBUpdateSubscriptionController(arb_request)
            controller.execute()
            response = controller.getresponse()
            
            # Parse response
            if response is None:
                return {
                    "success": False,
                    "error": "No response from Authorize.Net",
                    "subscription_id": subscription_id
                }
            
            if (hasattr(response, 'messages') and 
                response.messages and 
                hasattr(response.messages, 'resultCode')):
                result_code = response.messages.resultCode
                
                if result_code == "Ok":
                    return {
                        "success": True,
                        "subscription_id": subscription_id,
                        "message": "Subscription updated successfully"
                    }
                else:
                    error_msg = "Subscription update failed"
                    if (hasattr(response.messages, 'message') and 
                        response.messages.message):
                        error_msg = response.messages.message[0].text
                    
                    return {
                        "success": False,
                        "error": error_msg,
                        "subscription_id": subscription_id
                    }
            else:
                return {
                    "success": False,
                    "error": "Invalid response from Authorize.Net",
                    "subscription_id": subscription_id
                }
                
        except Exception as e:
            logger.error(f"Update subscription error: {str(e)}")
            return {
                "success": False,
                "error": f"Subscription update failed: {str(e)}",
                "subscription_id": subscription_id
            }
    
    def cancel_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """
        Cancel a subscription.
        
        Args:
            subscription_id: Authorize.Net subscription ID
            
        Returns:
            Dictionary with cancellation result
        """
        try:
            merchant_auth = self._get_merchant_auth()
            
            # Create ARB request
            arb_request = apicontractsv1.ARBCancelSubscriptionRequest()
            arb_request.merchantAuthentication = merchant_auth
            arb_request.subscriptionId = subscription_id
            
            # Execute request
            controller = ARBCancelSubscriptionController(arb_request)
            controller.execute()
            response = controller.getresponse()
            
            # Parse response
            if response is None:
                return {
                    "success": False,
                    "error": "No response from Authorize.Net",
                    "subscription_id": subscription_id
                }
            
            if (hasattr(response, 'messages') and 
                response.messages and 
                hasattr(response.messages, 'resultCode')):
                result_code = response.messages.resultCode
                
                if result_code == "Ok":
                    return {
                        "success": True,
                        "subscription_id": subscription_id,
                        "status": "canceled",
                        "canceled_at": datetime.now().isoformat()
                    }
                else:
                    error_msg = "Subscription cancellation failed"
                    if (hasattr(response.messages, 'message') and 
                        response.messages.message):
                        error_msg = response.messages.message[0].text
                    
                    return {
                        "success": False,
                        "error": error_msg,
                        "subscription_id": subscription_id
                    }
            else:
                return {
                    "success": False,
                    "error": "Invalid response from Authorize.Net",
                    "subscription_id": subscription_id
                }
                
        except Exception as e:
            logger.error(f"Cancel subscription error: {str(e)}")
            return {
                "success": False,
                "error": f"Subscription cancellation failed: {str(e)}",
                "subscription_id": subscription_id
            }
    
    def pause_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """
        Pause a subscription (update status to suspended).
        
        Note: ARB API doesn't have a direct "pause" operation.
        We'll need to cancel and recreate, or use update with a future date.
        For MVP, we'll use cancel (can be enhanced later).
        
        Args:
            subscription_id: Authorize.Net subscription ID
            
        Returns:
            Dictionary with pause result
        """
        # ARB doesn't have a direct pause operation
        # For MVP, we'll treat pause as cancel
        # In production, you might want to:
        # 1. Cancel and store subscription details for recreation
        # 2. Update next billing date to far future
        # 3. Use a status field in local database
        
        # For now, return an error suggesting to use cancel
        return {
            "success": False,
            "error": "Pause operation not directly supported by ARB API. Use cancel or update next_billing_date.",
            "subscription_id": subscription_id,
            "suggestion": "To pause: update subscription with a future next_billing_date. To resume: update with current date."
        }
    
    def resume_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """
        Resume a paused subscription.
        
        Note: ARB API doesn't have a direct "resume" operation.
        This would require updating the subscription with a new start date.
        
        Args:
            subscription_id: Authorize.Net subscription ID
            
        Returns:
            Dictionary with resume result
        """
        # Similar to pause, resume requires updating the subscription
        return {
            "success": False,
            "error": "Resume operation requires updating subscription. Use update_subscription with new next_billing_date.",
            "subscription_id": subscription_id
        }

