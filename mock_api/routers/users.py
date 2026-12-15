# mock_api/routers/users.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from mock_api.auth import CurrentUser, Principal, require_owner
from mock_api.database import get_db
from mock_api.models import AWAITING_CONFIRMATION, UserTable, OrderTable, TicketTable

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


def _get_profile(user_id: str, actor: Principal, db: Session) -> UserTable:
    clean_id = user_id.strip().upper()
    not_found = f"User ID '{user_id}' not found."
    require_owner(actor, clean_id, detail=not_found, allow_admin=True)
    user = db.get(UserTable, clean_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found)
    return user


@router.get("/me", summary="Get the signed-in customer profile")
def get_my_profile(actor: CurrentUser, db: Session = Depends(get_db)):
    return _get_profile(actor.user_id, actor, db).model_dump()


@router.get("/me/summary", summary="Get the signed-in customer summary")
def get_my_summary(actor: CurrentUser, db: Session = Depends(get_db)):
    return get_user_summary(actor.user_id, actor, db)


@router.get("/{user_id}", summary="Get user profile by user_id")
def get_user_profile(user_id: str, actor: CurrentUser, db: Session = Depends(get_db)):
    return _get_profile(user_id, actor, db).model_dump()


@router.get("/{user_id}/summary", summary="Get customer summary including active orders and tickets")
def get_user_summary(user_id: str, actor: CurrentUser, db: Session = Depends(get_db)):
    user = _get_profile(user_id, actor, db)
    orders = db.exec(select(OrderTable).where(OrderTable.user_id == user.user_id)).all()
    tickets = db.exec(select(TicketTable).where(TicketTable.user_id == user.user_id)).all()

    active_statuses = {AWAITING_CONFIRMATION, "Processing", "In Transit", "Shipped", "Pending Payment", "Delayed"}
    active_orders = [o for o in orders if o.status in active_statuses]
    open_tickets = [t for t in tickets if t.status in ["open", "In Progress"]]

    return {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "total_orders": len(orders),
        "active_orders_count": len(active_orders),
        "active_orders": [o.order_id for o in active_orders],
        "total_tickets": len(tickets),
        "open_tickets_count": len(open_tickets),
        "open_tickets": [t.ticket_id for t in open_tickets]
    }
