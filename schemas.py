from pydantic import BaseModel
from datetime import date

class MemberCreate(BaseModel):
    name: str
    phone: str
    plan_name: str = "1 Month"
    expiry_date: date
    amount_paid: int = 1000
    email: str

class CheckInRequest(BaseModel):
    phone: str

class RenewRequest(BaseModel):
    months: int = 1
    amount: int = 1000