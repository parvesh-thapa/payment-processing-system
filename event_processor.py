"""Event processor worker for async webhook processing."""
import logging
import time
from datetime import datetime
from database import get_db, Transaction, WebhookEvent, TransactionStatus
from event_queue import consume_events

logger = logging.getLogger(__name__)


def process_webhook_event(event: dict) -> None:
    """Process webhook event and update transaction state."""
    event_type = event.get("event_type")
    data = event.get("data", {})
    
    if event_type != "webhook.received":
        return
    
    event_id = data.get("event_id")
    payload = data.get("payload", {})
    authnet_event_type = payload.get("eventType", "")
    
    with get_db() as db:
        webhook = db.query(WebhookEvent).filter_by(event_id=event_id).first()
        if not webhook or webhook.processed:
            return
        
        try:
            # Extract transaction data
            trans_id = payload.get("payload", {}).get("id")
            
            # Update transaction based on event type
            if "authorization.created" in authnet_event_type:
                update_transaction_status(db, trans_id, TransactionStatus.AUTHORIZED)
            elif "capture.created" in authnet_event_type or "authcapture.created" in authnet_event_type:
                update_transaction_status(db, trans_id, TransactionStatus.CAPTURED)
            elif "refund.created" in authnet_event_type:
                update_transaction_status(db, trans_id, TransactionStatus.REFUNDED)
            elif "void.created" in authnet_event_type:
                update_transaction_status(db, trans_id, TransactionStatus.VOIDED)
            elif "fraud.declined" in authnet_event_type:
                update_transaction_status(db, trans_id, TransactionStatus.FAILED)
            
            # Mark webhook as processed
            webhook.processed = 1
            webhook.processed_at = datetime.utcnow()
            db.commit()
            
            logger.info(f"Processed webhook {event_id}: {authnet_event_type}")
            
        except Exception as e:
            webhook.retry_count += 1
            db.commit()
            logger.error(f"Failed to process webhook {event_id}: {e}", exc_info=True)
            raise


def update_transaction_status(db, trans_id: str, status: TransactionStatus) -> None:
    """Update transaction status in database."""
    transaction = db.query(Transaction).filter_by(authnet_transaction_id=trans_id).first()
    if transaction:
        transaction.status = status.value
        transaction.updated_at = datetime.utcnow()


def run_worker():
    """Run event processor worker."""
    logger.info("Starting event processor worker...")
    consume_events(process_webhook_event)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker()
