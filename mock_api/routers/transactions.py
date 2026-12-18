# mock_api/routers/transactions.py
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlmodel import Session, select
from mock_api.auth import CurrentUser, require_owner
from mock_api.database import get_db
from mock_api.models import TransactionTable


class TransactionResponse(BaseModel):
    transaction_id: str
    user_id: str
    amount_vnd: float
    payment_method: str  # "VNPay QR", "MoMo", "Cash on Delivery", etc.
    status: str  # "Success", "Pending", "Failed", "Refunded", etc.
    timestamp: str
    linked_order: Optional[str] = None
    note: Optional[str] = None


router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"]
)


@router.get("/me", response_model=list[TransactionResponse], summary="List transactions for the signed-in customer")
def list_my_transactions(actor: CurrentUser, db: Session = Depends(get_db)):
    txns = db.exec(
        select(TransactionTable).where(TransactionTable.user_id == actor.user_id)
    ).all()
    txns.sort(key=lambda t: t.timestamp or "", reverse=True)
    return [t.model_dump() for t in txns]


@router.get("/{txn_id}", response_model=TransactionResponse, summary="Get transaction details")
def get_transaction(txn_id: str, actor: CurrentUser, db: Session = Depends(get_db)):
    """
    Retrieve payment transaction details by ID.
    Shows payment status, amount, method, and linked order.
    """
    clean_id = txn_id.strip()
    statement = select(TransactionTable).where(TransactionTable.transaction_id == clean_id)
    txn = db.exec(statement).first()

    not_found = f"Transaction '{clean_id}' not found"
    if not txn:
        raise HTTPException(status_code=404, detail=not_found)
    require_owner(actor, txn.user_id, detail=not_found, allow_admin=True)

    print(f"[TRANSACTION RETRIEVED DB] ID: {clean_id} | Status: {txn.status} | Amount: {txn.amount_vnd} VND | Method: {txn.payment_method}")
    return txn.model_dump()
