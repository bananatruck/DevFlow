# DevFlow v1

One loop: a feature request in; a branch, a patch and a test result out.

That is the whole product. Everything in this repository serves that loop or does not belong in v1.

```
plan → checklist → execute → validate → summary
                    ↺ per file  ↓   ↑
                               repair
```

The loop is `apps/api/src/agent/workflow.py`. The command line, the server and the dashboard are three ways to start it.

## Not in v1

- Memory or retrieval over a codebase
- Accounts, a queue, a hosted version
- Pushing, or opening pull requests
- A real sandbox for the tests

## Done when

You can paste a feature request for a real repository and show someone the three artifacts without editing them first.

The loop does this with fixed answers standing in for the model (`devflow --demo`, and the tests). It has not been measured with a live model on real repositories. That is the next step, and until then this is a working loop, not a proven one.
