# Shared fixtures

`normalization-cases.json` is an array of objects with `type`, `input` and exactly one of `expected` (canonical string) or `error` (stable `invalid_<type>` reason). Both runtimes must pass the same cases. Parse examples, never dial them, resolve their hosts or send messages.

`public-copy.json` mirrors the replacement frontend specification. The API supplies status messages; the frontend uses the same data for labels and client-owned messages.
