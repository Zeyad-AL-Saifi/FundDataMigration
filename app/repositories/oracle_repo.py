from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import oracledb

from app.config import Settings, get_settings
from app.models.fund_payment_summary import FundPaymentSummary
from app.models.installment_row import InstallmentRow


def _normalize_fund_file_no(fund_file_no: str) -> str:
    return fund_file_no.replace("/", "-")


_NORMALIZED_FUND_FILE_NO_SQL = "REPLACE(FUND_FILE_NO, '/', '-')"


@dataclass
class InstallmentRecord:
    installment_id: int
    installment_date: date
    installment_value: Decimal
    inst_principle_value: Decimal
    inst_profit_value: Decimal
    inst_insurance_value: Decimal


class OracleRepository:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def connect(self) -> oracledb.Connection:
        if not self.settings.oracle_user or not self.settings.oracle_dsn:
            raise RuntimeError("Oracle connection is not configured")

        return oracledb.connect(
            user=self.settings.oracle_user,
            password=self.settings.oracle_password,
            dsn=self.settings.oracle_dsn,
        )

    def verify_sequence_exists(self, connection: oracledb.Connection) -> bool:
        query = """
            SELECT COUNT(*)
            FROM USER_SEQUENCES
            WHERE SEQUENCE_NAME = 'FUND_INSTALLMENT_PAYS_TB_SEQ'
        """
        with connection.cursor() as cursor:
            cursor.execute(query)
            count = cursor.fetchone()[0]
            return count > 0

    def get_fund_id_by_file_no(
        self,
        connection: oracledb.Connection,
        fund_file_no: str,
    ) -> int | None:
        query = f"""
            SELECT FUND_ID
            FROM FUNDS_TB
            WHERE {_NORMALIZED_FUND_FILE_NO_SQL} = :normalized_fund_file_no
        """
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                normalized_fund_file_no=_normalize_fund_file_no(fund_file_no),
            )
            row = cursor.fetchone()
            return int(row[0]) if row else None

    def get_existing_fund_file_numbers(
        self,
        connection: oracledb.Connection,
        fund_file_numbers: list[str],
    ) -> set[str]:
        if not fund_file_numbers:
            return set()

        normalized_to_sheet = {
            _normalize_fund_file_no(sheet_name): sheet_name
            for sheet_name in fund_file_numbers
        }
        normalized_values = list(normalized_to_sheet.keys())
        found_sheets: set[str] = set()
        chunk_size = 900

        for index in range(0, len(normalized_values), chunk_size):
            chunk = normalized_values[index : index + chunk_size]
            placeholders = ", ".join(f":f{i}" for i in range(len(chunk)))
            query = f"""
                SELECT {_NORMALIZED_FUND_FILE_NO_SQL}
                FROM FUNDS_TB
                WHERE {_NORMALIZED_FUND_FILE_NO_SQL} IN ({placeholders})
            """
            params = {f"f{i}": value for i, value in enumerate(chunk)}

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                for row in cursor.fetchall():
                    sheet_name = normalized_to_sheet.get(str(row[0]))
                    if sheet_name is not None:
                        found_sheets.add(sheet_name)

        return found_sheets

    def get_fund_payment_summaries(
        self,
        connection: oracledb.Connection,
        fund_file_numbers: list[str] | None = None,
    ) -> list[FundPaymentSummary]:
        params: dict[str, str] = {}
        where_clause = ""

        if fund_file_numbers:
            normalized_values = [_normalize_fund_file_no(value) for value in fund_file_numbers]
            placeholders = ", ".join(f":f{i}" for i in range(len(normalized_values)))
            where_clause = f"WHERE {_NORMALIZED_FUND_FILE_NO_SQL} IN ({placeholders})"
            params = {f"f{i}": value for i, value in enumerate(normalized_values)}

        query = f"""
            SELECT f.FUND_ID,
                   f.FUND_FILE_NO,
                   COUNT(p.PAY_ID) AS payment_count,
                   NVL(
                       SUM(
                           p.PAYED_PRINCIPLE_VALUE
                           + p.PAYED_PROFIT_VALUE
                           + p.PAYED_INSURANCE_VALUE
                       ),
                       0
                   ) AS total_paid_amount,
                   NVL(SUM(p.PAYED_PRINCIPLE_VALUE), 0) AS total_principle_paid,
                   NVL(SUM(p.PAYED_PROFIT_VALUE), 0) AS total_profit_paid,
                   MAX(p.PAYED_ON) AS last_payment_date
            FROM FUNDS_TB f
            LEFT JOIN FUND_INSTALLMENT_PAYS_TB p
                ON p.FUND_ID = f.FUND_ID
               AND p.CANCELED_ON IS NULL
            {where_clause}
            GROUP BY f.FUND_ID, f.FUND_FILE_NO
            ORDER BY f.FUND_FILE_NO
        """

        summaries: list[FundPaymentSummary] = []
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            for row in cursor.fetchall():
                summaries.append(
                    FundPaymentSummary(
                        fund_id=int(row[0]),
                        fund_file_no=str(row[1]),
                        payment_count=int(row[2]),
                        total_paid_amount=Decimal(str(row[3])),
                        total_principle_paid=Decimal(str(row[4])),
                        total_profit_paid=Decimal(str(row[5])),
                        last_payment_date=row[6],
                    )
                )

        return summaries

    def get_installments_by_fund_id(
        self,
        connection: oracledb.Connection,
        fund_id: int,
    ) -> dict[int, InstallmentRecord]:
        query = """
            SELECT INSTALLMENT_ID,
                   INSTALLMENT_DATE,
                   INSTALLMENT_VALUE,
                   INST_PRINCIPLE_VALUE,
                   INST_PROFIT_VALUE,
                   INST_INSURANCE_VALUE
            FROM FUND_INSTALLMENTS_TB
            WHERE FUND_ID = :fund_id
        """
        installments: dict[int, InstallmentRecord] = {}

        with connection.cursor() as cursor:
            cursor.execute(query, fund_id=fund_id)
            for row in cursor.fetchall():
                installments[int(row[0])] = InstallmentRecord(
                    installment_id=int(row[0]),
                    installment_date=row[1],
                    installment_value=Decimal(str(row[2])),
                    inst_principle_value=Decimal(str(row[3])),
                    inst_profit_value=Decimal(str(row[4])),
                    inst_insurance_value=Decimal(str(row[5])),
                )

        return installments

    def delete_payments_by_fund_id(self, connection: oracledb.Connection, fund_id: int) -> None:
        query = """
            DELETE FROM FUND_INSTALLMENT_PAYS_TB
            WHERE FUND_ID = :fund_id
        """
        with connection.cursor() as cursor:
            cursor.execute(query, fund_id=fund_id)

    def delete_cust_acc_pays_by_fund_id(
        self,
        connection: oracledb.Connection,
        fund_id: int,
    ) -> None:
        query = """
            DELETE FROM CUST_ACC_PAYS_TB
            WHERE FUND_ID = :fund_id
        """
        with connection.cursor() as cursor:
            cursor.execute(query, fund_id=fund_id)

    def get_min_cust_acc_pays_key(self, connection: oracledb.Connection) -> int:
        query = """
            SELECT NVL(MIN(PAYED_KEY_ID), 0)
            FROM CUST_ACC_PAYS_TB
        """
        with connection.cursor() as cursor:
            cursor.execute(query)
            row = cursor.fetchone()
            return int(row[0])

    def delete_installments_by_fund_id(
        self,
        connection: oracledb.Connection,
        fund_id: int,
    ) -> None:
        query = """
            DELETE FROM FUND_INSTALLMENTS_TB
            WHERE FUND_ID = :fund_id
        """
        with connection.cursor() as cursor:
            cursor.execute(query, fund_id=fund_id)

    def insert_installment(
        self,
        connection: oracledb.Connection,
        fund_id: int,
        installment_row: InstallmentRow,
    ) -> None:
        query = """
            INSERT INTO FUND_INSTALLMENTS_TB (
                FUND_ID,
                INSTALLMENT_ID,
                INSTALLMENT_PERIOD_TYPE_ID,
                INSTALLMENT_DATE,
                INSTALLMENT_VALUE,
                INST_PRINCIPLE_VALUE,
                INST_PROFIT_VALUE,
                INST_INSURANCE_VALUE,
                CURR_ID,
                PAYED_PRINCIPLE_VALUE,
                PAYED_PROFIT_VALUE,
                PAYED_INSURANCE_VALUE,
                PAYED_ON,
                PAYED_BY,
                RESCHEDULE_COUNT,
                CREATED_ON,
                CREATED_BY,
                UPDATED_ON,
                UPDATED_BY,
                ORIGINAL_INSTALLMENT_DATE,
                IS_INSTALLMENT_PAID_EARLY,
                PENALTY_NOT_PAID,
                PENALTY_PAID,
                PROFIT_PER,
                PENALTY_LAST_CALC_DT
            ) VALUES (
                :fund_id,
                :installment_id,
                1,
                :installment_date,
                :installment_value,
                :inst_principle_value,
                :inst_profit_value,
                :inst_insurance_value,
                2,
                0,
                0,
                0,
                NULL,
                NULL,
                0,
                SYSDATE,
                0,
                NULL,
                NULL,
                :original_installment_date,
                0,
                NULL,
                NULL,
                NULL,
                NULL
            )
        """
        params = {
            "fund_id": fund_id,
            "installment_id": installment_row.installment_id,
            "installment_date": installment_row.installment_date,
            "installment_value": installment_row.installment_value,
            "inst_principle_value": installment_row.inst_principle_value,
            "inst_profit_value": installment_row.inst_profit_value,
            "inst_insurance_value": installment_row.inst_insurance_value,
            "original_installment_date": installment_row.installment_date,
        }
        with connection.cursor() as cursor:
            cursor.execute(query, params)

    def reset_installment_paid_fields(
        self,
        connection: oracledb.Connection,
        fund_id: int,
    ) -> None:
        query = """
            UPDATE FUND_INSTALLMENTS_TB
            SET PAYED_PRINCIPLE_VALUE = 0,
                PAYED_PROFIT_VALUE = 0,
                PAYED_INSURANCE_VALUE = 0,
                PAYED_ON = NULL,
                IS_INSTALLMENT_PAID_EARLY = 0
            WHERE FUND_ID = :fund_id
        """
        with connection.cursor() as cursor:
            cursor.execute(query, fund_id=fund_id)

    def insert_cust_acc_pays(
        self,
        connection: oracledb.Connection,
        fund_id: int,
        cust_payed_id: int,
    ) -> None:
        query = """
            INSERT INTO CUST_ACC_PAYS_TB (
                PAYED_KEY_ID,
                CUST_PAYED_ID,
                FUND_ID,
                ACC_NUM,
                ACC_SUB_NUM,
                LEDGER_ID,
                CURR_ID,
                BRANCH_ID,
                CURR_PRICE,
                DUE_INSTALLMENT_FLAG,
                CREATED_BY,
                CREATED_ON
            ) VALUES (
                :cust_payed_id,
                :cust_payed_id,
                :fund_id,
                0,
                0,
                0,
                2,
                1,
                1,
                4,
                0,
                SYSDATE
            )
        """
        with connection.cursor() as cursor:
            cursor.execute(query, cust_payed_id=cust_payed_id, fund_id=fund_id)

    def insert_payment(
        self,
        connection: oracledb.Connection,
        fund_id: int,
        payment_row,
        installment: InstallmentRecord,
        cust_payed_id: int | None = None,
        cust_payed_dts_id: int | None = None,
    ) -> None:
        params = {
            "fund_id": fund_id,
            "installment_id": payment_row.installment_id,
            "installment_date": installment.installment_date,
            "installment_value": installment.installment_value,
            "inst_principle_value": installment.inst_principle_value,
            "inst_profit_value": installment.inst_profit_value,
            "inst_insurance_value": installment.inst_insurance_value,
            "curr_id": self.settings.curr_id,
            "payed_principle_value": payment_row.payed_principle_value,
            "payed_profit_value": payment_row.payed_profit_value,
            "payed_insurance_value": payment_row.payed_insurance_value,
            "trans_master_no": self.settings.trans_master_no,
            "curr_price": self.settings.curr_price,
            "payed_by": self.settings.payed_by_user_id,
            "payed_on": payment_row.payed_on,
        }

        if cust_payed_id is not None:
            params["cust_payed_id"] = cust_payed_id
            params["cust_payed_dts_id"] = cust_payed_dts_id if cust_payed_dts_id is not None else 0
            query = """
                INSERT INTO FUND_INSTALLMENT_PAYS_TB (
                    PAY_ID,
                    FUND_ID,
                    INSTALLMENT_ID,
                    INSTALLMENT_DATE,
                    INSTALLMENT_VALUE,
                    INST_PRINCIPLE_VALUE,
                    INST_PROFIT_VALUE,
                    INST_INSURANCE_VALUE,
                    CURR_ID,
                    PAYED_PRINCIPLE_VALUE,
                    PAYED_PROFIT_VALUE,
                    PAYED_INSURANCE_VALUE,
                    TRANS_MASTER_NO,
                    CURR_PRICE,
                    PAYED_BY,
                    PAYED_ON,
                    CUST_PAYED_ID,
                    CUST_PAYED_DTS_ID
                ) VALUES (
                    FUND_INSTALLMENT_PAYS_TB_SEQ.NEXTVAL,
                    :fund_id,
                    :installment_id,
                    :installment_date,
                    :installment_value,
                    :inst_principle_value,
                    :inst_profit_value,
                    :inst_insurance_value,
                    :curr_id,
                    :payed_principle_value,
                    :payed_profit_value,
                    :payed_insurance_value,
                    :trans_master_no,
                    :curr_price,
                    :payed_by,
                    :payed_on,
                    :cust_payed_id,
                    :cust_payed_dts_id
                )
            """
        else:
            query = """
                INSERT INTO FUND_INSTALLMENT_PAYS_TB (
                    PAY_ID,
                    FUND_ID,
                    INSTALLMENT_ID,
                    INSTALLMENT_DATE,
                    INSTALLMENT_VALUE,
                    INST_PRINCIPLE_VALUE,
                    INST_PROFIT_VALUE,
                    INST_INSURANCE_VALUE,
                    CURR_ID,
                    PAYED_PRINCIPLE_VALUE,
                    PAYED_PROFIT_VALUE,
                    PAYED_INSURANCE_VALUE,
                    TRANS_MASTER_NO,
                    CURR_PRICE,
                    PAYED_BY,
                    PAYED_ON
                ) VALUES (
                    FUND_INSTALLMENT_PAYS_TB_SEQ.NEXTVAL,
                    :fund_id,
                    :installment_id,
                    :installment_date,
                    :installment_value,
                    :inst_principle_value,
                    :inst_profit_value,
                    :inst_insurance_value,
                    :curr_id,
                    :payed_principle_value,
                    :payed_profit_value,
                    :payed_insurance_value,
                    :trans_master_no,
                    :curr_price,
                    :payed_by,
                    :payed_on
                )
            """

        with connection.cursor() as cursor:
            cursor.execute(query, params)

    def update_installment_aggregates(
        self,
        connection: oracledb.Connection,
        fund_id: int,
        installment_id: int,
        is_early_payment: bool,
    ) -> None:
        query = """
            UPDATE FUND_INSTALLMENTS_TB fi
            SET PAYED_PRINCIPLE_VALUE = (
                    SELECT NVL(SUM(p.PAYED_PRINCIPLE_VALUE), 0)
                    FROM FUND_INSTALLMENT_PAYS_TB p
                    WHERE p.FUND_ID = fi.FUND_ID
                      AND p.INSTALLMENT_ID = fi.INSTALLMENT_ID
                      AND p.CANCELED_ON IS NULL
                ),
                PAYED_PROFIT_VALUE = (
                    SELECT NVL(SUM(p.PAYED_PROFIT_VALUE), 0)
                    FROM FUND_INSTALLMENT_PAYS_TB p
                    WHERE p.FUND_ID = fi.FUND_ID
                      AND p.INSTALLMENT_ID = fi.INSTALLMENT_ID
                      AND p.CANCELED_ON IS NULL
                ),
                PAYED_INSURANCE_VALUE = (
                    SELECT NVL(SUM(p.PAYED_INSURANCE_VALUE), 0)
                    FROM FUND_INSTALLMENT_PAYS_TB p
                    WHERE p.FUND_ID = fi.FUND_ID
                      AND p.INSTALLMENT_ID = fi.INSTALLMENT_ID
                      AND p.CANCELED_ON IS NULL
                ),
                PAYED_ON = (
                    SELECT MAX(p.PAYED_ON)
                    FROM FUND_INSTALLMENT_PAYS_TB p
                    WHERE p.FUND_ID = fi.FUND_ID
                      AND p.INSTALLMENT_ID = fi.INSTALLMENT_ID
                      AND p.CANCELED_ON IS NULL
                ),
                IS_INSTALLMENT_PAID_EARLY = CASE
                    WHEN :is_early_payment = 1 THEN 1
                    ELSE fi.IS_INSTALLMENT_PAID_EARLY
                END
            WHERE fi.FUND_ID = :fund_id
              AND fi.INSTALLMENT_ID = :installment_id
        """
        params = {
            "fund_id": fund_id,
            "installment_id": installment_id,
            "is_early_payment": 1 if is_early_payment else 0,
        }

        with connection.cursor() as cursor:
            cursor.execute(query, params)
