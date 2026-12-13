-- =============================================================================
-- ترحيل معلومات العمل
-- المصدر : CUSTOMER_MIGRATION_TEMP_TB_V2
-- الهدف  : PROFILE_WORKS_TB
-- الشرط  : BORROWER = TRUE + موجود في PROFILES_TB
--
-- JOB_ID: نفس أكواد C_CONSTANTS_TB (CONSTANT_MAIN_ID = 15)
--         مثال: المصدر 003 → JOB_ID = 3
-- =============================================================================

INSERT INTO RHODES_BANKING.PROFILE_WORKS_TB (
    WORK_ID,
    PROFILE_ID,
    WORK_NATURE_ID,
    JOB_ID,
    WORK_PLACE,
    SALARY,
    CURR_ID,
    SALARY_PERIOD_ID,
    WORKING_YEARS,
    COUNTRY_ID,
    TEL,
    BANK_SALARY_FLAG,
    BANK_LOAN_FLAG,
    CREATED_ON,
    CREATED_BY
)
SELECT
    PROFILE_WORKS_SEQ.NEXTVAL,
    p.PROFILE_ID,
    NULL,
    -- JOB_ID = رقم المصدر مباشرة إذا موجود في الثوابت
    CASE
        WHEN REGEXP_LIKE(TO_CHAR(TRIM(c.JOBID)), '^\d+(\.\d+)?$')
         AND EXISTS (
             SELECT 1
             FROM RHODES_BANKING.C_CONSTANTS_TB cc
             WHERE cc.CONSTANT_MAIN_ID = 15
               AND cc.CONSTANT_ID = TRUNC(TO_NUMBER(TO_CHAR(TRIM(c.JOBID))))
         )
        THEN TRUNC(TO_NUMBER(TO_CHAR(TRIM(c.JOBID))))
        ELSE NULL
    END,
    COALESCE(
        NULLIF(TRIM(c.BUSINESS_DESCRIPTION_INSTITUTION), TO_NCHAR('')),
        TO_NCHAR('غير محدد')
    ),
    NULL,
    NULL,
    NULL,
    CASE
        WHEN REGEXP_LIKE(TO_CHAR(c.EXPERIENCE_YEARS), '^\d+(\.\d+)?$')
        THEN TO_NUMBER(TO_CHAR(c.EXPERIENCE_YEARS))
        ELSE NULL
    END,
    1,
    SUBSTR(TO_CHAR(c.WORK_PHONE), 1, 30),
    0,
    0,
    SYSDATE,
    0
FROM RHODES_BANKING.CUSTOMER_MIGRATION_TEMP_TB_V2 c
JOIN RHODES_BANKING.PROFILES_TB p
  ON TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
WHERE c.ID_NUMBER IS NOT NULL
  AND UPPER(TO_CHAR(c.BORROWER)) = 'TRUE';

COMMIT;
