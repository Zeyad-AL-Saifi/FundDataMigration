from decimal import Decimal, InvalidOperation
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.config import Settings, get_settings
from app.models.installment_row import InstallmentRow
from app.services.date_parser import parse_payment_date

INSTALLMENT_COLUMNS = {
    "fund_file_no": 1,
    "installment_id": 2,
    "installment_date": 3,
    "installment_value": 4,
    "inst_principle_value": 5,
    "inst_profit_value": 6,
    "inst_insurance_value": 7,
}


def read_installments_workbook(
    file_bytes: bytes,
    settings: Settings | None = None,
) -> dict[str, list[InstallmentRow]]:
    settings = settings or get_settings()
    workbook = load_workbook(BytesIO(file_bytes), data_only=True)
    sheets_data: dict[str, list[InstallmentRow]] = {}

    for worksheet in workbook.worksheets:
        if worksheet.title == settings.funds_sheet_name:
            continue
        sheets_data[worksheet.title] = _read_sheet_installments(worksheet)

    return sheets_data


def _read_sheet_installments(worksheet: Worksheet) -> list[InstallmentRow]:
    data_start_row = _find_data_start_row(worksheet)
    if data_start_row is None:
        return []

    installments: list[InstallmentRow] = []
    for row_number in range(data_start_row, worksheet.max_row + 1):
        row = _parse_installment_row(worksheet, row_number)
        if row is not None:
            installments.append(row)

    return installments


def _find_data_start_row(worksheet: Worksheet) -> int | None:
    for row_number in range(1, min(worksheet.max_row, 15) + 1):
        installment_raw = worksheet.cell(row_number, INSTALLMENT_COLUMNS["installment_id"]).value
        date_raw = worksheet.cell(row_number, INSTALLMENT_COLUMNS["installment_date"]).value
        if _is_installment_id(installment_raw) and parse_payment_date(date_raw) is not None:
            return row_number
    return None


def _parse_installment_row(worksheet: Worksheet, row_number: int) -> InstallmentRow | None:
    installment_raw = worksheet.cell(row_number, INSTALLMENT_COLUMNS["installment_id"]).value
    if not _is_installment_id(installment_raw):
        return None

    date_raw = worksheet.cell(row_number, INSTALLMENT_COLUMNS["installment_date"]).value
    installment_date = parse_payment_date(date_raw)
    if installment_date is None:
        return None

    return InstallmentRow(
        sheet_name=worksheet.title,
        row_number=row_number,
        fund_file_no_raw=worksheet.cell(row_number, INSTALLMENT_COLUMNS["fund_file_no"]).value,
        installment_id=int(float(installment_raw)),
        installment_date=installment_date,
        installment_value=_to_decimal(
            worksheet.cell(row_number, INSTALLMENT_COLUMNS["installment_value"]).value
        ),
        inst_principle_value=_to_decimal(
            worksheet.cell(row_number, INSTALLMENT_COLUMNS["inst_principle_value"]).value
        ),
        inst_profit_value=_to_decimal(
            worksheet.cell(row_number, INSTALLMENT_COLUMNS["inst_profit_value"]).value
        ),
        inst_insurance_value=_to_decimal(
            worksheet.cell(row_number, INSTALLMENT_COLUMNS["inst_insurance_value"]).value
        ),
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


def _to_decimal(value: object) -> Decimal:
    if value is None or value == "":
        return Decimal("0")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal("0")
