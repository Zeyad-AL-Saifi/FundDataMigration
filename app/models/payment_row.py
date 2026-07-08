from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional


@dataclass
class PaymentRow:
    sheet_name: str
    row_number: int
    fund_file_no: str
    installment_id: int
    payed_on_raw: object
    payed_on: Optional[date]
    total_paid_value: Decimal
    payed_principle_value: Decimal
    payed_profit_value: Decimal
    payed_insurance_value: Decimal
    is_early_payment: bool
