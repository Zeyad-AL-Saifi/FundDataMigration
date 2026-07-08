from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.validation_report import MigrationResult, ValidationReport
from app.services.migrator import PaymentMigrator

router = APIRouter(prefix="/api/migration", tags=["migration"])


class MigrationResponse(ValidationReport):
    migration: MigrationResult | None = None


@router.post("/start", response_model=MigrationResponse)
async def start_migration(file: UploadFile = File(...)) -> MigrationResponse:
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Excel file is required")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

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
