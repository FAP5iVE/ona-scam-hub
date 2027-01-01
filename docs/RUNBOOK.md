# Operations runbook

## Find a failed request

Copy the request ID from the error response or its `X-Request-ID` header. Filter only the backend’s structured JSON records by that ID. The `request_failed` event shows the HTTP status and the contract error code. A matching `unexpected_error` entry indicates an internal failure. Rate-limit events identify the quota category. Retain the ID, time, status and code in the incident report.

```powershell
$onaRequestId = Read-Host "Request ID"
Get-Content .\backend-events.jsonl |
  ForEach-Object { $_ | ConvertFrom-Json } |
  Where-Object { $_.request_id -eq $onaRequestId } |
  Select-Object timestamp, message, http_status, error_code, database, migration_version
```

Export only structured application events to `backend-events.jsonl`. The synthetic console OTP output is a separate stream and must stay out of incident attachments.

## Check who changed a status

For an authorized incident investigation, query the restricted audit log by the decision request ID. The actor ID identifies the staff account and the target type and ID identify the affected record. A missing actor can represent maintenance or a system event. The audit row records the affected record and operation. It does not store the before and after status values.

```sql
\prompt 'Decision request ID: ' request_id
SELECT occurred_at, actor_id, action, target_type, target_id
FROM public.audit_log
WHERE request_id = :'request_id'
ORDER BY occurred_at, id;
```

## Check database reachability

Query `/api/v1/health` for `database` and `migration_version`. A live process can return HTTP 200 with `database=down`. Check `/api/v1/ready` before declaring the API available. Readiness requires a reachable database and an applied migration ledger. The correlated `health_checked` JSON event includes the same database state and migration number. Compare the number with the migration ledger expected for the running revision.

## Wave 6 verification

1 Jan 2027. The local FastAPI sample on PostgreSQL 18.7 correlated a rejected reference-list input with `422 validation_error`. It reported `database=up` at migration 015 and matched a moderator decision to an audit record with the acting account and report update. The focused backend suites passed 27 tests, including concurrent failed payloads and health probes. The structured sample contained no test phone or passphrase. The concurrency test also checked its synthetic OTP, token, report description and password markers.
