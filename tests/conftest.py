"""A throwaway git repository, and a stand-in for the model that gives fixed answers."""

import json
import subprocess

import httpx
import pytest

from src.config import Settings
from src.llm.router import ModelRouter

ENV = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


@pytest.fixture(autouse=True)
def git_identity(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def git():
    def run(repo, *args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

    return run


@pytest.fixture
def repo(tmp_path, git):
    path = tmp_path / "project"
    (path / "tests").mkdir(parents=True)
    (path / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (path / "tests" / "test_calc.py").write_text(
        "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent.parent))\n"
        "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    )
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "Start")
    return path


PLAN = {
    "title": "Add subtract",
    "problem_statement": "calc cannot subtract",
    "proposed_approach": "Add a function",
    "affected_files": ["calc.py"],
    "estimated_complexity": "low",
    "risks": [],
}
CHECKLIST = {
    "items": [{"id": "1", "description": "Add subtract", "file_path": "calc.py", "action": "modify"}],
    "test_strategy": "Run pytest",
}
GOOD = "def add(a, b):\n    return a + b\n\n\ndef subtract(a, b):\n    return a - b\n"
BROKEN = "def add(a, b):\n    return a - b\n"
SUMMARY = {
    "title": "Add subtract",
    "description": "calc can subtract now",
    "verification_steps": ["Run pytest"],
    "risk_notes": [],
}


class FakeModel:
    """Answers in order, by step. The last answer for a step repeats."""

    def __init__(self, **answers):
        self.answers = {
            "PLAN": [PLAN],
            "CHECKLIST": [CHECKLIST],
            "EXECUTE": [{"file_path": "calc.py", "new_content": GOOD}],
            "REPAIR": [{"file_path": "calc.py", "new_content": GOOD}],
            "SUMMARY": [SUMMARY],
            **answers,
        }
        self.requests = []

    def steps(self):
        return [step for step, _ in self.requests]

    def handle(self, request):
        body = json.loads(request.content)
        step = body["messages"][0]["content"].rsplit("Step: ", 1)[1]
        self.requests.append((step, {"url": str(request.url), **body}))
        answers = self.answers[step]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, int):
            return httpx.Response(answer, json={"error": {"message": "no"}})
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": text}, "finish_reason": "stop"}], "usage": {"total_tokens": 10}},
        )

    def router(self, profile="default", **settings):
        config = Settings(_env_file=None, **{"deepseek_api_key": "test", "kimi_api_key": "", **settings})
        return ModelRouter(config, profile, httpx.MockTransport(self.handle))


@pytest.fixture
def model():
    return FakeModel
