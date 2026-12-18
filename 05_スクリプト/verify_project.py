"""Optional quality runner, not a release authority. Python 3.10+, stdlib only."""
from pathlib import Path
import argparse
import json
import os
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "04_設定/quality.json"
APP_DIRS = ("06_ソースコード", "07_テストコード")
REQUIRED_CHECKS = (
    "setup", "build", "lint", "typecheck", "secret_scan", "dependency_scan",
    "sast", "test", "coverage"
)
MINIMUM_CHECKS = {"test", "secret_scan", "sast"}
RELEASE_CHECKS = MINIMUM_CHECKS | {"dependency_scan"}
REQUIRED_FILES = (
    "README.md", "AGENTS.md", "CLAUDE.md",
    "01_ドキュメント/00_開発標準・管理ルール/個人開発標準.md",
    "01_ドキュメント/00_開発標準・管理ルール/品質・安全の最低基準.md",
    "01_ドキュメント/00_開発標準・管理ルール/Web・デスクトップアプリ別の確認事項.md",
    "01_ドキュメント/01_企画・要件/企画・要件定義・AI利用設定.md",
    "01_ドキュメント/02_設計/設計・検証方針.md",
    "01_ドキュメント/03_実装・テスト/タスク・実装・テスト記録.md",
    "01_ドキュメント/04_品質確認/品質確認・完成判断.md",
    "01_ドキュメント/05_リリース・運用/本番移行・公開・配布・運用手順.md",
    "01_ドキュメント/06_進捗・判断管理/進捗・判断・AI利用記録.md",
    "02_AI指示プロンプト/01_企画と要件の整理.md", "02_AI指示プロンプト/03_テスト駆動開発と実装.md",
    "03_チェックリスト/01_開発開始チェック.md", "03_チェックリスト/02_完成・ローカル利用チェック.md",
    "03_チェックリスト/03_本番移行・公開・配布チェック.md", CONFIG,
    "06_ソースコード/README.md", "07_テストコード/README.md",
)

def present(value):
    return isinstance(value, str) and bool(value.strip())

def read_config(root):
    return json.loads((root / CONFIG).read_text(encoding="utf-8"))

def validate_config(config, release=False):
    if not isinstance(config, dict):
        return ["config must be an object"]
    errors = []
    mode = config.get("mode")
    if mode not in ("template", "active"):
        errors.append("mode must be template or active")
    if release and mode != "active":
        errors.append("release precheck requires active application configuration")
    if mode == "active" and not present(config.get("approval_reference")):
        errors.append("active mode requires human approval reference")
    limit = config.get("timeout_seconds")
    if type(limit) is not int or not 1 <= limit <= 1800:
        errors.append("timeout_seconds must be an integer 1..1800")
    checks = config.get("checks")
    extra = config.get("additional_checks")
    if not isinstance(checks, dict) or set(checks) != set(REQUIRED_CHECKS):
        return errors + ["required check names must match contract"]
    if not isinstance(extra, dict) or set(extra) & set(REQUIRED_CHECKS):
        return errors + ["additional_checks must be separate from required checks"]
    for name, check in {**checks, **extra}.items():
        if not isinstance(check, dict):
            errors.append(f"{name}: check must be an object")
            continue
        cmds, na = check.get("commands"), check.get("not_applicable")
        valid = isinstance(cmds, list) and all(
            isinstance(cmd, list) and cmd and
            all(present(arg) and "\x00" not in arg for arg in cmd) for cmd in cmds
        )
        if not valid or type(na) is not bool:
            errors.append(f"{name}: invalid commands/not_applicable")
            continue
        if na:
            if name in MINIMUM_CHECKS or (release and name in RELEASE_CHECKS):
                errors.append(f"{name}: required, cannot be waived for this mode")
            if cmds or not present(check.get("reason")) or not present(check.get("approval_reference")):
                errors.append(f"{name}: NA requires no commands, reason and human approval reference")
        elif mode == "active" and not cmds:
            errors.append(f"{name}: configure actual commands or approved NA")
    return errors

# Only documentation and the shipped infrastructure may precede application checks.
TEMPLATE_FILES = {
    ".gitattributes", ".gitignore", "VERSION", ".githooks/pre-push",
    ".github/CODEOWNERS", ".github/CODEOWNERS.example", ".github/workflows/quality.yml",
    "04_設定/quality.json",
    "05_スクリプト/verify_project.py", "05_スクリプト/test_verify_project.py",
}
DOCUMENT_TYPES = {".md", ".rst", ".adoc", ".csv", ".pdf", ".png", ".jpg", ".jpeg"}


def fail_walk(error):
    raise error


def is_link(path):
    info = path.lstat()
    # Windows junctions are reparse points even on Python versions without is_junction().
    return stat.S_ISLNK(info.st_mode) or bool(
        os.name == "nt" and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def check_template_files(root):
    errors = []
    for folder, dirs, files in os.walk(root, onerror=fail_walk):
        relative = Path(folder).relative_to(root)
        if not relative.parts:
            dirs[:] = [name for name in dirs if name != ".git"]
            files = [name for name in files if name != ".git"]  # linked worktree
        for name in list(dirs):
            if is_link(Path(folder) / name):
                errors.append(f"linked directory in template mode: {relative / name}")
                dirs.remove(name)
        for name in files:
            path = relative / name
            if is_link(root / path):
                errors.append(f"linked file in template mode: {path}")
                continue
            if path.parts[0] in APP_DIRS:
                if path.parts[1:] == ("README.md",):
                    continue
            elif path.as_posix() in TEMPLATE_FILES or path.suffix.lower() in DOCUMENT_TYPES:
                continue
            elif relative.name == "__pycache__" and path.suffix == ".pyc":
                continue
            errors.append(f"unexpected file in template mode: {path} (configure active checks first)")
    return errors


def inspect_repository(root, release=False):
    """Return the checked configuration together with any structural or policy errors."""
    cfg = None
    errors = []
    for name in REQUIRED_FILES:
        p = root / name
        if not p.is_file() or not p.stat().st_size:
            errors.append(f"missing or empty: {name}")
    try:
        cfg = read_config(root)
        errors.extend(validate_config(cfg, release=release))
        if isinstance(cfg, dict) and cfg.get("mode") == "template":
            errors.extend(check_template_files(root))
    except (OSError, ValueError) as exc:
        errors.append(f"configuration read error: {exc}")
    return cfg, errors


def validate_structure(root):
    return inspect_repository(root)[1]


def run(root=ROOT, template_check=False, ci=False, release=False):
    cfg, errors = inspect_repository(root, release=release)
    if errors:
        for e in errors:
            print("ERROR:", e)
        return 1
    if template_check:
        print("STRUCTURE ONLY: documents/config checked; no application tests executed.")
        return 0
    if cfg["mode"] == "template":
        print("TEMPLATE ONLY: application checks NOT_RUN; not a completion/release verdict.")
        return 0 if ci and not release else 2
    failed = []
    checks = cfg["checks"]
    for name in list(REQUIRED_CHECKS) + list(cfg["additional_checks"]):
        item = checks[name] if name in checks else cfg["additional_checks"][name]
        if item["not_applicable"]:
            print(f"NA {name}: {item['reason']} (approval: {item['approval_reference']})")
            continue
        for i, command in enumerate(item["commands"], 1):
            print(f"RUN {name} [{i}] {command[0]} (arguments: see approved config)", flush=True)
            try:
                result = subprocess.run(command, cwd=root, timeout=cfg["timeout_seconds"], check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                print(f"FAIL {name} [{i}]: {type(exc).__name__}")
                failed.append(name)
                break
            if result.returncode != 0:
                print(f"FAIL {name} [{i}] exit={result.returncode}")
                failed.append(name)
                break
            print(f"PASS {name} [{i}] exit=0")
        if name == "setup" and failed:
            print("BLOCKED remaining checks: setup failed")
            return 1
    if failed:
        print("FAILED:", ", ".join(failed))
        return 1
    label = "Release precheck" if release else "Local configured checks"
    print(label + " succeeded. Human review and approval remain required; no deployment performed.")
    return 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--template-check", action="store_true", help="check structure only")
    group.add_argument("--ci", action="store_true", help="allow template structure-only initialization")
    group.add_argument("--release-precheck", action="store_true", help="require additional checks; never deploy")
    args = parser.parse_args()
    sys.exit(run(template_check=args.template_check, ci=args.ci, release=args.release_precheck))
