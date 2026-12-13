-- =============================================================================
-- تقرير: عملاء لم تُرحَّل بيانات بنكهم (للتصدير إلى Excel)
-- =============================================================================

SELECT
    TO_CHAR(c.ID_NUMBER)               AS رقم_الهوية,
    TO_CHAR(c.NAME)                    AS الاسم,
    CASE
        WHEN c.ID_NUMBER IS NULL
            THEN 'رقم الهوية فارغ'
        WHEN NOT EXISTS (
            SELECT 1 FROM RHODES_BANKING.PROFILES_TB p
            WHERE TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
        )
            THEN 'العميل غير موجود في PROFILES_TB'
        WHEN c.IBAN_ACCOUNT_NUMBER IS NULL
          OR TRIM(TO_CHAR(c.IBAN_ACCOUNT_NUMBER)) = ''
            THEN 'رقم الحساب / IBAN فارغ'
        WHEN c.BANK IS NULL
          OR TRIM(TO_CHAR(c.BANK)) = ''
            THEN 'بيانات البنك فارغة'
        WHEN INSTR(c.BANK, ':') = 0
            THEN 'صيغة البنك غير صحيحة (لا يوجد :)'
        WHEN NOT REGEXP_LIKE(TO_CHAR(SUBSTR(TRIM(c.BANK), 1, INSTR(c.BANK, ':') - 1)), '^\d+$')
            THEN 'رقم البنك غير صالح'
        WHEN NOT REGEXP_LIKE(TO_CHAR(SUBSTR(TRIM(c.BANK), INSTR(c.BANK, ':') + 1)), '^\d+$')
            THEN 'رقم الفرع غير صالح'
        ELSE 'سبب غير معروف'
    END                                AS سبب_الاستبعاد,
    TO_CHAR(c.IBAN_ACCOUNT_NUMBER)     AS رقم_الحساب,
    TO_CHAR(c.BANK)                    AS بيانات_البنك
FROM RHODES_BANKING.CUSTOMER_MIGRATION_TEMP_TB_V2 c
WHERE c.ID_NUMBER IS NULL
   OR NOT EXISTS (
        SELECT 1 FROM RHODES_BANKING.PROFILES_TB p
        WHERE TRIM(p.ID_NUM) = TRIM(c.ID_NUMBER)
      )
   OR c.IBAN_ACCOUNT_NUMBER IS NULL
   OR TRIM(TO_CHAR(c.IBAN_ACCOUNT_NUMBER)) = ''
   OR c.BANK IS NULL
   OR TRIM(TO_CHAR(c.BANK)) = ''
   OR INSTR(c.BANK, ':') = 0
   OR NOT REGEXP_LIKE(TO_CHAR(SUBSTR(TRIM(c.BANK), 1, INSTR(c.BANK, ':') - 1)), '^\d+$')
   OR NOT REGEXP_LIKE(TO_CHAR(SUBSTR(TRIM(c.BANK), INSTR(c.BANK, ':') + 1)), '^\d+$')
ORDER BY سبب_الاستبعاد, رقم_الهوية;
