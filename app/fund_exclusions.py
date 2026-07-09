from app.repositories.oracle_repo import _normalize_fund_file_no

EXCLUDED_FUND_FILE_NOS = frozenset(
    {
        "IFH-10-08122025",
        "IFH-09-05112025",
        "IFH-08-08092025",
    }
)

_NORMALIZED_EXCLUDED = frozenset(
    _normalize_fund_file_no(fund_file_no) for fund_file_no in EXCLUDED_FUND_FILE_NOS
)


def is_excluded_fund_file_no(fund_file_no: str) -> bool:
    return _normalize_fund_file_no(fund_file_no) in _NORMALIZED_EXCLUDED
