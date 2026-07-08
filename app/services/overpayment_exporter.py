from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.models.validation_report import OverpaymentIssue

_OVERPAYMENT_HEADERS = [
    "رقم التمويل",
    "رقم القسط",
    "نوع المشكلة",
    "المبلغ المسدد",
    "المبلغ المجدول",
    "الفرق الزائد",
    "الوصف",
]


def build_overpayment_issues_workbook(issues: list[OverpaymentIssue]) -> BytesIO:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Overpayment Issues"
    worksheet.append(_OVERPAYMENT_HEADERS)

    header_font = Font(bold=True)
    for cell in worksheet[1]:
        cell.font = header_font

    for issue in issues:
        worksheet.append(
            [
                issue.fund_file_no,
                issue.installment_id,
                issue.issue_type_label,
                float(issue.paid_amount),
                float(issue.scheduled_amount),
                float(issue.excess_amount),
                issue.description,
            ]
        )

    for column_index, header in enumerate(_OVERPAYMENT_HEADERS, start=1):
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
