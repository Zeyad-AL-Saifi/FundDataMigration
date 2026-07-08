from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Iterable

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.config import Settings, get_settings
from app.models.payment_row import PaymentRow
from app.services.date_parser import parse_payment_date

PAYMENT_COLUMNS = {
    "fund_file_no": 9,
    "installment_id": 10,
    "payed_on": 11,
    "total_paid_value": 12,
    "payed_principle_value": 13,
    "payed_profit_value": 14,
    "payed_insurance_value": 15,
    "early_payment_flag": 16,
}


def read_payment_workbook(
    file_bytes: bytes,
    settings: Settings | None = None,
) -> dict[str, list[PaymentRow]]:
    settings = settings or get_settings()
    workbook = load_workbook(BytesIO(file_bytes), data_only=True)
    sheets_data: dict[str, list[PaymentRow]] = {}

    for worksheet in workbook.worksheets:
        if worksheet.title == settings.funds_sheet_name:
            continue

        sheets_data[worksheet.title] = _read_sheet_payments(worksheet, settings)

    return sheets_data


def _read_sheet_payments(worksheet: Worksheet, settings: Settings) -> list[PaymentRow]:
    data_start_row = _find_data_start_row(worksheet)
    if data_start_row is None:
        return []

    payments: list[PaymentRow] = []
    for row_number in range(data_start_row, worksheet.max_row + 1):
        payment = _parse_payment_row(worksheet, row_number, settings)
        if payment is not None:
            payments.append(payment)

    return payments


def _find_data_start_row(worksheet: Worksheet) -> int | None:
    for row_number in range(1, min(worksheet.max_row, 10) + 1):
        installment_value = worksheet.cell(row_number, PAYMENT_COLUMNS["installment_id"]).value
        fund_value = worksheet.cell(row_number, PAYMENT_COLUMNS["fund_file_no"]).value

        if _is_installment_id(installment_value) and fund_value not in (None, ""):
            return row_number

    return None


def _parse_payment_row(
    worksheet: Worksheet,
    row_number: int,
    settings: Settings,
) -> PaymentRow | None:
    installment_raw = worksheet.cell(row_number, PAYMENT_COLUMNS["installment_id"]).value
    if not _is_installment_id(installment_raw):
        return None

    fund_file_no = _to_text(worksheet.cell(row_number, PAYMENT_COLUMNS["fund_file_no"]).value)
    if not fund_file_no:
        return None

    payed_on_raw = worksheet.cell(row_number, PAYMENT_COLUMNS["payed_on"]).value
    early_flag = worksheet.cell(row_number, PAYMENT_COLUMNS["early_payment_flag"]).value

    return PaymentRow(
        sheet_name=worksheet.title,
        row_number=row_number,
        fund_file_no=fund_file_no,
        installment_id=int(installment_raw),
        payed_on_raw=payed_on_raw,
        payed_on=parse_payment_date(payed_on_raw),
        total_paid_value=_to_decimal(
            worksheet.cell(row_number, PAYMENT_COLUMNS["total_paid_value"]).value
        ),
        payed_principle_value=_to_decimal(
            worksheet.cell(row_number, PAYMENT_COLUMNS["payed_principle_value"]).value
        ),
        payed_profit_value=_to_decimal(
            worksheet.cell(row_number, PAYMENT_COLUMNS["payed_profit_value"]).value
        ),
        payed_insurance_value=_to_decimal(
            worksheet.cell(row_number, PAYMENT_COLUMNS["payed_insurance_value"]).value
        ),
        is_early_payment=_is_early_payment(early_flag, settings),
    )


def _is_installment_id(value: object) -> bool:
    if isinstance(value, bool):
        return False

    if isinstance(value, int):
        return value > 0

    if isinstance(value, float):
        return value.is_integer() and value > 0

    if isinstance(value, str):
        text = value.strip()
        return text.isdigit() and int(text) > 0

    return False


def _is_early_payment(value: object, settings: Settings) -> bool:
    if value is None:
        return False

    return settings.early_payment_flag_text in str(value).strip()


def _to_decimal(value: object) -> Decimal:
    if value is None or value == "":
        return Decimal("0")

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _to_text(value: object) -> str:
    if value is None:
        return ""

    return str(value).strip()


def iter_sheet_names(file_bytes: bytes, settings: Settings | None = None) -> Iterable[str]:
    settings = settings or get_settings()
    workbook = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)

    for worksheet in workbook.worksheets:
        if worksheet.title != settings.funds_sheet_name:
            yield worksheet.title

    workbook.close()
