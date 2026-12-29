"""Reading and writing files, never outside the project, and a short map of what is in it."""

import ast
import re
from pathlib import Path

MAX_FILE_BYTES = 200_000
MAX_MAP_FILES = 200
_SIGNATURES = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class|interface|type|func|fn|struct)\s+\w+", re.M
)


class PathError(Exception):
    pass


def resolve(root: Path, path: str) -> Path:
    """The full path of a project file. Links are followed first, so they cannot lead out."""
    root = root.resolve()
    full = (root / path).resolve()
    if not full.is_relative_to(root) or full == root or ".git" in full.relative_to(root).parts:
        raise PathError(f"The model named a file outside the project: {path}")
    return full


def read_file(root: Path, path: str) -> str | None:
    full = resolve(root, path)
    if not full.is_file():
        return None
    if full.stat().st_size > MAX_FILE_BYTES:
        raise PathError(f"{path} is too large to send to the model")
    return full.read_text(encoding="utf-8")


def write_file(root: Path, path: str, content: str) -> None:
    full = resolve(root, path)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(content, encoding="utf-8")


def delete_file(root: Path, path: str) -> None:
    resolve(root, path).unlink(missing_ok=True)


def _signatures(full: Path) -> list[str]:
    try:
        text = full.read_text(encoding="utf-8")
        if full.suffix != ".py":
            return [match.strip() for match in _SIGNATURES.findall(text)]
        found = []
        for node in ast.parse(text).body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                found.append(f"def {node.name}({', '.join(arg.arg for arg in node.args.args)})")
            elif isinstance(node, ast.ClassDef):
                found.append(f"class {node.name}")
        return found
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return []


def repo_map(root: Path, files: list[str]) -> str:
    """Tracked files, with the names of the functions and classes at the top level of each."""
    lines = []
    for path in files[:MAX_MAP_FILES]:
        full = root / path
        names = _signatures(full) if full.is_file() and full.stat().st_size <= MAX_FILE_BYTES else []
        lines.append(f"- {path}" + (f": {'; '.join(names[:12])}" if names else ""))
    if len(files) > MAX_MAP_FILES:
        lines.append(f"- and {len(files) - MAX_MAP_FILES} more files")
    return "\n".join(lines) or "(no files)"
