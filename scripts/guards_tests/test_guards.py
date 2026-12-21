import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.guards import BASELINE_SPECS, Source, dependency_findings, findings, spec_hash_findings

REPOSITORY = "backend/app/repositories/reports.py"
ROUTER = "backend/app/api/routers/reports.py"
PAGE = "frontend/src/app/page.tsx"
TOKENS = "frontend/src/app/globals.css"


class SourceRulesTest(unittest.TestCase):
    def test_accepts_allowed_synthetic_source(self):
        examples = [
            (REPOSITORY, "import psycopg\nfrom app.repositories.base import BaseRepository"),
            (REPOSITORY, 'query = "SELECT id FROM reports WHERE id = %(id)s"'),
            (REPOSITORY, "total = (count + 1) % limit"),
            ("db/queries/check.sql", "SELECT count(*) + 1 FROM reports;"),
            ("db/queries/check.sql", "SELECT 'note: 100%' FROM reports;"),
            ("shared/cases.json", '"phone": "+265 000 000 123"'),
            ("shared/cases.json", '"phone": "0000 000 123"'),
            ("shared/cases.json", '"phone": "00265 000 000 123"'),
            ("shared/synthetic.md", "Use the +265 000 000 xxx style."),
            ("docs/plan/cards.md", "Import specs 03 04 06 07 09 13."),
            (PAGE, "const env = process.env.NEXT_PUBLIC_SITE_URL;"),
            (PAGE, "const env = process.env.NEXT_PUBLIC_ACCESS_TOKEN_TTL_MINUTES;"),
            (PAGE, "<p>{copy.reported}</p>"),
            (PAGE, '<div className="text-ink hover:border-rule">Report</div>'),
            (TOKENS, ":root {\n  --color-ink: #1C1B18;\n}"),
            (PAGE, "// Show the count only when it is public."),
            ("frontend/src/app/routes.ts", "export const scopes = ['admin', 'reporter'];"),
            (PAGE, 'const link = document.querySelector("a[href]");'),
            (PAGE, 'const active = document.querySelector("[aria-current]");'),
            (PAGE, 'const heading = labels[0];'),
            (PAGE, '<a href="#feed">Recent flags</a>'),
            (PAGE, "<Link href={'/#feed'}>Recent flags</Link>"),
            (PAGE, 'const link = { "href": "#feed" };'),
            (PAGE, '<use xlinkHref="#feed" />'),
            ("frontend/src/app/page.css", "a[href] { @apply text-ink; }"),
            ("frontend/src/lib/api/mod.ts", 'export const route = "/unlock";'),
            ("shared/public-copy.json", '{"unlock": "Reported by several accounts."}'),
            ("backend/app/main.py", 'logger.info("starting")'),
            ("backend/app/main.py", 'caption = "the print(message) call is not used"'),
            ("backend/app/main.py", "# TODO(ARC-05): remove the seed fixture"),
            (ROUTER, "from app.services.reports import ReportService"),
        ]
        for path, code in examples:
            with self.subTest(path=path, code=code):
                self.assertEqual(list(findings(Source(path, code))), [])

    def test_reports_each_disallowed_rule_without_echoing_the_value(self):
        examples = [
            ("forbidden-import", REPOSITORY, "import asyncpg"),
            ("forbidden-import", REPOSITORY, "from django import db"),
            ("forbidden-import", REPOSITORY, "from sqlalchemy.orm import Session"),
            ("built-sql", REPOSITORY, 'query = f"SELECT id FROM reports WHERE id = {report_id}"'),
            ("built-sql", REPOSITORY, 'query = "SELECT id FROM reports WHERE id = %s" % report_id'),
            ("built-sql", REPOSITORY, 'query = "SELECT id FROM reports WHERE id = " + report_id'),
            ("built-sql", "db/queries/check.sql", "SELECT 'DELETE FROM reports WHERE id = ' + report_id;"),
            ("real-looking-phone", "shared/cases.json", '"phone": "+1 202 555 0143"'),
            ("real-looking-phone", "shared/cases.json", '"phone": "+1 000 000 0000"'),
            ("public-secret-name", PAGE, "const env = process.env.NEXT_PUBLIC_JWT_SECRET;"),
            ("public-secret-name", "frontend/.env.example", "NEXT_PUBLIC_DATABASE_URL="),
            ("public-secret-name", PAGE, "const env = process.env.NEXT_PUBLIC_REFRESH_TOKEN;"),
            ("unsafe-html", PAGE, "<div dangerouslySetInnerHTML={copy} />"),
            ("literal-color", PAGE, '<div style={{ color: "#AABBCC" }} />'),
            ("literal-color", PAGE, '<a href="#feed" style={{ color: "#feed" }}>Recent flags</a>'),
            ("literal-color", TOKENS, "main { color: #AABBCC; }"),
            ("arbitrary-tailwind-value", PAGE, '<div className="hover:w-[37px]" />'),
            ("arbitrary-tailwind-value", PAGE, '<div className="[&>p]:text-ink" />'),
            ("arbitrary-tailwind-value", PAGE, '<div className="[&_[data-open]]:text-ink" />'),
            ("arbitrary-tailwind-value", PAGE, '<div className="[vertical-align:baseline]" />'),
            ("arbitrary-tailwind-value", "frontend/src/app/page.css", ".box { @apply mx-[3px]; }"),
            ("banned-ui-vocabulary", PAGE, "// Let's make this feel seamless."),
            ("banned-ui-vocabulary", "frontend/src/lib/copy.ts", 'export const start = "Get started";'),
            ("banned-ui-vocabulary", "frontend/src/lib/api/client.ts", 'const path = "/unlock"; // seamless'),
            ("banned-ui-vocabulary", "shared/public-copy.json", '{"heading": "Your trusted journey"}'),
            ("banned-ui-vocabulary", "shared/public-copy.json", r'{"heading": "\u004fops"}'),
            ("backend-print", "backend/app/main.py", 'print ("configuration loaded")'),
            ("untracked-todo", "backend/app/main.py", "# TODO: remove temporary seed"),
            ("router-repository-import", ROUTER, "from app.repositories.reports import ReportRepository"),
            ("router-repository-import", ROUTER, "from ... import repositories"),
            ("router-repository-import", ROUTER, "import app.repositories.reports as reports"),
        ]
        for rule, path, code in examples:
            with self.subTest(rule=rule, path=path):
                self.assertIn((rule, 2), findings(Source(path, "\n" + code)))


class DependencyRulesTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / "docs").mkdir()
        (self.root / "frontend").mkdir()
        (self.root / "backend").mkdir()
        (self.root / "docs/DEPENDENCIES.md").write_text(
            "| Package | Purpose |\n| `uvicorn[standard]` | ASGI |\n| `next` | Pages |\n",
            encoding="utf-8",
        )

    def write_manifests(self, backend, frontend):
        (self.root / "backend/requirements.txt").write_text(backend, encoding="utf-8")
        (self.root / "frontend/package.json").write_text(json.dumps(frontend), encoding="utf-8")

    def test_tooling_checks_packages_and_resolves_includes_in_its_own_directory(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        (self.root / "backend/requirements.txt").touch()
        (scripts / "requirements-checks.txt").write_text(
            "uvicorn[standard]==1.0\n-r requirements.txt\nunlisted==1.0\n", encoding="utf-8",
        )
        self.assertEqual(list(dependency_findings(self.root)), [
            ("scripts/requirements-checks.txt", 2), ("scripts/requirements-checks.txt", 3),
        ])
        (scripts / "requirements.txt").touch()
        self.assertEqual(list(dependency_findings(self.root)), [("scripts/requirements-checks.txt", 3)])

    def test_allows_listed_packages(self):
        self.write_manifests(
            "Uvicorn[standard]==1.0 # pinned\n-r requirements-dev.txt\n",
            {"dependencies": {"next": "1.0.0"}},
        )
        (self.root / "backend/requirements-dev.txt").write_text("", encoding="utf-8")
        self.assertEqual(list(dependency_findings(self.root)), [])

    def test_rejects_unlisted_package_unapproved_extra_and_npm_alias(self):
        self.write_manifests(
            "asyncpg==1.0\nuvicorn[other]==1.0\n",
            {"optionalDependencies": {"next": "npm:unlisted@1.0.0"}},
        )
        self.assertEqual(
            list(dependency_findings(self.root)),
            [
                ("backend/requirements.txt", 1),
                ("backend/requirements.txt", 2),
                ("frontend/package.json", 1),
            ],
        )


class SpecHashRulesTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.spec_dir = self.root / "docs/spec"
        self.spec_dir.mkdir(parents=True)
        self.manifest = self.spec_dir / "SPEC-HASHES.txt"

    def write_valid_fixtures(self):
        digest_lines = []
        for name in sorted(BASELINE_SPECS):
            original = f"fixture bytes for {name}\n".encode()
            (self.spec_dir / name).write_bytes(original)
            digest_lines.append(f"{hashlib.sha256(original).hexdigest()}  {name}\n")
        self.manifest.write_text("".join(digest_lines), encoding="utf-8")

    def test_accepts_only_exact_file_bytes(self):
        self.write_valid_fixtures()
        self.assertEqual(list(spec_hash_findings(self.root)), [])
        (self.spec_dir / "03-PRODUCT-RULES.md").write_bytes(b"changed bytes\n")
        self.assertEqual(list(spec_hash_findings(self.root)), ["SHA-256 mismatch for 03-PRODUCT-RULES.md"])

    def test_empty_manifest_cannot_mark_specs_verified(self):
        self.manifest.write_text("# pending originals\n", encoding="utf-8")
        self.assertEqual(
            list(spec_hash_findings(self.root)),
            [f"missing hash for {name}" for name in sorted(BASELINE_SPECS)],
        )

    def test_recorded_hash_does_not_allow_missing_original(self):
        self.write_valid_fixtures()
        (self.spec_dir / "03-PRODUCT-RULES.md").unlink()
        self.assertEqual(list(spec_hash_findings(self.root)), ["missing baseline spec 03-PRODUCT-RULES.md"])

    def test_duplicate_or_outside_spec_row_is_invalid(self):
        self.write_valid_fixtures()
        with self.manifest.open("a", encoding="utf-8") as manifest:
            manifest.write(f"{'0' * 64}  03-PRODUCT-RULES.md\n")
            manifest.write(f"{'0' * 64}  ../DEPENDENCIES.md\n")
        self.assertEqual(
            list(spec_hash_findings(self.root)),
            ["invalid, unexpected or duplicate entry at line 7",
             "invalid, unexpected or duplicate entry at line 8"],
        )
