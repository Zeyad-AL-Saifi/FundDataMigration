-- =============================================================================
-- عينة تحقق من ترحيل البنك والعمل
-- شغّل كل استعلام لوحده (F9)
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1) عينة بنوك (10 عملاء)
-- -----------------------------------------------------------------------------
SELECT
    TO_CHAR(c.ID_NUMBER)                                       AS رقم_الهوية,
    TO_CHAR(p.PROFILE_NAME_NA)                                 AS الاسم,
    TO_CHAR(c.BANK)                                            AS المصدر_البنك,
    TO_CHAR(c.IBAN_ACCOUNT_NUMBER)                             AS المصدر_الحساب,
    b.BANK_ID                                                  AS DB_BANK_ID,
    TO_CHAR(b.BANK_ACCOUNT_NO)                                 AS DB_الحساب,
    CASE
        WHEN b.PROFILE_ID IS NULL THEN 'غير مرحل'
        WHEN b.BANK_ID != TO_NUMBER(SUBSTR(TRIM(c.BANK), 1, INSTR(c.BANK, ':') - 1))
            THEN 'BANK_ID مختلف'
        WHEN TO_CHAR(b.BANK_ACCOUNT_NO) != TO_CHAR(c.IBAN_ACCOUNT_NUMBER)
            THEN 'الحساب مختلف'
        ELSE 'مطابق'
    END                                                        AS النتيجة
FROM (
    SELECT * FROM (
        SELECT *
        FROM RHODES_BANKING.CUSTOMER_MIGRATION_TEMP_TB_V2
        WHERE IBAN_ACCOUNT_NUMBER IS NOT NULL
          AND BANK IS NOT NULL
          AND INSTR(BANK, ':') > 0
        ORDER BY DBMS_RANDOM.VALUE
    )
    WHERE ROWNUM <= 10
) c
JOIN RHODES_BANKING.PROFILES_TB p
  ON TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
LEFT JOIN RHODES_BANKING.PROFILE_BANK_INFORMATION_TB b
  ON b.PROFILE_ID = p.PROFILE_ID
ORDER BY النتيجة, رقم_الهوية;


-- -----------------------------------------------------------------------------
-- 2) عينة عمل — فقط اللي عندهم JOB_ID مرحّل (للتحقق من الثوابت)
-- -----------------------------------------------------------------------------
SELECT
    TO_CHAR(p.ID_NUM)                           AS رقم_الهوية,
    TO_CHAR(p.PROFILE_NAME_NA)                  AS الاسم,
    TO_CHAR(c.JOBID)                            AS المصدر_JOBID,
    w.JOB_ID                                    AS DB_JOB_ID,
    TO_CHAR(cc.CONSTANT_DESC)                   AS وصف_المهنة_من_الثوابت,
    TO_CHAR(c.BUSINESS_DESCRIPTION_INSTITUTION) AS المصدر_جهة_العمل,
    TO_CHAR(w.WORK_PLACE)                       AS DB_جهة_العمل,
    CASE
        WHEN cc.CONSTANT_ID IS NULL THEN 'JOB_ID مرحل لكن الثابت غير موجود'
        WHEN c.JOBID IS NOT NULL
         AND REGEXP_LIKE(TO_CHAR(TRIM(c.JOBID)), '^\d+(\.\d+)?$')
         AND w.JOB_ID != TRUNC(TO_NUMBER(TO_CHAR(TRIM(c.JOBID))))
            THEN 'JOB_ID مختلف عن المصدر'
        WHEN NVL(TO_CHAR(w.WORK_PLACE), 'X') != NVL(
                TO_CHAR(COALESCE(
                    NULLIF(TRIM(c.BUSINESS_DESCRIPTION_INSTITUTION), TO_NCHAR('')),
                    TO_NCHAR('غير محدد')
                )), 'X')
            THEN 'جهة العمل مختلفة'
        ELSE 'مطابق'
    END                                         AS النتيجة
FROM (
    SELECT *
    FROM (
        SELECT *
        FROM RHODES_BANKING.PROFILE_WORKS_TB
        WHERE JOB_ID IS NOT NULL
        ORDER BY DBMS_RANDOM.VALUE
    )
    WHERE ROWNUM <= 15
) w
JOIN RHODES_BANKING.PROFILES_TB p
  ON p.PROFILE_ID = w.PROFILE_ID
LEFT JOIN RHODES_BANKING.CUSTOMER_MIGRATION_TEMP_TB_V2 c
  ON TRIM(c.ID_NUMBER) = TRIM(p.ID_NUM)
 AND UPPER(TO_CHAR(c.BORROWER)) = 'TRUE'
LEFT JOIN RHODES_BANKING.C_CONSTANTS_TB cc
  ON cc.CONSTANT_MAIN_ID = 15
 AND cc.CONSTANT_ID = w.JOB_ID
ORDER BY النتيجة, رقم_الهوية;
