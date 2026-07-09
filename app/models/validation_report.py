from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class ValidationSummary(BaseModel):
    total_sheets: int = 0
    processed_sheets: int = 0
    total_payment_rows: int = 0
    missing_funds: int = 0
    skipped_funds: int = 0
    installment_issues: int = 0
    date_issues: int = 0
    overpayment_issues: int = 0


class MissingFundIssue(BaseModel):
    sheet_name: str
    excel_location: str = Field(description="Sheet tab name in Excel workbook")


class InstallmentIssue(BaseModel):
    sheet_name: str
    row_number: int
    installment_id: int
    reason: str


class DateIssue(BaseModel):
    sheet_name: str
    row_number: int
    raw_value: str
    reason: str


class OverpaymentIssue(BaseModel):
    fund_file_no: str
    installment_id: int
    issue_type: str
    issue_type_label: str
    paid_amount: Decimal
    scheduled_amount: Decimal
    excess_amount: Decimal
    description: str


class OverpaymentIssuesReport(BaseModel):
    is_valid: bool
    total_issues: int
    issues: list[OverpaymentIssue] = Field(default_factory=list)


class ValidationReport(BaseModel):
    is_valid: bool
    summary: ValidationSummary
    missing_funds: list[MissingFundIssue] = Field(default_factory=list)
    skipped_funds: list[MissingFundIssue] = Field(default_factory=list)
    installment_issues: list[InstallmentIssue] = Field(default_factory=list)
    date_issues: list[DateIssue] = Field(default_factory=list)
    overpayment_issues: list[OverpaymentIssue] = Field(default_factory=list)


class MigrationResult(BaseModel):
    status: str
    processed_funds: int
    inserted_payments: int
    failed_funds: list[dict[str, str]] = Field(default_factory=list)
