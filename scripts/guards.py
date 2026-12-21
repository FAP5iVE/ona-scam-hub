from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SUFFIXES = {
    ".css", ".html", ".ini", ".js", ".json", ".jsx", ".md", ".mjs", ".ps1",
    ".py", ".sql", ".toml", ".ts", ".tsx", ".txt", ".yaml", ".yml",
}
UI_SUFFIXES = {".css", ".html", ".js", ".jsx", ".mjs", ".ts", ".tsx"}
FORBIDDEN_IMPORTS = {
    "alembic", "asyncpg", "django.db", "peewee", "pony", "sqlalchemy",
    "sqlmodel", "tortoise",
}
BASELINE_SPECS = {
    "03-PRODUCT-RULES.md",
    "04-DB-SPEC.md",
    "06-BACKEND-SPEC.md",
    "07-API-CONTRACT.md",
    "09-FRONTEND-SPEC.md",
    "13-QUALITY-SECURITY-DEPLOY.md",
}
SQL = re.compile(
    r"\b(?:SELECT|INSERT\s+INTO|UPDATE\s+\S+\s+SET|"
    r"DELETE\s+FROM|TRUNCATE|ALTER\s+TABLE|CREATE\s+TABLE)\b",
    re.IGNORECASE,
)
SQL_FORMATTING = re.compile(
    r"""['"][^'"\n]+['"]\s*[+%]\s*(?=[\w'{"])|(?:\bf)['"][^'"\n]*\{"""
)
MALAWI_SUBSCRIBER = (
    r"(?:[0-9]{9}|[0-9]{2}[ -][0-9]{3}[ -][0-9]{4}|[0-9]{3}[ -][0-9]{3}[ -][0-9]{3})"
)
PHONE = re.compile(
    r"(?<![\w+])(?:\+(?:[0-9][ ()-]?){7,14}[0-9]"
    rf"|(?:(?:00[ -]?)?265|0)[ -]?{MALAWI_SUBSCRIBER})(?!\w)"
)
PUBLIC_KEY = re.compile(r"\bNEXT_PUBLIC_([A-Z][A-Z0-9_]*)\b")
SECRET_NAME = re.compile(
    r"(?:^|_)(?:SECRET|PASSWORD|PASSWD|CREDENTIALS?|HMAC_KEY|PRIVATE_KEY|"
    r"API_KEY|DATABASE_URL|OTP_CODE)(?:_|$)|(?:^|_)TOKEN$"
)
HEX_COLOR = re.compile(r"(?<!\w)#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{4}|[0-9a-f]{3})\b", re.I)
LINK_FRAGMENT = re.compile(
    r"""(?<![\w-])['"]?(?:href|xlinkHref|xlink:href)['"]?\s*[:=]\s*\{?\s*"""
    r"""(?:(['"\x60])[^#'"\x60\s]*(#)[^'"\x60\s]*\1|(#)[-\w]+(?=\s|>))""",
    re.I,
)
TOKENS_CSS = "frontend/src/app/globals.css"
CSS_TOKEN = re.compile(r"--[\w-]+\s*:\s*(#[0-9a-f]{3,8})\s*;", re.I)
QUOTED = re.compile(r"""(['"\x60])(?:\\[\s\S]|(?!\1)[^\\])*\1""")
TS_COMMENTS_AND_STRINGS = re.compile(rf"{QUOTED.pattern}|(?P<comment>//[^\r\n]*|/\*[\s\S]*?\*/)")
JSON_STRING = re.compile(r'"(?:\\.|[^"\\])*"')
BRACKET_CONTENT = r"(?:[^\s\[\]]|\[[^\s\[\]]*\])+"
TAILWIND_ARBITRARY = re.compile(
    rf"(?<![\w-])(?:[!@]?[-\w:/]+-\[{BRACKET_CONTENT}\]"
    rf"|\[[\w-]+:{BRACKET_CONTENT}\]|\[{BRACKET_CONTENT}\](?=:))(?=[:/\s!;'\"\x60]|$)"
)
BANNED_WORDS = re.compile(
    r"\b(?:seamless(?:ly)?|effortless(?:ly)?|unlock|empower|leverage|supercharge|"
    r"revolutionary|revolutionize|cutting-edge|next-generation|robust|delve|elevate|"
    r"streamline|game-changing|peace of mind|in today['’]s digital world|your trusted|"
    r"journey|welcome to|get started|learn more|oops|whoops|something magical|"
    r"scammer|fraudster|criminal|is a scam)\b",
    re.IGNORECASE,
)
TODO_MARKER = re.compile(r"\bTODO\b")
TASK_ID = re.compile(r"\b(?:ARC|DB|BP|BC|BA|BM|FP|FC|FA|QA)-[0-9]{2}\b")


@dataclass(frozen=True)
class Source:
    path: str
    text: str

    def at(self, offset: int) -> int:
        return self.text.count("\n", 0, offset) + 1


def import_names(node: ast.AST) -> Iterable[str]:
    if isinstance(node, ast.Import):
        yield from (alias.name for alias in node.names)
    if isinstance(node, ast.ImportFrom):
        prefix = f"{node.module}." if node.module else ""
        yield from (prefix + alias.name for alias in node.names)


def forbidden_imports(tree: ast.AST) -> Iterable[int]:
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if any(
            name == module or name.startswith(module + ".")
            for name in import_names(node)
            for module in FORBIDDEN_IMPORTS
        ):
            yield node.lineno


def built_sql(tree: ast.AST) -> Iterable[int]:
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.JoinedStr)
            or (
                isinstance(node, (ast.BinOp, ast.AugAssign))
                and isinstance(node.op, (ast.Add, ast.Mod))
            )
        ):
            continue
        fragments = (
            literal.value
            for literal in ast.walk(node)
            if isinstance(literal, ast.Constant) and isinstance(literal.value, str)
        )
        if SQL.search(" ".join(fragments)):
            yield node.lineno


def built_sql_in_queries(source: Source) -> Iterable[int]:
    for line_number, line in enumerate(source.text.splitlines(), 1):
        if SQL.search(line) and SQL_FORMATTING.search(line):
            yield line_number


def unauthorized_phones(source: Source) -> Iterable[int]:
    for match in PHONE.finditer(source.text):
        digits = re.sub(r"\D", "", match[0])
        if len(digits) == 14 and digits.startswith("00265"):
            digits = digits[2:]
        if len(digits) == 10 and digits.startswith("0"):
            digits = "265" + digits[1:]
        if digits.startswith("265") and len(digits) != 12:
            continue
        if not digits.startswith("265000000"):
            yield source.at(match.start())


def public_secrets(source: Source) -> Iterable[int]:
    for match in PUBLIC_KEY.finditer(source.text):
        if SECRET_NAME.search(match[1]):
            yield source.at(match.start())


def unsafe_html(source: Source) -> Iterable[int]:
    for match in re.finditer(r"\bdangerouslySetInnerHTML\b", source.text):
        yield source.at(match.start())


def literal_colors(source: Source) -> Iterable[int]:
    exempt_offsets = {match.start(2 if match[2] else 3) for match in LINK_FRAGMENT.finditer(source.text)}
    if source.path == TOKENS_CSS:
        exempt_offsets.update(declaration.start(1) for declaration in CSS_TOKEN.finditer(source.text))
    for match in HEX_COLOR.finditer(source.text):
        if match.start() not in exempt_offsets:
            yield source.at(match.start())


def arbitrary_classes(source: Source) -> Iterable[int]:
    if source.path.endswith(".css"):
        for match in re.finditer(r"@apply\b[^;]+", source.text):
            if TAILWIND_ARBITRARY.search(match[0]):
                yield source.at(match.start())
        return
    for match in QUOTED.finditer(source.text):
        for value in TAILWIND_ARBITRARY.finditer(match[0][1:-1]):
            yield source.at(match.start() + 1 + value.start())


def banned_ui_copy(source: Source) -> Iterable[int]:
    for match in BANNED_WORDS.finditer(source.text):
        yield source.at(match.start())


def banned_ui_comments(source: Source) -> Iterable[int]:
    for match in TS_COMMENTS_AND_STRINGS.finditer(source.text):
        if match["comment"]:
            for banned in BANNED_WORDS.finditer(match["comment"]):
                yield source.at(match.start("comment") + banned.start())


def banned_pinned_copy(source: Source) -> Iterable[int]:
    for match in JSON_STRING.finditer(source.text):
        if source.text[match.end():].lstrip().startswith(":"):
            continue
        if BANNED_WORDS.search(json.loads(match[0])):
            yield source.at(match.start())


def backend_prints(tree: ast.AST) -> Iterable[int]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "print":
                yield node.lineno


def untracked_todos(source: Source) -> Iterable[int]:
    for line_number, line in enumerate(source.text.splitlines(), 1):
        for entry in TODO_MARKER.split(line)[1:]:
            if not TASK_ID.search(entry):
                yield line_number


def router_repositories(tree: ast.AST) -> Iterable[int]:
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if any("repositories" in name.split(".") for name in import_names(node)):
            yield node.lineno


def python_checks(source: Source) -> Iterable[tuple[str, int]]:
    try:
        tree = ast.parse(source.text)
    except SyntaxError as exc:
        yield "python-syntax", exc.lineno or 1
        return
    yield from (("forbidden-import", line) for line in forbidden_imports(tree))
    if source.path.startswith("backend/app/repositories/") or source.path.startswith("db/queries/"):
        yield from (("built-sql", line) for line in built_sql(tree))
    if source.path.startswith("backend/app/"):
        yield from (("backend-print", line) for line in backend_prints(tree))
    if source.path.startswith("backend/app/api/routers/"):
        yield from (("router-repository-import", line) for line in router_repositories(tree))


def findings(source: Source) -> Iterable[tuple[str, int]]:
    checks: dict[str, Callable[[Source], Iterable[int]]] = {
        "real-looking-phone": unauthorized_phones,
        "public-secret-name": public_secrets,
    }
    if not source.path.startswith(("docs/plan/", "docs/spec/")):
        checks["untracked-todo"] = untracked_todos
    if source.path.endswith(".py"):
        yield from python_checks(source)
    if source.path.startswith("db/queries/") and source.path.endswith(".sql"):
        checks["built-sql"] = built_sql_in_queries
    if source.path.startswith("frontend/src/") and Path(source.path).suffix in UI_SUFFIXES:
        checks.update({
            "unsafe-html": unsafe_html,
            "literal-color": literal_colors,
            "arbitrary-tailwind-value": arbitrary_classes,
        })
        if source.path.endswith("/copy.ts") or source.path.startswith(
            ("frontend/src/app/", "frontend/src/components/")
        ):
            checks["banned-ui-vocabulary"] = banned_ui_copy
        elif source.path.startswith("frontend/src/lib/"):
            checks["banned-ui-vocabulary"] = banned_ui_comments
    if source.path == "shared/public-copy.json":
        checks["banned-ui-vocabulary"] = banned_pinned_copy
    for rule, check in checks.items():
        yield from ((rule, line) for line in check(source))


def dependency_findings(root: Path) -> Iterable[tuple[str, int]]:
    register = root / "docs/DEPENDENCIES.md"
    packages = register.read_text(encoding="utf-8")
    allowed = set(re.findall(r"^\|\s*`([^`]+)`\s*\|", packages, re.MULTILINE))
    allowed_python = {re.sub(r"[-_.]+", "-", name).lower() for name in allowed}
    requirements = {
        path for folder in ("backend", "scripts")
        for path in (root / folder).glob("requirements*.txt")
    }
    for path in sorted(requirements):
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            entry = line.strip()
            if not entry or entry.startswith("#"):
                continue
            include = re.fullmatch(r"(?:-r|--requirement)\s+(\S+)(?:\s+#.*)?", entry)
            if include and Path(include[1]).name == include[1] and path.with_name(include[1]) in requirements:
                continue
            package = re.match(r"([A-Za-z0-9_.-]+)(?:\[([A-Za-z0-9_., -]+)\])?", entry)
            if package:
                name = re.sub(r"[-_.]+", "-", package[1]).lower()
                if package[2]:
                    name += "[" + ",".join(sorted(package[2].lower().replace(" ", "").split(","))) + "]"
                if name in allowed_python and not entry[package.end():].lstrip().startswith("@"):
                    continue
            yield path.relative_to(root).as_posix(), line_number

    path = root / "frontend/package.json"
    if not path.is_file():
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("package manifest must be an object")
    for field in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        dependencies = manifest.get(field, {})
        if not isinstance(dependencies, dict):
            raise ValueError("package dependency lists must be objects")
        for name, version in dependencies.items():
            if name not in allowed or not isinstance(version, str) or not re.match(r"^[~^]?\d", version):
                yield path.relative_to(root).as_posix(), 1


def spec_hash_findings(root: Path) -> Iterable[str]:
    spec_dir = root / "docs/spec"
    manifest = spec_dir / "SPEC-HASHES.txt"
    if not manifest.is_file():
        yield "missing SPEC-HASHES.txt"
        return
    digest_by_spec = {}
    for line_number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        entry = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](\S+)", line)
        if not entry or entry[2] not in BASELINE_SPECS or entry[2] in digest_by_spec:
            yield f"invalid, unexpected or duplicate entry at line {line_number}"
            continue
        digest_by_spec[entry[2]] = entry[1].lower()
    for name in sorted(BASELINE_SPECS):
        path = spec_dir / name
        if name not in digest_by_spec:
            yield f"missing hash for {name}"
        elif not path.is_file():
            yield f"missing baseline spec {name}"
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest_by_spec[name]:
            yield f"SHA-256 mismatch for {name}"


def repo_sources(root: Path) -> Iterable[Source]:
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root
    )
    for name in sorted(set(paths.decode("utf-8").split("\0"))):
        if not name or name.startswith(("archive/", "scripts/guards_tests/")):
            continue
        if Path(name).suffix not in SOURCE_SUFFIXES and not name.endswith(".env.example"):
            continue
        path = root / name
        if path.is_file() and not path.is_symlink():
            yield Source(name, path.read_text(encoding="utf-8"))


def main() -> int:
    failures = []
    try:
        for source in repo_sources(ROOT):
            for rule, line in findings(source):
                failures.append(f"{source.path}:{line}: {rule}")
        for path, line in dependency_findings(ROOT):
            failures.append(f"{path}:{line}: dependency not allowed")
        for reason in spec_hash_findings(ROOT):
            failures.append(f"docs/spec/SPEC-HASHES.txt: {reason}")
    except (OSError, UnicodeError, ValueError, subprocess.CalledProcessError):
        failures.append("guards: could not read checked files or parse a manifest")
    if failures:
        sys.stderr.write("\n".join(failures) + "\n")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
