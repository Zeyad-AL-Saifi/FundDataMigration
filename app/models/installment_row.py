from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class InstallmentRow:
    sheet_name: str
    row_number: int
    fund_file_no_raw: object
    installment_id: int
    installment_date: date
    installment_value: Decimal
    inst_principle_value: Decimal
    inst_profit_value: Decimal
    inst_insurance_value: Decimal
