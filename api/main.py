"""FastAPI REST API for payment operations."""
import sys
import logging
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
from payment_service import PaymentService
from subscription_service import SubscriptionService
from config import Config
from idempotency import get_idempotency_store
from api.middleware import correlation_id_middleware, get_correlation_id
from database import init_db, get_db, Transaction, TransactionStatus
from webhooks import router as webhook_router
from transactions import router as transaction_router

# Configure logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Authorize.Net Payment API",
    description="REST API for payment operations using Authorize.Net",
    version="1.0.0"
)

# Initialize database
init_db()

# Include webhook router
app.include_router(webhook_router)

# Include transaction router
app.include_router(transaction_router)

# Add correlation ID middleware (before CORS)
app.middleware("http")(correlation_id_middleware)

# Enable CORS for Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

payment_service = PaymentService()
subscription_service = SubscriptionService()


# Pydantic models for request/response
class PurchaseRequest(BaseModel):
    """Request model for purchase transaction."""
    amount: float = Field(..., gt=0, description="Transaction amount (must be greater than 0)")
    card_number: str = Field(..., min_length=13, max_length=19, description="Credit card number")
    exp_date: str = Field(..., description="Expiration date (MMYY or YYYY-MM format)")
    card_code: Optional[str] = Field(None, description="CVV code (optional)")


class AuthorizeRequest(BaseModel):
    """Request model for authorization transaction."""
    amount: float = Field(..., gt=0, description="Authorization amount (must be greater than 0)")
    card_number: str = Field(..., min_length=13, max_length=19, description="Credit card number")
    exp_date: str = Field(..., description="Expiration date (MMYY or YYYY-MM format)")
    card_code: Optional[str] = Field(None, description="CVV code (optional)")


class CaptureRequest(BaseModel):
    """Request model for capture transaction."""
    transaction_id: str = Field(..., description="Transaction ID from authorization")
    amount: Optional[float] = Field(None, gt=0, description="Amount to capture (optional, defaults to full amount)")


class RefundRequest(BaseModel):
    """Request model for refund transaction."""
    transaction_id: str = Field(..., description="Original transaction ID")
    amount: float = Field(..., gt=0, description="Refund amount (must be greater than 0)")
    card_number: str = Field(..., description="Credit card number (last 4 digits may be sufficient)")
    exp_date: Optional[str] = Field(None, description="Expiration date (optional)")


class VoidRequest(BaseModel):
    """Request model for void transaction."""
    transaction_id: str = Field(..., description="Transaction ID to void")


# Subscription Pydantic models
class CreateSubscriptionRequest(BaseModel):
    """Request model for creating a subscription."""
    plan_name: str = Field(..., description="Name of the subscription plan")
    amount: float = Field(..., gt=0, description="Subscription amount per billing period")
    interval: str = Field(..., description="Billing interval: 'daily', 'weekly', 'monthly', or 'yearly'")
    card_number: str = Field(..., min_length=13, max_length=19, description="Credit card number")
    exp_date: str = Field(..., description="Expiration date (MMYY or YYYY-MM format)")
    card_code: Optional[str] = Field(None, description="CVV code (optional)")
    start_date: Optional[str] = Field(None, description="Start date (ISO format, default: today)")
    trial_days: Optional[int] = Field(None, ge=0, description="Number of trial days (optional)")
    customer_email: Optional[str] = Field(None, description="Customer email (optional)")
    customer_first_name: Optional[str] = Field(None, description="Customer first name (optional)")
    customer_last_name: Optional[str] = Field(None, description="Customer last name (optional)")


class UpdateSubscriptionRequest(BaseModel):
    """Request model for updating a subscription."""
    amount: Optional[float] = Field(None, gt=0, description="New subscription amount (optional)")
    interval: Optional[str] = Field(None, description="New billing interval (optional)")
    next_billing_date: Optional[str] = Field(None, description="New next billing date (ISO format, optional)")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Authorize.Net Payment API",
        "version": "1.0.0",
        "endpoints": {
            "purchase": "/purchase",
            "authorize": "/authorize",
            "capture": "/capture",
            "refund": "/refund",
            "void": "/void",
            "subscriptions": "/subscriptions",
            "health": "/health",
            "metrics": "/metrics"
        }
    }


@app.get("/health")
async def health_check(request: Request):
    """Health check endpoint."""
    correlation_id = get_correlation_id()
    return {
        "status": "healthy",
        "service": "payment-api",
        "correlation_id": correlation_id
    }


