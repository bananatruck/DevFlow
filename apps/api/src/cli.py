"""devflow "add a retry limit" --repo ~/code/app"""

import argparse
import asyncio
import sys
from pathlib import Path

from src.agent.workflow import AgentError, run_agent
from src.llm.router import make_router
from src.schemas import FeatureRequest, RunStatus


async def _show(status: RunStatus) -> None:
    print(f"· {status.value}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="devflow", description="Turn a feature request into a branch, a patch and a test result."
    )
    parser.add_argument("request", help="what to build, in plain words")
    parser.add_argument("--repo", default=".", help="the git repository to work on (default: this folder)")
    parser.add_argument("--base", help="the branch to start from (default: the one you are on)")
    parser.add_argument("--test", help='how to run the tests, for example "npm test" (default: pytest)')
    parser.add_argument("--profile", choices=["default", "fast", "quality"], default="default")
    parser.add_argument("--patch", type=Path, help="also write the patch to this file")
    args = parser.parse_args(argv)
    request = FeatureRequest(
        description=args.request, repo_path=args.repo, base_branch=args.base, test_command=args.test
    )
    try:
        result = asyncio.run(run_agent(request, make_router(args.profile), _show))
    except AgentError as error:
        print(f"devflow: {error}", file=sys.stderr)
        return 1
    if args.patch:
        args.patch.write_text(result.diff, encoding="utf-8")
    print(f"\n{result.summary}\nBranch: {result.branch}\nRead it: git diff HEAD...{result.branch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
