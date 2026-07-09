from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class FundPaymentSummary(BaseModel):
    fund_id: int
    fund_file_no: str
    payment_count: int
    total_paid_amount: Decimal
    total_principle_paid: Decimal
    total_profit_paid: Decimal
    last_payment_date: Optional[date] = None
