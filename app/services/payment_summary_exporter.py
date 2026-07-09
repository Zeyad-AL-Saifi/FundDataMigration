from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.models.fund_payment_summary import FundPaymentSummary

_PAYMENT_SUMMARY_HEADERS = [
    "رقم الطلب",
    "رقم التمويل",
    "عدد الدفعات",
    "مجموع مبلغ الدفعات المسددة",
    "مجموع رأس المال المسدد",
    "مجموع الفائدة المسددة",
    "تاريخ آخر دفعة",
]


def build_payment_summary_workbook(summaries: list[FundPaymentSummary]) -> BytesIO:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Payment Summary"
    worksheet.append(_PAYMENT_SUMMARY_HEADERS)

    header_font = Font(bold=True)
    for cell in worksheet[1]:
        cell.font = header_font

    for summary in summaries:
        worksheet.append(
            [
                summary.fund_id,
                summary.fund_file_no,
                summary.payment_count,
                float(summary.total_paid_amount),
                float(summary.total_principle_paid),
                float(summary.total_profit_paid),
                summary.last_payment_date.isoformat() if summary.last_payment_date else "",
            ]
        )

    for column_index, header in enumerate(_PAYMENT_SUMMARY_HEADERS, start=1):
        column_letter = get_column_letter(column_index)
        max_length = len(header)
        for row in worksheet.iter_rows(
            min_row=2,
            max_row=worksheet.max_row,
            min_col=column_index,
            max_col=column_index,
        ):
            cell_value = row[0].value
            if cell_value is not None:
                max_length = max(max_length, len(str(cell_value)))
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 60)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer
