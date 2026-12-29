"""
The loop, as a LangGraph graph:

    plan → checklist → execute → validate → summary
                       ↺ per item   ↓   ↑
                                   repair      (at most max_repairs times)
"""

import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from src.agent import prompts
from src.llm.router import ModelError, ModelRouter
from src.schemas import Checklist, FeatureRequest, FileChange, Plan, RunResult, RunStatus, Summary
from src.tools import git_ops, repo
from src.tools.checks import Check, run_tests

logger = logging.getLogger(__name__)
MAX_DIFF = 60_000  # characters of a diff that are sent to a model
Notify = Callable[[RunStatus], Awaitable[None]]


class AgentError(Exception):
    """The run could not finish. The text is for the person who started it."""


class State(TypedDict, total=False):
    repo_map: str
    plan: Plan
    checklist: Checklist
    done: int  # checklist items finished
    changed: list[str]
    check: Check
    repairs: int
    summary: Summary


@dataclass
class Job:
    """What stays the same through a run."""

    request: FeatureRequest
    router: ModelRouter
    path: Path  # the worktree
    repo: Path
    before: Check
    notify: Notify = field(repr=False)


async def _change(job: Job, state: State, path: str, content: str | None) -> list[str]:
    if content is None:
        repo.delete_file(job.path, path)
    else:
        repo.write_file(job.path, path, content)
    changed = list(dict.fromkeys([*state.get("changed", []), path]))
    await git_ops.stage(job.path, [path])
    return changed


async def _diff(job: Job) -> str:
    diff = await git_ops.diff(job.path)
    return diff if len(diff) <= MAX_DIFF else diff[:MAX_DIFF] + "\n(the rest is left out)"


async def plan(state: State, runtime: Runtime[Job]) -> State:
    job = runtime.context
    await job.notify(RunStatus.PLANNING)
    files = repo.repo_map(job.path, await git_ops.tracked_files(job.path))
    prompt = prompts.PLAN.format(request=job.request.description, repo_map=files)
    return {"repo_map": files, "plan": await job.router.ask("PLAN", prompt, Plan)}


async def checklist(state: State, runtime: Runtime[Job]) -> State:
    job = runtime.context
    await job.notify(RunStatus.CHECKLIST)
    prompt = prompts.CHECKLIST.format(
        request=job.request.description, plan=state["plan"].to_markdown(), repo_map=state["repo_map"]
    )
    return {"checklist": await job.router.ask("CHECKLIST", prompt, Checklist), "done": 0}


async def execute(state: State, runtime: Runtime[Job]) -> State:
    """One checklist item."""
    job = runtime.context
    await job.notify(RunStatus.EXECUTING)
    item = state["checklist"].items[state["done"]]
    now = repo.read_file(job.path, item.file_path)
    if item.action == "delete":
        if now is None:
            return {"done": state["done"] + 1}
        return {"changed": await _change(job, state, item.file_path, None), "done": state["done"] + 1}
    prompt = prompts.EXECUTE.format(
        request=job.request.description,
        action=item.action,
        file_path=item.file_path,
        description=item.description,
        content="(new file)" if now is None else now,
        diff=await _diff(job) or "(none)",
        repo_map=state["repo_map"],
    )
    answer = await job.router.ask("EXECUTE", prompt, FileChange)
    return {"changed": await _change(job, state, answer.file_path, answer.new_content), "done": state["done"] + 1}


async def validate(state: State, runtime: Runtime[Job]) -> State:
    job = runtime.context
    await job.notify(RunStatus.VALIDATING)
    files = await git_ops.tracked_files(job.path)
    timeout = job.router.settings.test_timeout_seconds
    return {"check": await run_tests(job.path, job.repo, files, job.request.test_command, timeout)}


