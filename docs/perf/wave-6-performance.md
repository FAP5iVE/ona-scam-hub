# Wave 6 performance

Measured on 1 Jan 2027 with PostgreSQL 18.7, Python 3.12.16, Node.js 24 and a production Next.js 16.5.3 build. PostgreSQL and the application ran on loopback. The SQL probes started with 1,000,000 synthetic identifiers, 100,200 reports and 7,200 reviews. Local timings exclude network hops and hosted cold starts.

## Plans at one million identifiers

The [probes](wave-6-probes.sql) use the application query shapes. Report insert, status recompute and queue claim run inside a rolled-back transaction. PostgreSQL reports elapsed executor time including triggered work for the insert and claim. The submit probe does not time a whole HTTP request.

| Operation | Applied through 015 | Scratch rewrite |
| --- | ---: | ---: |
| Lookup projection | 62.209 ms | 2.103 ms |
| Recent flags first page | 832.321 ms | 1.490 ms |
| Report insert and status recompute | 2.177 + 2.713 ms | 0.899 + 2.379 ms |
| Report queue claim | 6.920 ms | 0.996 ms |
| Merchant profile and rating summary | 0.099 ms | 0.144 ms |
| Merchant first review page | 0.300 ms | 0.482 ms |

The worst plan was feed tag aggregation. Under 015, PostgreSQL used the flag keyset index for the first 20 identifiers, then repeatedly scanned the 100,200-row report tag relation to decide which tags applied. A separate unmodified run reported 1,296.229 ms for the same feed SQL. Migration 016 aggregates from each eligible report's tag rows using the existing report tag primary key. The view retains the same fields, ordering, status masking and eligibility rules. No extra index is required.

The applied 016 migration measured 3.226 ms for lookup, 2.512 ms for feed, 1.309 ms for report insert plus 2.670 ms for recompute, 0.722 ms for queue claim, 0.233 ms for the merchant profile and 0.263 ms for the first review page. The 015-to-016 upgrade verified the 16-entry ledger. A separately rebuilt and seeded 016 database passed all 15 SQL suites. Comparing 123 high-risk and phone projection rows with the payment request tag inactive produced identical results before and after. The projection retained its object ID, owner and ACL. The migration alters only a view, so the base-table privacy inventory is unchanged.

## Lookup load

Run from the repository root against a local API using its matching synthetic scale seed.

```sh
python scripts/load_lookup.py --origin http://127.0.0.1:3808 --count 30 --rate 5
```

The command uses a single HTTP connection against one synthetic high-risk identifier. It reports successful response durations using the median and nearest-rank p95 separately from HTTP 429. A fresh rate window let through 20 requests and first denied request 21. Retry-After reflects the remainder of the minute. The sampler refuses external origins and caps request count and rate.

| Local HTTP operation | Budget p95 | Applied through 015 p50 / p95 | Applied through 016 p50 / p95 |
| --- | ---: | ---: | ---: |
| Lookup | <100 ms | 53.540 / 76.480 ms (20 accepted of 30) | 8.560 / 17.866 ms (30 accepted of 30) |
| Recent flags | <150 ms | 880.811 / 1,505.559 ms (30) | 6.350 / 8.789 ms (30) |
| Report submit | <300 ms | 20.913 / 59.640 ms (10) | 10.897 / 18.221 ms (10) |

Two baseline lookup runs independently recorded the first denial on request 21, with 3 and 24 seconds in Retry-After respectively. A later upgraded run did not receive a denial during its measured interval. This is a fixed minute window, so a 30-request sample which crosses a boundary can finish with fewer than 20 requests in either window. No limiter settings were changed. Feed measurements used its first page. Submit measurements used ten unique synthetic inputs and an authenticated, verified seeded reporter on a database containing the million-row scale seed and the small development seed.

## Production frontend

Built with `npm run build` and served against the real upgraded local API. Lighthouse 13.0.1 used its default mobile performance settings and the pinned Chromium 161.0.8219.4. Each Lighthouse result is one run. Initial JavaScript size is the sum of gzip level 9 estimates for the unique scripts observed during a fresh Chromium navigation.

| Route | Lighthouse performance | Mobile LCP | Initial transfer | Initial JavaScript gzip |
| --- | ---: | ---: | ---: | ---: |
| `/` | 98 | 2,383 ms | 219,078 B | 195,846 B |
| `/m/scale-shop-601` | 95 | 1,871 ms | 229,092 B | 200,800 B |

Both pages met the 250 KB transfer and 2.5 s LCP budgets in this run. The lookup JavaScript exceeded its 100 KB budget. The build's five shared bootstrap scripts already total 133,340 gzipped bytes. The frontend follow-up should measure how much moving the query provider and authenticated navigation off anonymous lookup saves, then prototype a server-rendered lookup with a smaller client entry point if the framework bootstrap still exceeds the budget. Recheck transfer, hydration, keyboard use and the real lookup journey before adopting a change.
