import csv
from datetime import datetime
from pathlib import Path

import oracledb

from app.config import get_settings


FUND_SUMMARY_QUERY = """
    SELECT f.FUND_FILE_NO,
           COUNT(p.PAY_ID) AS payment_count,
           NVL(SUM(p.PAYED_PRINCIPLE_VALUE), 0) AS total_principle,
           NVL(SUM(p.PAYED_PROFIT_VALUE), 0) AS total_profit,
           NVL(SUM(p.PAYED_INSURANCE_VALUE), 0) AS total_insurance
    FROM FUND_INSTALLMENT_PAYS_TB p
    JOIN FUNDS_TB f ON f.FUND_ID = p.FUND_ID
    WHERE p.CANCELED_ON IS NULL
    GROUP BY f.FUND_FILE_NO
    ORDER BY f.FUND_FILE_NO
"""

EARLY_PAYMENT_COUNT_QUERY = """
    SELECT COUNT(*)
    FROM FUND_INSTALLMENTS_TB
    WHERE IS_INSTALLMENT_PAID_EARLY = 1
"""


def main() -> None:
    settings = get_settings()
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fund_summary_path = reports_dir / f"fund_payment_summary_{timestamp}.csv"
    early_count_path = reports_dir / f"early_payment_count_{timestamp}.txt"

    with oracledb.connect(
        user=settings.oracle_user,
        password=settings.oracle_password,
        dsn=settings.oracle_dsn,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(FUND_SUMMARY_QUERY)
            rows = cursor.fetchall()

            with fund_summary_path.open("w", newline="", encoding="utf-8-sig") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(
                    [
                        "fund_file_no",
                        "payment_count",
                        "total_principle",
                        "total_profit",
                        "total_insurance",
                    ]
                )
                writer.writerows(rows)

            cursor.execute(EARLY_PAYMENT_COUNT_QUERY)
            early_count = cursor.fetchone()[0]

    early_count_path.write_text(
        f"early_payment_count={early_count}\n",
        encoding="utf-8",
    )

    print(f"Fund summary report: {fund_summary_path}")
    print(f"Early payment count report: {early_count_path}")


if __name__ == "__main__":
    main()
