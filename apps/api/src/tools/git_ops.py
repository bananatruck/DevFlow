"""
Work happens in a git worktree: a second checkout in a temporary folder, on its own branch.
Your files, your branch and your uncommitted changes stay as they are.
"""

import asyncio
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path


class GitError(Exception):
    pass


async def git(cwd: Path, *args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "git", *args, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    out, err = await process.communicate()
    if process.returncode:
        raise GitError(err.decode(errors="replace").strip() or out.decode(errors="replace").strip())
    return out.decode(errors="replace")


@asynccontextmanager
async def worktree(repo: Path, branch: str, base: str | None):
    """A fresh checkout of base on a new branch. The branch is kept only if the block ends well."""
    if not repo.is_dir():
        raise GitError(f"{repo} is not a folder")
    try:
        root = Path((await git(repo, "rev-parse", "--show-toplevel")).strip())
    except GitError:
        raise GitError(f"{repo} is not a git repository") from None
    try:
        start = (await git(root, "rev-parse", "--verify", "--end-of-options", f"{base or 'HEAD'}^{{commit}}")).strip()
    except GitError:
        raise GitError(
            f"There is no commit or branch called {base}" if base else "The repository has no commits yet"
        ) from None
    with tempfile.TemporaryDirectory(prefix="devflow-") as folder:
        path = Path(folder) / root.name
        await git(root, "worktree", "add", "--quiet", "-b", branch, str(path), start)
        done = False
        try:
            yield path, start
            done = True
        finally:
            await git(root, "worktree", "remove", "--force", str(path))
            if not done:
                await git(root, "branch", "-D", branch)


async def tracked_files(path: Path) -> list[str]:
    return (await git(path, "ls-files", "-z")).split("\0")[:-1]


async def stage(path: Path, files: list[str]) -> None:
    """Only the files that were changed on purpose, not what a test run left behind."""
    await git(path, "add", "--force", "--all", "--", *files)


async def diff(path: Path) -> str:
    return await git(path, "diff", "--cached", "--no-color", "--no-ext-diff")


async def commit(path: Path, message: str) -> None:
    await git(path, "commit", "--quiet", "-m", message)