@app.get("/metrics")
async def get_metrics():
    """
    Metrics endpoint for observability.
    
    Returns basic application metrics including:
    - Service health status
    - Idempotency store statistics
    - Basic performance metrics
    """
    correlation_id = get_correlation_id()
    store = get_idempotency_store()
    
    # Get idempotency store metrics
    from datetime import datetime
    idempotency_stats = {
        "total_keys": len(store.store),
        "ttl_hours": store.ttl_hours
    }
    
    # Calculate expired keys (approximate)
    expired_count = 0
    current_time = datetime.now()
    for entry in store.store.values():
        expires_at = entry.get("expires_at")
        if expires_at:
            if isinstance(expires_at, str):
                expires_at = datetime.fromisoformat(expires_at)
            if current_time > expires_at:
                expired_count += 1
    
    idempotency_stats["expired_keys"] = expired_count
    idempotency_stats["active_keys"] = idempotency_stats["total_keys"] - expired_count
    
    return {
        "service": "payment-api",
        "version": "1.0.0",
        "status": "healthy",
        "correlation_id": correlation_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "metrics": {
            "idempotency": idempotency_stats
        }
    }


@app.post("/purchase")
async def purchase(request: PurchaseRequest, http_request: Request):
    """
    Process a purchase transaction (authorize and capture in one step).
    
    This endpoint performs both authorization and capture in a single transaction.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        # Persist transaction
        with get_db() as db:
            transaction = Transaction(
                reference_id=get_correlation_id(),
                status=TransactionStatus.PROCESSING.value,
                transaction_type="purchase",
                amount=request.amount,
                card_last_four=request.card_number[-4:]
            )
            db.add(transaction)
            db.commit()
        
        result = payment_service.purchase(
            amount=request.amount,
            card_number=request.card_number,
            exp_date=request.exp_date,
            card_code=request.card_code
        )
        
        # Update transaction status
        with get_db() as db:
            transaction = db.query(Transaction).filter_by(reference_id=get_correlation_id()).first()
            if transaction:
                transaction.authnet_transaction_id = result.get("authnet_transaction_id")
                transaction.status = TransactionStatus.CAPTURED.value if result.get("success") else TransactionStatus.FAILED.value
                transaction.response_code = result.get("response_code")
                transaction.auth_code = result.get("auth_code")
                transaction.error_message = result.get("error")
                db.commit()
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/authorize")
async def authorize(request: AuthorizeRequest, http_request: Request):
    """
    Authorize a transaction (authorize only, no capture).
    
    This endpoint only authorizes the transaction. You must use /capture to complete the payment.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        result = payment_service.authorize(
            amount=request.amount,
            card_number=request.card_number,
            exp_date=request.exp_date,
            card_code=request.card_code
        )
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/capture")
async def capture(request: CaptureRequest, http_request: Request):
    """
    Capture a previously authorized transaction.
    
    This endpoint captures funds from a previously authorized transaction.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        result = payment_service.capture(
            transaction_id=request.transaction_id,
            amount=request.amount
        )
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/refund")
async def refund(request: RefundRequest, http_request: Request):
    """
    Refund a transaction.
    
    This endpoint processes a refund for a previously captured transaction.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        result = payment_service.refund(
            transaction_id=request.transaction_id,
            amount=request.amount,
            card_number=request.card_number,
            exp_date=request.exp_date
        )
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/void")
async def void_transaction(request: VoidRequest, http_request: Request):
    """
    Void/Cancel a transaction.
    
    This endpoint voids a transaction. Must be done on the same day, before settlement.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        result = payment_service.void(
            transaction_id=request.transaction_id
        )
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


# Subscription endpoints
@app.post("/subscriptions")
async def create_subscription(request: CreateSubscriptionRequest, http_request: Request):
    """
    Create a new subscription/recurring billing plan.
    
    This endpoint creates a subscription using Authorize.Net ARB API.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        # Parse start_date if provided (treat empty string or None as None)
        start_date = None
        if request.start_date and request.start_date.strip():
            from datetime import datetime
            try:
                start_date = datetime.fromisoformat(request.start_date.replace('Z', '+00:00'))
            except ValueError as ve:
                raise HTTPException(status_code=400, detail={"error": f"Invalid start_date format: {str(ve)}"})
            except Exception as e:
                raise HTTPException(status_code=400, detail={"error": f"Error parsing start_date: {str(e)}"})
        
        result = subscription_service.create_subscription(
            plan_name=request.plan_name,
            amount=request.amount,
            interval=request.interval,
            card_number=request.card_number,
            exp_date=request.exp_date,
            card_code=request.card_code,
            start_date=start_date,
            trial_days=request.trial_days,
            customer_email=request.customer_email,
            customer_first_name=request.customer_first_name,
            customer_last_name=request.customer_last_name
        )
        
        # Ensure result is a dictionary
        if result is None:
            result = {"success": False, "error": "No response from subscription service"}
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            # Ensure we have a proper error message
            error_detail = {
                "success": False,
                "error": result.get("error", "Subscription creation failed"),
                "subscription_id": result.get("subscription_id")
            }
            if result.get("error_code"):
                error_detail["error_code"] = result.get("error_code")
            raise HTTPException(status_code=400, detail=error_detail)
            
    except HTTPException:
        raise
    except ValueError as e:
        correlation_id = get_correlation_id()
        logger.error(
            f"Subscription creation ValueError: {str(e)}",
            extra={"correlation_id": correlation_id},
            exc_info=True
        )
        raise HTTPException(status_code=400, detail={"error": str(e), "success": False})
    except Exception as e:
        import traceback
        correlation_id = get_correlation_id()
        error_msg = str(e)
        error_traceback = traceback.format_exc()
        logger.error(
            f"Subscription creation exception: {error_msg}\n{error_traceback}",
            extra={"correlation_id": correlation_id},
            exc_info=True
        )
        # Return detailed error for debugging (traceback only in logs, not in response)
        raise HTTPException(
            status_code=500, 
            detail={
                "error": error_msg, 
                "error_type": type(e).__name__,
                "success": False
            }
        )


