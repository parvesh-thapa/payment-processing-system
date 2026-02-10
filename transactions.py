"""Transaction query endpoints for status lookup."""
from fastapi import APIRouter, HTTPException
from database import get_db, Transaction
from typing import List, Optional

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("/{reference_id}")
async def get_transaction(reference_id: str):
    """
    Get transaction details by reference ID.
    
    Use this endpoint to check transaction status after API timeout or failure.
    """
    with get_db() as db:
        transaction = db.query(Transaction).filter_by(reference_id=reference_id).first()
        
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        return {
            "reference_id": transaction.reference_id,
            "authnet_transaction_id": transaction.authnet_transaction_id,
            "status": transaction.status,
            "transaction_type": transaction.transaction_type,
            "amount": transaction.amount,
            "card_last_four": transaction.card_last_four,
            "response_code": transaction.response_code,
            "auth_code": transaction.auth_code,
            "error_message": transaction.error_message,
            "retry_count": transaction.retry_count,
            "created_at": transaction.created_at.isoformat(),
            "updated_at": transaction.updated_at.isoformat()
        }


@router.get("/")
async def list_transactions(
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """
    List transactions with optional status filter.
    
    Query parameters:
    - status: Filter by status (pending, authorized, captured, failed, voided, refunded)
    - limit: Max results (default 100, max 1000)
    - offset: Pagination offset
    """
    if limit > 1000:
        limit = 1000
    
    with get_db() as db:
        query = db.query(Transaction)
        
        if status:
            query = query.filter_by(status=status)
        
        transactions = query.order_by(Transaction.created_at.desc()).limit(limit).offset(offset).all()
        
        return {
            "transactions": [
                {
                    "reference_id": t.reference_id,
                    "authnet_transaction_id": t.authnet_transaction_id,
                    "status": t.status,
                    "transaction_type": t.transaction_type,
                    "amount": t.amount,
                    "created_at": t.created_at.isoformat()
                }
                for t in transactions
            ],
            "count": len(transactions),
            "limit": limit,
            "offset": offset
        }
