"""
devflow --demo: one run without a model key.

The model's answers are fixed and written below, one of them with a mistake. The rest is
real: the repository, the worktree, the test runs, the failing test and the commit.
"""

import json
import subprocess
import tempfile
from pathlib import Path

import httpx

from src.config import Settings
from src.llm.router import ModelRouter

REQUEST = "Try a failed delivery again, at most three times in all"

FILES = {
    "deliver.py": '''"""Sends webhook events."""


def deliver(send, event):
    """Send one event. True when the other side took it."""
    return send(event) == 200
''',
    "test_deliver.py": """from deliver import deliver


def test_a_good_delivery():
    assert deliver(lambda event: 200, {"id": 1})


def test_a_refused_delivery():
    assert not deliver(lambda event: 500, {"id": 1})
""",
}

# range(1, attempts) runs twice, not three times. The new test finds that.
WRONG = '''"""Sends webhook events."""


def deliver(send, event, attempts=3):
    """Send one event, trying again when it fails. True when the other side took it."""
    for _ in range(1, attempts):
        if send(event) == 200:
            return True
    return False
'''

NEW_TEST = (
    FILES["test_deliver.py"]
    + """

def test_the_third_attempt_can_still_succeed():
    answers = iter([500, 500, 200])
    assert deliver(lambda event: next(answers), {"id": 1})


def test_it_stops_after_three_attempts():
    calls = []
    assert not deliver(lambda event: calls.append(event) or 500, {"id": 1})
    assert len(calls) == 3
"""
)

ANSWERS = {
    "PLAN": [
        {
            "title": "Retry failed deliveries",
            "problem_statement": "deliver() sends an event once. When that fails, the event is lost.",
            "proposed_approach": "Loop up to three times in deliver() and stop at the first success.",
            "affected_files": ["deliver.py", "test_deliver.py"],
            "estimated_complexity": "low",
            "risks": ["There is no pause between attempts."],
        }
    ],
    "CHECKLIST": [
        {
            "items": [
                {"description": "Try up to three times", "file_path": "deliver.py", "action": "modify"},
                {
                    "description": "Cover the third attempt and the limit",
                    "file_path": "test_deliver.py",
                    "action": "modify",
                },
            ],
            "test_strategy": "Run pytest.",
        }
    ],
    "EXECUTE": [
        {"file_path": "deliver.py", "new_content": WRONG},
        {"file_path": "test_deliver.py", "new_content": NEW_TEST},
    ],
    "REPAIR": [{"file_path": "deliver.py", "new_content": WRONG.replace("range(1, attempts)", "range(attempts)")}],
    "SUMMARY": [
        {
            "title": "Retry failed deliveries",
            "description": "deliver() now tries an event up to three times and stops at the first success.",
            "verification_steps": ["Run pytest"],
            "risk_notes": ["Attempts follow each other without a pause."],
        }
    ],
}


def make_repo() -> Path:
    repo = Path(tempfile.mkdtemp(prefix="devflow-demo-")) / "webhooks"
    repo.mkdir()
    for name, text in FILES.items():
        (repo / name).write_text(text, encoding="utf-8")
    who = {"user.name": "DevFlow demo", "user.email": "demo@localhost", "commit.gpgsign": "false"}
    for command in (
        ["init", "-q", "-b", "main"],
        *(["config", key, value] for key, value in who.items()),
        ["add", "-A"],
        ["commit", "-qm", "Send webhook events"],
    ):
        subprocess.run(["git", *command], cwd=repo, check=True)
    return repo


def make_router() -> ModelRouter:
    left = {step: list(answers) for step, answers in ANSWERS.items()}

    def answer(request: httpx.Request) -> httpx.Response:
        step = json.loads(request.content)["messages"][0]["content"].rsplit("Step: ", 1)[1]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(left[step].pop(0))}}]})

    settings = Settings(_env_file=None, deepseek_api_key="not-used", kimi_api_key="")
    return ModelRouter(settings, transport=httpx.MockTransport(answer))
