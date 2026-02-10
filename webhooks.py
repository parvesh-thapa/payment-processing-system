"""Webhook endpoints for Authorize.Net payment events."""
import json
import hashlib
import hmac
import logging
from datetime import datetime
from fastapi import APIRouter, Request, HTTPException, Header
from typing import Optional
from database import get_db, Transaction, WebhookEvent, TransactionStatus
from event_queue import publish_event

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])

WEBHOOK_SECRET = "your_webhook_signature_key"  # Set via env var


def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Verify Authorize.Net webhook signature."""
    expected = hmac.new(
        WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha512
    ).hexdigest().upper()
    return hmac.compare_digest(expected, signature.upper())


@router.post("/authnet")
async def handle_authnet_webhook(
    request: Request,
    x_anet_signature: Optional[str] = Header(None)
):
    """
    Handle Authorize.Net webhook events.
    
    Events include:
    - net.authorize.payment.authorization.created
    - net.authorize.payment.priorAuthCapture.created
    - net.authorize.payment.authcapture.created
    - net.authorize.payment.capture.created
    - net.authorize.payment.refund.created
    - net.authorize.payment.void.created
    - net.authorize.payment.fraud.declined
    """
    body = await request.body()
    
    # Verify signature
    if x_anet_signature and not verify_webhook_signature(body, x_anet_signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    
    try:
        payload = json.loads(body)
        event_type = payload.get("eventType")
        event_id = payload.get("webhookId")
        
        if not event_type or not event_id:
            raise HTTPException(status_code=400, detail="Missing event data")
        
        # Idempotent check
        with get_db() as db:
            existing = db.query(WebhookEvent).filter_by(event_id=event_id).first()
            if existing:
                logger.info(f"Duplicate webhook {event_id}, skipping")
                return {"status": "already_processed"}
            
            # Store webhook event
            webhook_event = WebhookEvent(
                event_id=event_id,
                event_type=event_type,
                transaction_id=payload.get("payload", {}).get("id"),
                payload=json.dumps(payload),
                processed=0
            )
            db.add(webhook_event)
            db.commit()
            
            # Publish to event queue for async processing
            publish_event("webhook.received", {
                "event_id": event_id,
                "event_type": event_type,
                "payload": payload
            })
        
        return {"status": "received", "event_id": event_id}
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Webhook processing error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Processing failed")


@router.get("/events/{event_id}")
async def get_webhook_event(event_id: str):
    """Retrieve webhook event by ID."""
    with get_db() as db:
        event = db.query(WebhookEvent).filter_by(event_id=event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        
        return {
            "event_id": event.event_id,
            "event_type": event.event_type,
            "transaction_id": event.transaction_id,
            "processed": bool(event.processed),
            "retry_count": event.retry_count,
            "created_at": event.created_at.isoformat(),
            "processed_at": event.processed_at.isoformat() if event.processed_at else None
        }
