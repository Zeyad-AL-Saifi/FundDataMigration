from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.models.validation_report import OverpaymentIssuesReport, ValidationReport
from app.services.overpayment_exporter import build_overpayment_issues_workbook
from app.services.validator import PaymentValidator

router = APIRouter(prefix="/api/validation", tags=["validation"])


async def _read_excel_upload(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Excel file is required")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    return file_bytes


@router.post("", response_model=ValidationReport)
async def validate_payments(file: UploadFile = File(...)) -> ValidationReport:
    file_bytes = await _read_excel_upload(file)
    validator = PaymentValidator()

    try:
        return validator.validate(file_bytes)
    except Exception:
        raise HTTPException(status_code=500, detail="Validation failed")


@router.post("/overpayments", response_model=OverpaymentIssuesReport)
async def validate_overpayments(file: UploadFile = File(...)) -> OverpaymentIssuesReport:
    file_bytes = await _read_excel_upload(file)
    validator = PaymentValidator()

    try:
        report = validator.validate(file_bytes)
    except Exception:
        raise HTTPException(status_code=500, detail="Validation failed")

    return OverpaymentIssuesReport(
        is_valid=report.summary.overpayment_issues == 0,
        total_issues=report.summary.overpayment_issues,
        issues=report.overpayment_issues,
    )


@router.post("/overpayments/export")
async def export_overpayments(file: UploadFile = File(...)) -> StreamingResponse:
    file_bytes = await _read_excel_upload(file)
    validator = PaymentValidator()

    try:
        report = validator.validate(file_bytes)
        workbook_buffer = build_overpayment_issues_workbook(report.overpayment_issues)
    except Exception:
        raise HTTPException(status_code=500, detail="Validation failed")

    return StreamingResponse(
        workbook_buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="overpayment_issues.xlsx"',
        },
    )
