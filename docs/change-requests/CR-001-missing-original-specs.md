# CR-001 · Original specs are not in the repository

Resolution (20 Dec 2026): the owner authorized writing and extending a replacement baseline. This amends option B: publish visibly new specs, retain verifiable requirements from the plan, record new product decisions rather than attributing them to the lost files, and hash the replacement bytes. The original seven files were not recovered. Do not treat this change as a passing G0 or authorization to deploy with real data.

## Historical request (superseded by the resolution above)

Problem:        Task ARC-02 copies the original specs `03`, `04`, `06`, `07`, `09` and `13` unchanged into `docs/spec/`, hashes them in `docs/spec/SPEC-HASHES.txt`, and seeds `docs/decisions.md` from the original `12`. None of those seven files is in the repository. `docs/plan/00-START-HERE.md` and `08` say the specs are already in the repository, and `01` §1 ranks them above everything else, so every later task that cites a spec section has nothing to read.

Evidence:        `docs/spec/` holds only the placeholder `.gitkeep` on `main` (commit e4c3434). `git log --all --stat` shows no spec file or file named `12` in any commit; commit 64e43df is titled "add build plan and original specs" but adds only `docs/plan/00` to `08`. The ARC agent's sandbox had no uploads and no copy of the files anywhere on disk. The file names used below come from `docs/plan/01-AGENT-RULES.md` §1.

Options:
  A. The owner adds the seven original files, byte for byte, to a branch or hands them to the ARC agent. `03-PRODUCT-RULES.md`, `04-DB-SPEC.md`, `06-BACKEND-SPEC.md`, `07-API-CONTRACT.md`, `09-FRONTEND-SPEC.md` and `13-QUALITY-SECURITY-DEPLOY.md` go to `docs/spec/`; `12` is merged into `docs/decisions.md`. The ARC agent then writes the real hashes and closes ARC-02. Consequence: everything downstream can start; the cost is one owner step.
  B. Agents rebuild the specs from the section numbers the plan cites. Consequence: the result cannot be byte-identical, the plan cites sections (for example `03` §9.4, `04` §3.9, `09` §9) whose text is not in the plan, and any rebuilt rule would be a guess presented as a spec. This breaks `01` §1 and §2.
  C. Carry on without the specs. Consequence: tasks that cite a spec section stop at their entry check. Only ARC-01, ARC-03 and parts of ARC-04 to ARC-06 can be built.

Recommendation: A.

Touches:        `docs/spec/*`, `docs/spec/SPEC-HASHES.txt`, `docs/decisions.md` (rows from `12`), the spec-hash rule in `scripts/guards.py` (ARC-05). Blocked until A is done: ARC-07 (contract), ARC-08 (shared files), ARC-09, and every DB, backend and frontend task that cites a spec section. Gate G0 cannot pass while the hashes file has pending entries.

Status of ARC-02 while this is open: the parts that do not need the specs are done (`docs/decisions.md` from `07`, `docs/DEPENDENCIES.md` from `06` §2, a hashes file listing the six files as pending). The existing commit carries `Refs: ARC-02`, not `Task: ARC-02`, so the board does not show the task as done. The follow-up that adds the specs and hashes carries `Task: ARC-02`.
