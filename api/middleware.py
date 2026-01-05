"""Middleware for correlation IDs and request tracing."""
import uuid
import time
import contextvars
import logging
from datetime import datetime
from typing import Callable
from fastapi import Request, Response

# Context variable for correlation ID
correlation_id_context: contextvars.ContextVar[str] = contextvars.ContextVar('correlation_id', default=None)

# Configure logger
logger = logging.getLogger(__name__)


def generate_correlation_id(service: str = "api") -> str:
    """
    Generate a unique correlation ID.
    
    Format: {service}-{timestamp}-{random}
    Example: api-20240115103045-abc123def456
    
    Args:
        service: Service name prefix
        
    Returns:
        Unique correlation ID string
    """
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    random_part = uuid.uuid4().hex[:12]
    return f"{service}-{timestamp}-{random_part}"


def get_correlation_id() -> str:
    """
    Get correlation ID from context.
    
    Returns:
        Correlation ID string or "unknown" if not set
    """
    try:
        corr_id = correlation_id_context.get()
        return corr_id if corr_id else "unknown"
    except LookupError:
        return "unknown"


async def correlation_id_middleware(request: Request, call_next: Callable) -> Response:
    """
    FastAPI middleware to add correlation IDs to requests and responses.
    
    This middleware:
    1. Extracts X-Correlation-ID from request headers, or generates a new one
    2. Stores it in context for use throughout the request lifecycle
    3. Adds it to response headers
    4. Logs request/response with correlation ID
    """
    # Extract or generate correlation ID
    correlation_id = request.headers.get("X-Correlation-ID")
    if not correlation_id:
        correlation_id = generate_correlation_id()
    
    # Store in context
    correlation_id_context.set(correlation_id)
    
    # Store in request state for access in endpoints
    request.state.correlation_id = correlation_id
    
    # Log request start
    start_time = time.time()
    logger.info(
        "Request started",
        extra={
            "correlation_id": correlation_id,
            "method": request.method,
            "path": str(request.url.path),
            "query_params": str(request.query_params),
            "client_ip": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent", "unknown")
        }
    )
    
    try:
        # Process request
        response = await call_next(request)
        
        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000
        
        # Add correlation ID to response headers
        response.headers["X-Correlation-ID"] = correlation_id
        
        # Log request completion
        logger.info(
            "Request completed",
            extra={
                "correlation_id": correlation_id,
                "method": request.method,
                "path": str(request.url.path),
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2)
            }
        )
        
        return response
        
    except Exception as e:
        # Calculate duration for error case
        duration_ms = (time.time() - start_time) * 1000
        
        # Log error
        logger.error(
            "Request failed",
            extra={
                "correlation_id": correlation_id,
                "method": request.method,
                "path": str(request.url.path),
                "error": str(e),
                "error_type": type(e).__name__,
                "duration_ms": round(duration_ms, 2)
            },
            exc_info=True
        )
        
        # Re-raise exception
        raise