async def repair(state: State, runtime: Runtime[Job]) -> State:
    """Give the model its own change and the test output, and take one corrected file."""
    job = runtime.context
    await job.notify(RunStatus.REPAIRING)
    files = "\n\n".join(f"### {path}\n{repo.read_file(job.path, path) or '(deleted)'}" for path in state["changed"])
    prompt = prompts.REPAIR.format(
        request=job.request.description, diff=await _diff(job), test_log=state["check"].log, files=files
    )
    answer = await job.router.ask("REPAIR", prompt, FileChange)
    changed = await _change(job, state, answer.file_path, answer.new_content)
    return {"changed": changed, "repairs": state.get("repairs", 0) + 1}


async def summary(state: State, runtime: Runtime[Job]) -> State:
    job = runtime.context
    await job.notify(RunStatus.SUMMARIZING)
    prompt = prompts.SUMMARY.format(
        request=job.request.description, diff=await _diff(job), tests=_test_line(job.before, state["check"])
    )
    return {"summary": await job.router.ask("SUMMARY", prompt, Summary)}


def after_execute(state: State) -> Literal["execute", "validate"]:
    return "execute" if state["done"] < len(state["checklist"].items) else "validate"


def after_validate(state: State, runtime: Runtime[Job]) -> Literal["repair", "summary"]:
    job = runtime.context
    fixable = state["check"].result == "failed" and job.before.result != "failed" and state.get("changed")
    return "repair" if fixable and state.get("repairs", 0) < job.router.settings.max_repairs else "summary"


def build_workflow():
    graph = StateGraph(State, context_schema=Job)
    for node in (plan, checklist, execute, validate, repair, summary):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "checklist")
    graph.add_edge("checklist", "execute")
    graph.add_conditional_edges("execute", after_execute)
    graph.add_conditional_edges("validate", after_validate)
    graph.add_edge("repair", "validate")
    graph.add_edge("summary", END)
    return graph.compile()


def _test_line(before: Check, after: Check) -> str:
    if after.result == "none":
        return "Tests: no tests were run."
    if after.result == "failed" and before.result == "failed":
        return "Tests: failed. They failed before the change too, so they say nothing about it."
    return f"Tests: {after.result}."


def _write_up(summary: Summary, test_line: str) -> str:
    """The model writes the words. The test line comes from the run, so it cannot be made up."""
    parts = [f"# {summary.title}", summary.description, test_line]
    for title, items in (("How to check", summary.verification_steps), ("Look out for", summary.risk_notes)):
        if items:
            parts.append(f"## {title}\n" + "\n".join(f"- {item}" for item in items))
    return "\n\n".join(parts) + "\n"


async def _quiet(status: RunStatus) -> None:
    logger.info("%s", status.value)


async def run_agent(request: FeatureRequest, router: ModelRouter, notify: Notify = _quiet) -> RunResult:
    """Run the loop once. On any failure the branch and the worktree are removed."""
    slug = re.sub(r"[^a-z0-9]+", "-", request.description.lower()).strip("-")[:40].strip("-")
    branch = f"devflow/{slug or 'change'}-{uuid4().hex[:6]}"
    source = Path(request.repo_path).expanduser().resolve()
    try:
        async with git_ops.worktree(source, branch, request.base_branch) as (path, _):
            files = await git_ops.tracked_files(path)
            before = await run_tests(path, source, files, request.test_command, router.settings.test_timeout_seconds)
            job = Job(request, router, path, source, before, notify)
            state = await build_workflow().ainvoke({}, {"recursion_limit": 60}, context=job)
            diff = await git_ops.diff(path)
            if not diff:
                raise AgentError("The model changed nothing.")
            await git_ops.commit(path, state["summary"].title)
    except (git_ops.GitError, repo.PathError, ModelError, UnicodeDecodeError) as error:
        raise AgentError(str(error)) from error
    return RunResult(
        branch=branch,
        diff=diff,
        tests=state["check"].result,
        repairs=state.get("repairs", 0),
        plan=state["plan"].to_markdown(),
        checklist=state["checklist"].to_markdown(state["done"]),
        test_log=state["check"].log,
        summary=_write_up(state["summary"], _test_line(before, state["check"])),
        tokens=router.tokens,
    )
