from collections import defaultdict

from app.config import Settings, get_settings
from app.fund_exclusions import is_excluded_fund_file_no
from app.models.validation_report import MigrationResult, ValidationReport
from app.repositories.oracle_repo import OracleRepository
from app.services.excel_reader import read_payment_workbook
from app.services.validator import PaymentValidator


class PaymentMigrator:
    def __init__(
        self,
        repository: OracleRepository | None = None,
        validator: PaymentValidator | None = None,
        settings: Settings | None = None,
    ):
        self.repository = repository or OracleRepository()
        self.validator = validator or PaymentValidator(self.repository, settings)
        self.settings = settings or get_settings()

    def migrate(self, file_bytes: bytes) -> tuple[ValidationReport, MigrationResult | None]:
        validation_report = self.validator.validate(file_bytes)
        if not validation_report.is_valid:
            return validation_report, None

        sheets_data = read_payment_workbook(file_bytes, self.settings)
        processed_funds = 0
        inserted_payments = 0
        failed_funds: list[dict[str, str]] = []

        with self.repository.connect() as connection:
            if not self.repository.verify_sequence_exists(connection):
                raise RuntimeError("Sequence FUND_INSTALLMENT_PAYS_TB_SEQ was not found")

            neg_key_counter = self.repository.get_min_cust_acc_pays_key(connection)

            for sheet_name, payments in sheets_data.items():
                if is_excluded_fund_file_no(sheet_name):
                    continue

                try:
                    inserted_count, neg_key_counter = self._migrate_fund(
                        connection,
                        sheet_name,
                        payments,
                        neg_key_counter,
                    )
                    connection.commit()
                    processed_funds += 1
                    inserted_payments += inserted_count
                except Exception as error:
                    connection.rollback()
                    failed_funds.append(
                        {
                            "sheet_name": sheet_name,
                            "error": str(error),
                        }
                    )

        status = "completed" if not failed_funds else "completed_with_errors"
        migration_result = MigrationResult(
            status=status,
            processed_funds=processed_funds,
            inserted_payments=inserted_payments,
            failed_funds=failed_funds,
        )

        return validation_report, migration_result

    def _migrate_fund(
        self,
        connection,
        sheet_name: str,
        payments: list,
        neg_key_counter: int,
    ) -> tuple[int, int]:
        fund_id = self.repository.get_fund_id_by_file_no(connection, sheet_name)
        if fund_id is None:
            raise ValueError(f"Fund not found for sheet {sheet_name}")

        installments = self.repository.get_installments_by_fund_id(connection, fund_id)
        self.repository.delete_payments_by_fund_id(connection, fund_id)
        self.repository.delete_cust_acc_pays_by_fund_id(connection, fund_id)
        self.repository.reset_installment_paid_fields(connection, fund_id)

        early_flags: dict[int, bool] = defaultdict(bool)

        for payment in payments:
            installment = installments.get(payment.installment_id)
            if installment is None:
                raise ValueError(
                    f"Installment {payment.installment_id} not found for fund {sheet_name}"
                )

            if payment.payed_on is None:
                raise ValueError(
                    f"Invalid payment date at row {payment.row_number} in sheet {sheet_name}"
                )

            cust_payed_id: int | None = None
            if payment.is_early_payment:
                neg_key_counter -= 1
                cust_payed_id = neg_key_counter
                self.repository.insert_cust_acc_pays(connection, fund_id, cust_payed_id)

            self.repository.insert_payment(
                connection,
                fund_id,
                payment,
                installment,
                cust_payed_id=cust_payed_id,
                cust_payed_dts_id=0 if cust_payed_id is not None else None,
            )

            if payment.is_early_payment:
                early_flags[payment.installment_id] = True

        for installment_id in {payment.installment_id for payment in payments}:
            self.repository.update_installment_aggregates(
                connection,
                fund_id,
                installment_id,
                early_flags[installment_id],
            )

        return len(payments), neg_key_counter
