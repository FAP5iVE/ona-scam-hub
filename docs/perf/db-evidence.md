# PostgreSQL 18 scale measurements

Measured on 29 Dec 2026 in the local workspace using PostgreSQL 18.7 and
`db/seed/bulk_1m.sql`. The database contained 1,000,000 synthetic website
identifiers, 100,200 reports, 100 high-risk identifiers, 20,300 open reports,
and 7,200 reviews. It was rebuilt through migration 013, bulk-seeded once,
measured, migrated to 014, measured again, and dropped with `dbtool`.

Run [the scale probes](../../db/queries/c_scale.sql) on the same dataset
before and after applying `014_performance_indexes.sql`. To prepare the
pre-index database from a checkout that already includes migration 014, use
a disposable copy that omits 014, then restore 014 to that copy and apply it.
The probes use `EXPLAIN (ANALYZE, BUFFERS)`, disable JIT, and release queue
locks on rollback. Timings are one run per plan and include the effects of
cache state and disk reads. Buffer counts below list shared hits and reads
at the root of each plan.

| Probe | Before 014 | After 014 |
| --- | --- | --- |
| C1 exact lookup, indexed | 0.169 ms, 0 hits, 4 reads. The pre-existing unique digest index returns one row. | 0.051 ms, 0 hits, 4 reads. The same index returns one row without a second lookup index. |
| C1 exact lookup, sequential control | 47.123 ms, 11,284 hits, 9,125 reads. Disabling index access makes a parallel sequential scan find the same row. | 61.276 ms, 7,446 hits, 12,963 reads. The parallel sequential scan still finds the same row, at roughly 1,200 times the measured indexed time. |
| C2 recent flags | 47.422 ms, 11,569 hits, 8,846 reads. A parallel sequential scan finds 100 flags and sorts them before taking 20. | 0.083 ms, 19 hits, 2 reads. The partial keyset index returns the first 20 in order. |
| C3 open claim batch | 11.194 ms, 1,257 hits, 109 reads. A bitmap scan on the counting index reads the open reports, then sorts them before taking locks. | 0.114 ms, 40 hits, 2 reads. The queue index reads in claim order and the executor locks the first 20 eligible rows. |
| C4 website look-alikes | 772.001 ms, 11,918 hits, 8,583 reads. A parallel sequential scan tests website rows for similarity before sorting the four matches. | 0.984 ms, 74 hits, 0 reads. A GIN bitmap scan supplies four candidates, the heap rechecks them, and the sort ranks the matches. |
| Active report cycle | 0.034 ms, 6 hits, 0 reads. The counting uniqueness index finds three rows followed by a sort. | 0.035 ms, 4 hits, 2 reads. The partial cycle index returns the three rows in order without a separate sort. |
| Reporter history | 5.981 ms, 1,239 hits, 1 read. A sequential scan finds 833 reports for the reporter and a sort supplies the newest 20. | 0.131 ms, 21 hits, 4 reads. The history index returns the newest 20 directly. |
| Published merchant reviews | 0.079 ms, 6 hits, 0 reads. A bitmap scan on review uniqueness reads 120 reviews and a sort supplies 20. | 0.040 ms, 3 hits, 2 reads. The partial published-review index reads the newest 20 in order. |

C4 uses a threshold of 0.75 for this internal probe. It matched the exact
`onapay.example.test` at 1.000 and the planted spelling variants
`onapayy.example.test` at 0.864 and `ona-pay.example.test` at 0.783.
The separately planted `onapay-help.example.test` matched at 0.800 because
it shares the brand-like text and domain suffix. This is a false positive
for identity. Public lookup still requires the exact keyed digest.
