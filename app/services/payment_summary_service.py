from app.repositories.oracle_repo import OracleRepository


class PaymentSummaryService:
    def __init__(self, repository: OracleRepository | None = None):
        self.repository = repository or OracleRepository()

    def get_all_summaries(self):
        with self.repository.connect() as connection:
            return self.repository.get_fund_payment_summaries(connection)
