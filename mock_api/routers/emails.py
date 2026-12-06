from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from mock_api.auth import require_admin
from mock_api.database import get_db
from mock_api.models import UserTable

router = APIRouter(
    prefix="/emails",
    tags=["Emails"]
)


class EmailRequest(BaseModel):
    user_id: str
    subject: str
    message: str


@router.post("/notify", dependencies=[Depends(require_admin)])
def notify_email(request: EmailRequest, db: Session = Depends(get_db)):
    user = db.get(UserTable, request.user_id.strip().upper())
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    print(f"Simulated email notification for user {user.user_id}")
    return {
        "recipient_name": user.name,
        "recipient_email": user.email,
        "subject": request.subject,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
