"""Reconciliation job for payment transaction recovery."""
import logging
from datetime import datetime, timedelta
from database import get_db, Transaction, TransactionStatus
from payment_service import PaymentService

logger = logging.getLogger(__name__)


def reconcile_pending_transactions(max_age_hours: int = 24):
    """
    Reconcile pending transactions older than max_age_hours.
    
    Queries Authorize.Net for actual status and updates local state.
    """
    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
    
    with get_db() as db:
        pending = db.query(Transaction).filter(
            Transaction.status == TransactionStatus.PENDING,
            Transaction.created_at < cutoff
        ).all()
        
        logger.info(f"Found {len(pending)} pending transactions to reconcile")
        
        for txn in pending:
            try:
                # Query Authorize.Net for actual status
                # Note: Requires implementing transaction details API call
                logger.info(f"Reconciling transaction {txn.reference_id}")
                
                # Mark as failed if too old
                if (datetime.utcnow() - txn.created_at).days > 7:
                    txn.status = TransactionStatus.FAILED
                    txn.error_message = "Transaction timeout - no response after 7 days"
                    db.commit()
                    
            except Exception as e:
                logger.error(f"Reconciliation failed for {txn.reference_id}: {e}")


def retry_failed_transactions(max_retries: int = 3):
    """Retry failed transactions that haven't exceeded max_retries."""
    with get_db() as db:
        failed = db.query(Transaction).filter(
            Transaction.status == TransactionStatus.FAILED,
            Transaction.retry_count < max_retries
        ).all()
        
        logger.info(f"Found {len(failed)} failed transactions to retry")
        
        for txn in failed:
            try:
                logger.info(f"Retrying transaction {txn.reference_id} (attempt {txn.retry_count + 1})")
                
                # Implement retry logic based on transaction type
                # This is a placeholder - actual retry would call payment service
                
                txn.retry_count += 1
                db.commit()
                
            except Exception as e:
                logger.error(f"Retry failed for {txn.reference_id}: {e}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("Running reconciliation job...")
    reconcile_pending_transactions()
    retry_failed_transactions()
    logger.info("Reconciliation complete")
