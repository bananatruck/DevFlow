"""One request in; a branch, a patch and a test result out."""

import pytest

from conftest import BROKEN, GOOD
from src.agent.workflow import AgentError, build_workflow, run_agent
from src.schemas import FeatureRequest


def request(repo, **over):
    return FeatureRequest(description="Add a subtract function", repo_path=str(repo), **over)


async def test_a_request_becomes_a_branch_a_patch_and_a_test_result(repo, git, model):
    result = await run_agent(request(repo), model().router())
    assert result.tests == "passed"
    assert git(repo, "show", f"{result.branch}:calc.py") + "\n" == GOOD
    assert "+def subtract(a, b):" in result.diff
    assert "1 passed" in result.test_log
    assert "calc can subtract now" in result.summary
    assert result.plan.startswith("# Add subtract") and "[x]" in result.checklist


async def test_your_own_checkout_is_not_touched(repo, git, model):
    (repo / "calc.py").write_text("half-finished work\n")
    (repo / "notes.txt").write_text("mine\n")
    await run_agent(request(repo), model().router())
    assert git(repo, "branch", "--show-current") == "main"
    assert (repo / "calc.py").read_text() == "half-finished work\n"
    assert git(repo, "worktree", "list").count("\n") == 0


async def test_only_the_changed_files_are_committed(repo, git, model):
    result = await run_agent(request(repo), model().router())
    assert git(repo, "diff", "--name-only", "main", result.branch) == "calc.py"


async def test_new_files_are_in_the_patch(repo, model):
    checklist = {
        "items": [{"id": "1", "description": "New", "file_path": "pkg/new.py", "action": "create"}],
        "test_strategy": "",
    }
    fake = model(CHECKLIST=[checklist], EXECUTE=[{"file_path": "pkg/new.py", "new_content": "VALUE = 1\n"}])
    assert "+VALUE = 1" in (await run_agent(request(repo), fake.router())).diff


async def test_a_file_can_be_deleted(repo, git, model):
    checklist = {
        "items": [{"id": "1", "description": "Drop", "file_path": "tests/test_calc.py", "action": "delete"}],
        "test_strategy": "",
    }
    fake = model(CHECKLIST=[checklist])
    result = await run_agent(request(repo), fake.router())
    assert "tests/test_calc.py" not in git(repo, "ls-tree", "-r", "--name-only", result.branch)
    assert "EXECUTE" not in fake.steps()


async def test_a_failing_test_goes_back_to_the_model(repo, model):
    fake = model(EXECUTE=[{"file_path": "calc.py", "new_content": BROKEN}])
    result = await run_agent(request(repo), fake.router())
    assert fake.steps() == ["PLAN", "CHECKLIST", "EXECUTE", "REPAIR", "SUMMARY"]
    repair = fake.requests[3][1]["messages"][-1]["content"]
    assert "assert -1 == 3" in repair
    assert (result.tests, result.repairs) == ("passed", 1)


async def test_repair_gives_up_and_says_so(repo, model):
    bad = {"file_path": "calc.py", "new_content": BROKEN}
    fake = model(EXECUTE=[bad], REPAIR=[bad])
    result = await run_agent(request(repo), fake.router())
    assert fake.steps().count("REPAIR") == 2
    assert result.tests == "failed"
    assert "Tests: failed" in result.summary


async def test_tests_that_failed_before_are_not_blamed_on_the_change(repo, git, model):
    (repo / "tests" / "test_old.py").write_text("def test_old():\n    assert False\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Broken already")
    fake = model()
    result = await run_agent(request(repo), fake.router())
    assert result.tests == "failed"
    assert "failed before the change too" in result.summary


async def test_no_tests_is_not_a_pass(repo, git, model):
    git(repo, "rm", "-qr", "tests")
    git(repo, "commit", "-qm", "No tests")
    result = await run_agent(request(repo), model().router())
    assert result.tests == "none"
    assert "no tests were run" in result.summary.lower()


async def test_a_test_command_can_be_given(repo, model):
    result = await run_agent(request(repo, test_command="grep -q subtract calc.py"), model().router())
    assert result.tests == "passed"


async def test_a_hanging_test_is_stopped(repo, model, monkeypatch):
    router = model().router()
    router.settings.test_timeout_seconds = 1
    result = await run_agent(request(repo, test_command="sleep 30"), router)
    assert result.tests == "failed"
    assert "stopped after 1 second" in result.test_log


async def test_tests_do_not_see_your_keys(repo, model, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret-value")
    result = await run_agent(request(repo, test_command="env"), model().router())
    assert "secret-value" not in result.test_log


@pytest.mark.parametrize("path", ["../outside.py", "/etc/passwd", ".git/hooks/pre-commit", "link/x.py"])
async def test_the_model_cannot_write_outside_the_project(repo, git, model, path, tmp_path):
    (repo / "link").symlink_to(tmp_path)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Link")
    fake = model(EXECUTE=[{"file_path": path, "new_content": "x"}])
    with pytest.raises(AgentError, match="outside the project"):
        await run_agent(request(repo), fake.router())
    assert git(repo, "branch", "--list", "devflow/*") == ""
    assert not (tmp_path / "x.py").exists()


async def test_a_failed_run_leaves_nothing_behind(repo, git, model):
    with pytest.raises(AgentError):
        await run_agent(request(repo), model(PLAN=[500]).router())
    assert git(repo, "branch") == "* main"
    assert git(repo, "worktree", "list").count("\n") == 0


async def test_the_base_branch_is_used(repo, git, model):
    git(repo, "checkout", "-qb", "next")
    (repo / "next.txt").write_text("x")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Next")
    git(repo, "checkout", "-q", "main")
    result = await run_agent(request(repo, base_branch="next"), model().router())
    assert "next.txt" in git(repo, "ls-tree", "--name-only", result.branch)


async def test_a_folder_without_git_is_refused(tmp_path, model):
    with pytest.raises(AgentError, match="not a git repository"):
        await run_agent(request(tmp_path), model().router())


async def test_an_unknown_base_branch_is_refused(repo, model):
    with pytest.raises(AgentError, match="nope"):
        await run_agent(request(repo, base_branch="nope"), model().router())


def test_the_graph_has_the_documented_steps():
    nodes = set(build_workflow().get_graph().nodes) - {"__start__", "__end__"}
    assert nodes == {"plan", "checklist", "execute", "validate", "repair", "summary"}
