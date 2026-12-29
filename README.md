# DevFlow

Give it a feature request and a git repository. It gives back a branch, a patch and a test result.

[Project page, with a whole run](https://bananatruck.github.io/DevFlow/)

```
plan → checklist → execute → validate → summary
                    ↺ per file  ↓   ↑
                               repair
```

It plans the change, writes it file by file, runs your tests, and sends a failure back to the model to fix, at most twice. The loop is a [LangGraph](https://github.com/langchain-ai/langgraph) graph in [`workflow.py`](apps/api/src/agent/workflow.py). The models are DeepSeek or Kimi, with your own key.

![A finished run in the dashboard, showing the patch](docs/patch.png)

## Try it without a key

You need Python 3.12 or newer and git.

```bash
git clone https://github.com/bananatruck/DevFlow.git
cd DevFlow
python3 -m venv .venv
. .venv/bin/activate
pip install -e apps/api
devflow --demo
```

The demo makes a small repository and runs the loop on it. The model's answers are fixed, and one of them has a mistake. The rest is real: the branch, the test that finds the mistake, the repair and the commit. The picture above is that run.

## Use it on your own code

```bash
cp .env.example .env     # then add DEEPSEEK_API_KEY or KIMI_API_KEY
devflow "Add a retry limit to the webhook sender" --repo ~/code/my-app
```

| Option | What it does |
|---|---|
| `--base next` | Start from this branch, not the one you are on |
| `--test "npm test"` | How to run the tests. Without it, pytest runs if there are Python tests |
| `--profile fast` | Use the cheaper model for everything. `quality` uses the stronger one for everything |
| `--patch out.patch` | Write the patch to a file as well |

## Dashboard

Two shells, and Node 22:

```bash
devflow-server
```

```bash
npm install
npm run dev
```

Open http://localhost:3000. You can start a run, watch the steps, cancel it, and read the patch, the test output and the plan.

## What it does to your repository

It works in a separate [worktree](https://git-scm.com/docs/git-worktree) in a temporary folder. Your files, your branch and your uncommitted changes stay as they are. A finished run adds one branch, `devflow/...`, with one commit. A run that fails or is cancelled leaves nothing. It never pushes.

If the tests failed before the change, the summary says so. If there are no tests, it says that none were run. That line comes from the run, not from the model.

## Before you use it

- **It runs code that a model wrote.** Your tests run on your computer with your rights. There is a time limit, and your keys are kept out of their environment, but it is not a sandbox. Use it on code you could run anyway.
- **It sends code out.** File names, the names of functions and classes, the files it changes and the test output go to DeepSeek or Kimi. The agent sends nothing anywhere else. The dashboard's framework, Next.js, sends its own anonymous usage data while you develop. Set `NEXT_TELEMETRY_DISABLED=1` to stop that.
- **There is no login.** The server answers only to this computer. Do not put it on a network.
- Runs started from the dashboard are kept in `devflow.db` in this folder. Delete the file to delete them.

## Limits

- It has not been measured with a live model on real repositories. The tests and the demo use fixed answers.
- A worktree has no `node_modules` or other untracked files. A Python project's own `.venv` or `venv` is used. Other projects need a test command that works in a fresh checkout.
- One file per step, at most 20 steps, no file above 200 KB.
- It is not tested on Windows.

## Tests

```bash
pip install -e "apps/api[dev]"
python -m pytest -q
```

## License

[MIT](LICENSE)
