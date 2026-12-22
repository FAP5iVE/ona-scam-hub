BEGIN READ ONLY;

SELECT CASE WHEN count(*) > 0 AND min(version) = 1 AND max(version) = count(*)
    THEN 'PASS: migration history starts at one and has no gap'
    ELSE 'FAIL: missing migration in the ledger' END
FROM public.schema_migrations;

SELECT CASE WHEN left(filename, 4) = lpad(version::text, 3, '0') || '_'
    THEN 'PASS: migration filename matches version '
    ELSE 'FAIL: unexpected filename for version ' END || version
FROM public.schema_migrations
ORDER BY version;

ROLLBACK;
