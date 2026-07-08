from collections import defaultdict
from decimal import Decimal

from app.config import Settings, get_settings
from app.models.payment_row import PaymentRow
from app.models.validation_report import (
    DateIssue,
    InstallmentIssue,
    MissingFundIssue,
    OverpaymentIssue,
    ValidationReport,
    ValidationSummary,
)
from app.repositories.oracle_repo import InstallmentRecord, OracleRepository
from app.services.excel_reader import read_payment_workbook


class PaymentValidator:
    def __init__(
        self,
        repository: OracleRepository | None = None,
        settings: Settings | None = None,
    ):
        self.repository = repository or OracleRepository()
        self.settings = settings or get_settings()

    def validate(self, file_bytes: bytes) -> ValidationReport:
        sheets_data = read_payment_workbook(file_bytes, self.settings)
        sheet_names = list(sheets_data.keys())

        missing_funds: list[MissingFundIssue] = []
        installment_issues: list[InstallmentIssue] = []
        date_issues: list[DateIssue] = []
        overpayment_issues: list[OverpaymentIssue] = []

        with self.repository.connect() as connection:
            existing_funds = self.repository.get_existing_fund_file_numbers(
                connection,
                sheet_names,
            )

            fund_installments_cache: dict[str, dict[int, InstallmentRecord]] = {}

            for sheet_name, payments in sheets_data.items():
                if sheet_name not in existing_funds:
                    missing_funds.append(
                        MissingFundIssue(
                            sheet_name=sheet_name,
                            excel_location=sheet_name,
                        )
                    )
                    continue

                fund_id = self.repository.get_fund_id_by_file_no(connection, sheet_name)
                if fund_id is None:
                    missing_funds.append(
                        MissingFundIssue(
                            sheet_name=sheet_name,
                            excel_location=sheet_name,
                        )
                    )
                    continue

                installments = self.repository.get_installments_by_fund_id(connection, fund_id)
                fund_installments_cache[sheet_name] = installments

                row_issues = self._validate_sheet_rows(
                    sheet_name=sheet_name,
                    payments=payments,
                    installments=installments,
                )
                installment_issues.extend(row_issues["installment_issues"])
                date_issues.extend(row_issues["date_issues"])

                overpayment_issues.extend(
                    self._validate_overpayments(
                        sheet_name=sheet_name,
                        payments=payments,
                        installments=installments,
                    )
                )

        total_payment_rows = sum(len(rows) for rows in sheets_data.values())
        summary = ValidationSummary(
            total_sheets=len(sheet_names),
            processed_sheets=len(sheet_names) - len(missing_funds),
            total_payment_rows=total_payment_rows,
            missing_funds=len(missing_funds),
            installment_issues=len(installment_issues),
            date_issues=len(date_issues),
            overpayment_issues=len(overpayment_issues),
        )

        is_valid = (
            summary.missing_funds == 0
            and summary.installment_issues == 0
            and summary.date_issues == 0
            and summary.overpayment_issues == 0
        )

        return ValidationReport(
            is_valid=is_valid,
            summary=summary,
            missing_funds=missing_funds,
            installment_issues=installment_issues,
            date_issues=date_issues,
            overpayment_issues=overpayment_issues,
        )

    def _validate_sheet_rows(
        self,
        sheet_name: str,
        payments: list[PaymentRow],
        installments: dict[int, InstallmentRecord],
    ) -> dict[str, list]:
        installment_issues: list[InstallmentIssue] = []
        date_issues: list[DateIssue] = []

        for payment in payments:
            if payment.installment_id not in installments:
                installment_issues.append(
                    InstallmentIssue(
                        sheet_name=sheet_name,
                        row_number=payment.row_number,
                        installment_id=payment.installment_id,
                        reason="Installment not found in FUND_INSTALLMENTS_TB",
                    )
                )

            if payment.payed_on is None:
                date_issues.append(
                    DateIssue(
                        sheet_name=sheet_name,
                        row_number=payment.row_number,
                        raw_value=str(payment.payed_on_raw),
                        reason="Unable to parse payment date",
                    )
                )
                continue

            if payment.payed_on > self.settings.max_payment_date:
                date_issues.append(
                    DateIssue(
                        sheet_name=sheet_name,
                        row_number=payment.row_number,
                        raw_value=str(payment.payed_on_raw),
                        reason=(
                            f"Payment date exceeds max allowed date "
                            f"{self.settings.max_payment_date.isoformat()}"
                        ),
                    )
                )

        return {
            "installment_issues": installment_issues,
            "date_issues": date_issues,
        }

    def _validate_overpayments(
        self,
        sheet_name: str,
        payments: list[PaymentRow],
        installments: dict[int, InstallmentRecord],
    ) -> list[OverpaymentIssue]:
        totals: dict[int, dict[str, Decimal]] = defaultdict(
            lambda: {
                "total": Decimal("0"),
                "principle": Decimal("0"),
                "profit": Decimal("0"),
                "insurance": Decimal("0"),
            }
        )

        for payment in payments:
            installment = installments.get(payment.installment_id)
            if installment is None:
                continue

            totals[payment.installment_id]["total"] += payment.total_paid_value
            totals[payment.installment_id]["principle"] += payment.payed_principle_value
            totals[payment.installment_id]["profit"] += payment.payed_profit_value
            totals[payment.installment_id]["insurance"] += payment.payed_insurance_value

        issues: list[OverpaymentIssue] = []
        comparisons = [
            ("total", "installment_value"),
            ("principle", "inst_principle_value"),
            ("profit", "inst_profit_value"),
            ("insurance", "inst_insurance_value"),
        ]
        issue_type_labels = {
            "total": "الإجمالي",
            "principle": "رأس المال",
            "profit": "الربح",
            "insurance": "التأمين",
        }

        for installment_id, paid_values in totals.items():
            installment = installments[installment_id]
            component_total = (
                paid_values["principle"] + paid_values["profit"] + paid_values["insurance"]
            )
            if paid_values["total"] == 0 and component_total > 0:
                paid_values["total"] = component_total

            for paid_field, scheduled_field in comparisons:
                paid_amount = paid_values[paid_field]
                scheduled_amount = getattr(installment, scheduled_field)

                if paid_amount > scheduled_amount:
                    label = issue_type_labels[paid_field]
                    excess_amount = paid_amount - scheduled_amount
                    issues.append(
                        OverpaymentIssue(
                            fund_file_no=sheet_name,
                            installment_id=installment_id,
                            issue_type=paid_field,
                            issue_type_label=label,
                            paid_amount=paid_amount,
                            scheduled_amount=scheduled_amount,
                            excess_amount=excess_amount,
                            description=(
                                f"المبلغ المسدد لـ {label} ({paid_amount}) "
                                f"أكبر من المبلغ المجدول ({scheduled_amount})"
                            ),
                        )
                    )

        return issues
