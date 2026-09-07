# DevFlow v1

One loop: paste a feature request, get a branch, a patch, and a test summary.

That is the whole product. Everything else in this repository is either in
service of that loop or it does not belong in v1.

## What v1 is

```
feature request
      │
      ▼
 plan → checklist → execute → validate → summary
      │
      ▼
branch + patch + test summary
```

The working code is `apps/api/src/agent/workflow.py`. The API in
`apps/api/src/api/` wraps it. The Next app in `apps/web/` is a dashboard over
the same loop. Tools that already exist and are in the graph: `git_ops`,
`repo`, `sandbox`.

## What v1 is not

These appear in files or in an earlier README. They are not in v1, and they are
not imported by the workflow:

- RAG / pgvector memory
- Redis
- Auth (jose, passlib, Authlib)
- tree-sitter (the repo mapper uses the stdlib `ast` module)

Do not start any of them until the loop above is demoable on a real repository
without a human editing the output.

## How to run the loop

```bash
cd apps/api
pip install -e ".[dev]"
```

The FastAPI app is `src.api.main:app`. The graph is built by
`src.agent.workflow.build_workflow`. A run that needs a live model also needs
`DEEPSEEK_API_KEY` (see `.env.example`).

CI installs that extra and runs `tests/` from the repo root. A test that
`assert True` is not a test; the suite is required to import and compile the
graph.

## Done when

You can paste a feature request for this repo, get a branch, a patch, and a
test summary, and show someone the three artifacts. Until then, this is a
LangGraph prototype with a dashboard shell, not a product.
