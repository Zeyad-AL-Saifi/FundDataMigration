from dataclasses import dataclass

from app.config import Settings, get_settings
from app.repositories.oracle_repo import OracleRepository, _normalize_fund_file_no
from app.services.installment_reader import read_installments_workbook


@dataclass
class InstallmentRebuildResult:
    status: str
    processed_funds: int
    failed_funds: list[dict[str, str]]


class InstallmentRebuilder:
    def __init__(
        self,
        repository: OracleRepository | None = None,
        settings: Settings | None = None,
    ):
        self.repository = repository or OracleRepository()
        self.settings = settings or get_settings()

    def rebuild(self, file_bytes: bytes, fund_file_no: str) -> InstallmentRebuildResult:
        fund_file_no = fund_file_no.strip()
        if not fund_file_no:
            raise ValueError("fund_file_no is required")

        sheets_data = read_installments_workbook(file_bytes, self.settings)
        sheets_by_normalized = {
            _normalize_fund_file_no(sheet_name): (sheet_name, rows)
            for sheet_name, rows in sheets_data.items()
        }

        sheet_entry = sheets_by_normalized.get(_normalize_fund_file_no(fund_file_no))
        if sheet_entry is None:
            return InstallmentRebuildResult(
                status="failed",
                processed_funds=0,
                failed_funds=[
                    {
                        "sheet_name": fund_file_no,
                        "error": "Sheet not found in Excel",
                    }
                ],
            )

        sheet_name, installment_rows = sheet_entry
        failed_funds: list[dict[str, str]] = []

        with self.repository.connect() as connection:
            try:
                self._rebuild_fund(connection, sheet_name, installment_rows)
                connection.commit()
            except Exception as error:
                connection.rollback()
                failed_funds.append({"sheet_name": sheet_name, "error": str(error)})

        if failed_funds:
            return InstallmentRebuildResult(
                status="failed",
                processed_funds=0,
                failed_funds=failed_funds,
            )

        return InstallmentRebuildResult(
            status="completed",
            processed_funds=1,
            failed_funds=[],
        )

    def _rebuild_fund(self, connection, sheet_name: str, installment_rows: list) -> None:
        if not installment_rows:
            raise ValueError(f"No installment rows found in sheet {sheet_name}")

        fund_id = self.repository.get_fund_id_by_file_no(connection, sheet_name)
        if fund_id is None:
            raise ValueError(f"Fund not found for sheet {sheet_name}")

        for row in installment_rows:
            raw = row.fund_file_no_raw
            if raw in (None, ""):
                continue

            row_fund_file_no = _normalize_fund_file_no(str(raw).strip())
            expected_fund_file_no = _normalize_fund_file_no(sheet_name)
            if row_fund_file_no != expected_fund_file_no:
                raise ValueError(
                    f"FUND_FILE_NO mismatch at row {row.row_number} in sheet {sheet_name}: "
                    f"excel={raw}, expected={sheet_name}"
                )

        self.repository.delete_payments_by_fund_id(connection, fund_id)
        self.repository.delete_installments_by_fund_id(connection, fund_id)

        for row in installment_rows:
            self.repository.insert_installment(connection, fund_id, row)