@app.get("/subscriptions/{subscription_id}")
async def get_subscription(subscription_id: str):
    """
    Get subscription details by subscription ID.
    
    This endpoint retrieves subscription status from Authorize.Net ARB API.
    """
    try:
        result = subscription_service.get_subscription(subscription_id)
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            # Check if it's a not found error
            error = result.get("error", "").lower()
            if "not found" in error or "invalid" in error:
                raise HTTPException(status_code=404, detail=result)
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.put("/subscriptions/{subscription_id}")
async def update_subscription(
    subscription_id: str,
    request: UpdateSubscriptionRequest,
    http_request: Request
):
    """
    Update subscription details.
    
    This endpoint updates a subscription using Authorize.Net ARB API.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = request.model_dump()
    request_dict["subscription_id"] = subscription_id  # Include subscription_id in hash
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        # Parse next_billing_date if provided
        next_billing_date = None
        if request.next_billing_date:
            from datetime import datetime
            next_billing_date = datetime.fromisoformat(request.next_billing_date.replace('Z', '+00:00'))
        
        result = subscription_service.update_subscription(
            subscription_id=subscription_id,
            amount=request.amount,
            interval=request.interval,
            next_billing_date=next_billing_date
        )
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            # Check if it's a not found error
            error = result.get("error", "").lower()
            if "not found" in error or "invalid" in error:
                raise HTTPException(status_code=404, detail=result)
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/subscriptions/{subscription_id}/cancel")
async def cancel_subscription(subscription_id: str, http_request: Request):
    """
    Cancel a subscription.
    
    This endpoint cancels a subscription using Authorize.Net ARB API.
    
    Supports idempotency via Idempotency-Key header (optional).
    """
    # Handle idempotency
    idempotency_key = http_request.headers.get("Idempotency-Key")
    store = get_idempotency_store()
    request_dict = {"subscription_id": subscription_id}
    
    if idempotency_key:
        # Validate key
        if not store.validate_key(idempotency_key):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid idempotency key",
                    "message": "Idempotency key must be a valid string (max 255 characters)"
                }
            )
        
        # Check for cached response
        try:
            cached_response = store.get(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict
            )
            if cached_response:
                return {
                    "status": "success",
                    "data": cached_response["data"],
                    "idempotent": True,
                    "cached_at": cached_response.get("cached_at")
                }
        except HTTPException:
            raise  # Re-raise conflict errors
    
    try:
        result = subscription_service.cancel_subscription(subscription_id)
        
        # Save idempotency response if key provided
        if idempotency_key:
            status_code = 200 if result.get("success") else 400
            store.set(
                key=idempotency_key,
                method=http_request.method,
                path=http_request.url.path,
                body_data=request_dict,
                status_code=status_code,
                response_data=result
            )
        
        if result.get("success"):
            return {
                "status": "success",
                "data": result
            }
        else:
            # Check if it's a not found error
            error = result.get("error", "").lower()
            if "not found" in error or "invalid" in error:
                raise HTTPException(status_code=404, detail=result)
            raise HTTPException(status_code=400, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/subscriptions/{subscription_id}/pause")
async def pause_subscription(subscription_id: str):
    """
    Pause a subscription.
    
    Note: ARB API doesn't have a direct pause operation.
    This endpoint provides guidance on how to pause a subscription.
    """
    try:
        result = subscription_service.pause_subscription(subscription_id)
        
        # Since pause is not directly supported, return the suggestion
        raise HTTPException(status_code=501, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@app.post("/subscriptions/{subscription_id}/resume")
async def resume_subscription(subscription_id: str):
    """
    Resume a paused subscription.
    
    Note: ARB API doesn't have a direct resume operation.
    This endpoint provides guidance on how to resume a subscription.
    """
    try:
        result = subscription_service.resume_subscription(subscription_id)
        
        # Since resume is not directly supported, return the suggestion
        raise HTTPException(status_code=501, detail=result)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=Config.API_HOST,
        port=Config.API_PORT,
        reload=True
    )