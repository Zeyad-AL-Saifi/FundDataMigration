from datetime import date, datetime, timedelta
from typing import Optional

EXCEL_EPOCH = datetime(1899, 12, 30)

# Mirrors the C# TryParseExact formats (order matters).
PAYMENT_DATE_FORMATS = (
    "%d-%m-%Y",          # dd-MM-yyyy
    "%m-%d-%Y",          # MM-dd-yyyy
    "%d/%m/%Y",          # d/M/yyyy, dd/MM/yyyy
    "%m/%d/%Y",          # M/d/yyyy, MM/dd/yyyy
    "%Y/%m/%d",          # yyyy/MM/dd
    "%Y-%m-%d",          # yyyy-MM-dd
    "%m/%d/%Y %I:%M:%S %p",  # M/d/yyyy h:mm:ss tt, MM/dd/yyyy h:mm:ss tt
)


def parse_payment_date(value: object) -> Optional[date]:
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, (int, float)):
        return _parse_excel_serial(float(value))

    text = str(value).strip()
    if not text:
        return None

    if text.replace(".", "", 1).isdigit():
        return _parse_excel_serial(float(text))

    parsed = _parse_exact_date_text(text)
    if parsed is not None:
        return parsed

    return None


def _parse_exact_date_text(text: str) -> Optional[date]:
    normalized = " ".join(text.split())

    for date_format in PAYMENT_DATE_FORMATS:
        try:
            return datetime.strptime(normalized, date_format).date()
        except ValueError:
            continue

    if " " in normalized and ":" in normalized:
        date_part, time_part = normalized.rsplit(" ", 1)
        for date_format in PAYMENT_DATE_FORMATS[:6]:
            try:
                parsed_date = datetime.strptime(date_part, date_format).date()
            except ValueError:
                continue

            for time_format in ("%I:%M:%S %p", "%#I:%M:%S %p", "%-I:%M:%S %p"):
                try:
                    parsed_time = datetime.strptime(time_part.upper(), time_format).time()
                    return datetime.combine(parsed_date, parsed_time).date()
                except ValueError:
                    continue

    return None


def _parse_excel_serial(serial: float) -> Optional[date]:
    if serial <= 0 or serial > 100000:
        return None

    try:
        return (EXCEL_EPOCH + timedelta(days=serial)).date()
    except (OverflowError, ValueError):
        return None
