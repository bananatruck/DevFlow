"""What each step asks for. Every answer is one JSON object."""

SYSTEM = """You are a careful software engineer working on an existing repository.
Make the smallest change that does what is asked, in the style of the code around it.
Answer with one JSON object and nothing else."""

PLAN = """Plan this change.

## Request
{request}

## Repository
{repo_map}

Answer with:
{{"title": "short", "problem_statement": "what is missing", "proposed_approach": "how you will do it",
"affected_files": ["path"], "estimated_complexity": "low|medium|high", "risks": ["..."]}}"""

CHECKLIST = """Turn this plan into an ordered list of file changes, at most 20. One file per item.
Include a test for new behaviour when the repository has tests.

## Request
{request}

## Plan
{plan}

## Repository
{repo_map}

Answer with:
{{"items": [{{"description": "what changes", "file_path": "path from the repository root",
"action": "create|modify|delete"}}],
"test_strategy": "how to check it"}}"""

EXECUTE = """Do this one item.

## Request
{request}

## Item
{action} {file_path}: {description}

## {file_path} now
{content}

## Changes made so far
{diff}

## Repository
{repo_map}

Answer with the complete new file, not only the changed part:
{{"file_path": "{file_path}", "new_content": "the whole file"}}"""

REPAIR = """The tests fail after your change. Fix the cause in one file. Do not weaken or delete a test to make it pass.

## Request
{request}

## Your change
{diff}

## Test output
{test_log}

## Files you changed, as they are now
{files}

Answer with the complete corrected file:
{{"file_path": "path", "new_content": "the whole file"}}"""

SUMMARY = """Describe this change for a reviewer. Say only what the diff and the test result show.

## Request
{request}

## Diff
{diff}

## Test result
{tests}

Answer with:
{{"title": "short", "description": "what changed and why", "verification_steps": ["..."], "risk_notes": ["..."]}}"""
