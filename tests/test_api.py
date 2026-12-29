"""The server and the command line, over the same loop."""

import asyncio

import httpx
import pytest

from src.api import main, routes
from src.cli import main as cli
from src.database import session


@pytest.fixture
async def api(tmp_path, monkeypatch, model):
    await session.connect(f"sqlite+aiosqlite:///{tmp_path}/devflow.db")
    monkeypatch.setattr(routes, "make_router", lambda profile: model().router(profile))
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        yield client
    await session.close()


async def finished(api, run_id):
    for _ in range(200):
        run = (await api.get(f"/api/runs/{run_id}")).json()
        if run["status"] in ("completed", "failed", "cancelled"):
            return run
        await asyncio.sleep(0.05)
    raise AssertionError(run)


async def test_a_run_from_start_to_artifacts(api, repo):
    answer = await api.post("/api/runs", json={"feature_request": "Add subtract", "repo_path": str(repo)})
    assert answer.status_code == 202
    run = await finished(api, answer.json()["run_id"])
    assert (run["status"], run["tests"]) == ("completed", "passed")
    assert run["branch"].startswith("devflow/")
    artifacts = (await api.get(f"/api/runs/{run['run_id']}/artifacts")).json()
    assert "+def subtract" in artifacts["diff"]
    assert set(artifacts) == {"plan", "checklist", "diff", "test_log", "summary"}
    listed = (await api.get("/api/runs")).json()
    assert (listed["total"], listed["runs"][0]["feature_request"]) == (1, "Add subtract")


async def test_a_failed_run_says_why(api, tmp_path):
    run_id = (await api.post("/api/runs", json={"feature_request": "x", "repo_path": str(tmp_path)})).json()["run_id"]
    run = await finished(api, run_id)
    assert run["status"] == "failed" and "not a git repository" in run["message"]


async def test_cancel_stops_the_work(api, repo, git):
    body = {"feature_request": "x", "repo_path": str(repo), "test_command": "sleep 30"}
    run_id = (await api.post("/api/runs", json=body)).json()["run_id"]
    await asyncio.sleep(0.3)
    assert (await api.delete(f"/api/runs/{run_id}")).status_code == 200
    assert (await finished(api, run_id))["status"] == "cancelled"
    assert git(repo, "branch") == "* main"
    assert (await api.delete(f"/api/runs/{run_id}")).status_code == 400


async def test_runs_cut_off_by_a_restart_are_not_left_running(api, repo):
    run_id = (
        await api.post("/api/runs", json={"feature_request": "x", "repo_path": str(repo), "test_command": "sleep 30"})
    ).json()["run_id"]
    await routes.close_unfinished()
    assert (await api.get(f"/api/runs/{run_id}")).json()["status"] == "failed"
    await api.delete(f"/api/runs/{run_id}")


async def test_an_unknown_run_is_a_404(api):
    assert (await api.get("/api/runs/nope")).status_code == 404


async def test_other_hosts_are_refused(api):
    assert (await api.get("/api/health", headers={"Host": "evil.example"})).status_code == 400


def test_the_command_line(repo, tmp_path, model, monkeypatch, capsys):
    monkeypatch.setattr("src.cli.make_router", lambda profile: model().router(profile))
    patch = tmp_path / "out.patch"
    assert cli(["Add subtract", "--repo", str(repo), "--patch", str(patch)]) == 0
    assert "devflow/" in capsys.readouterr().out
    assert "+def subtract" in patch.read_text()


def test_the_command_line_reports_a_failure(tmp_path, model, monkeypatch, capsys):
    monkeypatch.setattr("src.cli.make_router", lambda profile: model().router(profile))
    assert cli(["x", "--repo", str(tmp_path)]) == 1
    assert "not a git repository" in capsys.readouterr().err


def test_the_demo_needs_no_key_and_shows_a_repair(monkeypatch, capsys, tmp_path):
    for name in ("DEEPSEEK_API_KEY", "KIMI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    assert cli(["--demo"]) == 0
    out = capsys.readouterr().out
    assert "fixed answers" in out
    assert "· repairing" in out and "Tests: passed." in out


def test_the_command_line_needs_a_request(capsys):
    with pytest.raises(SystemExit):
        cli([])
