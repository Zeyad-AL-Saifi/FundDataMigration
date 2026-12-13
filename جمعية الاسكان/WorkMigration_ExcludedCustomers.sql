-- =============================================================================
-- تقرير: عملاء لم تُرحَّل بيانات عملهم / أو ترحّلوا بدون مهنة (للتصدير إلى Excel)
-- =============================================================================

SELECT
    TO_CHAR(c.ID_NUMBER)                          AS رقم_الهوية,
    TO_CHAR(c.NAME)                               AS الاسم,
    CASE
        WHEN c.ID_NUMBER IS NULL
            THEN 'رقم الهوية فارغ'
        WHEN UPPER(TO_CHAR(c.BORROWER)) != 'TRUE'
            THEN 'ليس مقترض (BORROWER != TRUE) — غير مشمول بالترحيل'
        WHEN NOT EXISTS (
            SELECT 1 FROM RHODES_BANKING.PROFILES_TB p
            WHERE TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
        )
            THEN 'العميل غير موجود في PROFILES_TB'
        WHEN c.JOBID IS NULL
          OR TRIM(TO_CHAR(c.JOBID)) = ''
            THEN 'ترحّل بدون مهنة — JOBID فارغ في المصدر'
        WHEN NOT REGEXP_LIKE(TO_CHAR(TRIM(c.JOBID)), '^\d+(\.\d+)?$')
            THEN 'ترحّل بدون مهنة — JOBID غير رقمي'
        ELSE 'سبب غير معروف'
    END                                           AS سبب_الاستبعاد,
    TO_CHAR(c.JOBID)                              AS JOBID_المصدر,
    TO_CHAR(c.BUSINESS_DESCRIPTION_INSTITUTION)   AS جهة_العمل,
    TO_CHAR(c.BORROWER)                           AS مقترض
FROM RHODES_BANKING.CUSTOMER_MIGRATION_TEMP_TB_V2 c
WHERE
    -- مقترض لكن ما اترحّل أصلاً
    (
        UPPER(TO_CHAR(c.BORROWER)) = 'TRUE'
        AND (
            c.ID_NUMBER IS NULL
            OR NOT EXISTS (
                SELECT 1 FROM RHODES_BANKING.PROFILES_TB p
                WHERE TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
            )
        )
    )
    OR
    -- مقترح اترحّل بس بدون مهنة صالحة
    (
        UPPER(TO_CHAR(c.BORROWER)) = 'TRUE'
        AND c.ID_NUMBER IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM RHODES_BANKING.PROFILES_TB p
            WHERE TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
        )
        AND (
            c.JOBID IS NULL
            OR TRIM(TO_CHAR(c.JOBID)) = ''
            OR NOT REGEXP_LIKE(TO_CHAR(TRIM(c.JOBID)), '^\d+(\.\d+)?$')
        )
    )
ORDER BY سبب_الاستبعاد, رقم_الهوية;
