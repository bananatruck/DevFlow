# DevFlow

A LangGraph developer-workflow agent: paste a feature request, get a branch, a
patch, and a test summary.

v1 is defined in [`PLAN.md`](PLAN.md). This README describes the code that is
actually in the tree, not the product that was planned around it.

```
plan → checklist → execute → validate → summary
```

The graph lives in `apps/api/src/agent/workflow.py`. The FastAPI app wraps it.
The Next.js app in `apps/web/` is a dashboard over the same loop.

## What is implemented

- LangGraph workflow with those five nodes, plus a retry/repair loop
- Tools: `git_ops`, `repo` (stdlib `ast`, not tree-sitter), `sandbox`
- LLM adapters for DeepSeek and Kimi
- FastAPI routes under `apps/api/src/api/`
- A Next.js dashboard shell

## What is not

An earlier README claimed tree-sitter, RAG, Redis, and auth. None of those are
imported by the workflow. The stub modules that sat next to it (`core`,
`planner`, `executor`, `memory`) have been removed so they cannot be mistaken
for the real graph.

Alembic is in the tree but there is no initial revision, so `alembic upgrade
head` does not do anything yet. Do not add auth or RAG until the loop is
demoable.

## Run

```bash
git clone https://github.com/bananatruck/DevFlow.git
cd DevFlow
cp .env.example .env   # DEEPSEEK_API_KEY is required for a live run

cd apps/api
pip install -e ".[dev]"
python -m uvicorn src.api.main:app --reload
```

Dashboard, in another shell:

```bash
cd apps/web
npm install
npm run dev
```

Full stack: `docker compose -f infra/docker-compose.yml up`.

## Tests

```bash
pip install -e "apps/api[dev]"
PYTHONPATH=apps/api pytest -q tests
```

CI runs that same command. It used to install `devflow_app/`, a directory that
was never committed, so every run failed.

## License

MIT.
