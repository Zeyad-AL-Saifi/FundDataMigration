from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.services.payment_summary_exporter import build_payment_summary_workbook
from app.services.payment_summary_service import PaymentSummaryService

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/payment-summary/export")
async def export_payment_summary() -> StreamingResponse:
    service = PaymentSummaryService()

    try:
        summaries = service.get_all_summaries()
        workbook_buffer = build_payment_summary_workbook(summaries)
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to export payment summary")

    return StreamingResponse(
        workbook_buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="payment_summary.xlsx"',
        },
    )
