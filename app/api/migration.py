from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.models.validation_report import MigrationResult, ValidationReport
from app.services.installment_rebuilder import InstallmentRebuilder
from app.services.migrator import PaymentMigrator

router = APIRouter(prefix="/api/migration", tags=["migration"])


class MigrationResponse(ValidationReport):
    migration: MigrationResult | None = None


class InstallmentRebuildResponse(BaseModel):
    status: str
    processed_funds: int
    failed_funds: list[dict[str, str]]


async def _read_excel_upload(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Excel file is required")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    return file_bytes


@router.post("/start", response_model=MigrationResponse)
async def start_migration(file: UploadFile = File(...)) -> MigrationResponse:
    file_bytes = await _read_excel_upload(file)

    migrator = PaymentMigrator()

    try:
        validation_report, migration_result = migrator.migrate(file_bytes)
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))
    except Exception:
        raise HTTPException(status_code=500, detail="Migration failed")

    if migration_result is None:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Migration blocked due to validation errors",
                "validation": validation_report.model_dump(),
            },
        )

    return MigrationResponse(
        **validation_report.model_dump(),
        migration=migration_result,
    )


@router.post("/rebuild-installments", response_model=InstallmentRebuildResponse)
async def rebuild_installments(
    file: UploadFile = File(...),
    fund_file_no: str = Form(...),
) -> InstallmentRebuildResponse:
    file_bytes = await _read_excel_upload(file)
    fund_file_no = fund_file_no.strip()
    if not fund_file_no:
        raise HTTPException(status_code=400, detail="fund_file_no is required")

    rebuilder = InstallmentRebuilder()

    try:
        result = rebuilder.rebuild(file_bytes, fund_file_no)
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception:
        raise HTTPException(status_code=500, detail="Installment rebuild failed")

    return InstallmentRebuildResponse(
        status=result.status,
        processed_funds=result.processed_funds,
        failed_funds=result.failed_funds,
    )
