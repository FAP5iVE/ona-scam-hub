# Security

## Passwords and sessions

New passwords must be 12 to 128 Unicode characters and cannot normalize to the account phone. Login accepts existing passwords up to 4,096 characters and uses the same invalid-credentials response and an Argon2 verification for a wrong password, a missing account, or an inactive account.

Password hashing uses the pinned Argon2id library defaults from DX-9. One hash uses 65,536 KiB, three passes, four lanes, a 16-byte salt and a 32-byte tag. Successful login upgrades hashes with older parameters. QA-06 measures the timing and memory cost in the deployed configuration.

Access and refresh credentials use the pinned PyJWT library with HS256 and separate token types. The default access lifetime is 15 minutes and the refresh lifetime is 14 days. Only the SHA-256 digest of a refresh credential is stored. Each successful refresh rotates it under a lock on the first token in its family and the presented row. Reuse revokes the family before the API sends its error response. Logout revokes that family. An already issued access token can remain usable until expiration while the account stays active.

The backend Session response carries credentials for the server-side BFF. The browser receives only the user summary from that boundary. The backend marks authentication responses `Cache-Control: no-store`. BA-04 adds request rate enforcement, and FA-01 uses the BFF cookie boundary.
