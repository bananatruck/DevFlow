"""Start a run, follow it, stop it, read what it made."""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import col, func, select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from src import __version__
from src.agent.workflow import AgentError, run_agent
from src.database import session
from src.database.models import Artifact, Run, now
from src.llm.router import make_router
from src.schemas import Artifacts, FeatureRequest, RunCreate, RunList, RunOut, RunStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
ENDED = [RunStatus.COMPLETED.value, RunStatus.FAILED.value, RunStatus.CANCELLED.value]
_tasks: dict[str, asyncio.Task] = {}


async def _save(run_id: str, artifacts: dict[str, str] | None = None, **values) -> None:
    async with session.make_session() as db:
        await db.exec(update(Run).where(col(Run.run_id) == run_id).values(**values))
        db.add_all(Artifact(run_id=run_id, kind=kind, content=content) for kind, content in (artifacts or {}).items())
        await db.commit()


async def _work(run_id: str, request: RunCreate) -> None:
    async def notify(step: RunStatus) -> None:
        await _save(run_id, status=step.value)

    try:
        result = await run_agent(
            FeatureRequest(
                description=request.feature_request,
                repo_path=request.repo_path,
                base_branch=request.base_branch or None,
                test_command=request.test_command or None,
            ),
            make_router(request.model_profile),
            notify,
        )
    except asyncio.CancelledError:
        await _save(run_id, status=RunStatus.CANCELLED.value, ended_at=now())
    except AgentError as error:
        await _save(run_id, status=RunStatus.FAILED.value, message=str(error), ended_at=now())
    except Exception:
        logger.exception("Run %s", run_id)
        await _save(
            run_id,
            status=RunStatus.FAILED.value,
            message="Something broke. The server log has the details.",
            ended_at=now(),
        )
    else:
        artifacts = {kind: getattr(result, kind) for kind in Artifacts.model_fields}
        await _save(
            run_id,
            artifacts,
            status=RunStatus.COMPLETED.value,
            branch=result.branch,
            tests=result.tests,
            ended_at=now(),
        )


async def close_unfinished() -> None:
    """Runs live in this process. Whatever a stopped server left unfinished will not go on."""
    async with session.make_session() as db:
        await db.exec(
            update(Run)
            .where(col(Run.status).not_in(ENDED))
            .values(status=RunStatus.FAILED.value, message="The server stopped during this run.", ended_at=now())
        )
        await db.commit()


async def _find(run_id: str, db: AsyncSession = Depends(session.get_db)) -> Run:
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@router.post("/runs", response_model=RunOut, status_code=status.HTTP_202_ACCEPTED)
async def create_run(request: RunCreate, db: AsyncSession = Depends(session.get_db)) -> Run:
    run = Run(feature_request=request.feature_request, repo_path=request.repo_path)
    db.add(run)
    await db.commit()
    task = asyncio.create_task(_work(run.run_id, request))
    _tasks[run.run_id] = task
    task.add_done_callback(lambda _: _tasks.pop(run.run_id, None))
    return run


@router.get("/runs", response_model=RunList)
async def list_runs(
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: AsyncSession = Depends(session.get_db)
):
    total = (await db.exec(select(func.count()).select_from(Run))).one()
    runs = (await db.exec(select(Run).order_by(col(Run.created_at).desc()).offset(offset).limit(limit))).all()
    return {"total": total, "runs": runs}


@router.get("/runs/{run_id}", response_model=RunOut)
async def get_run(run: Run = Depends(_find)) -> Run:
    return run


@router.get("/runs/{run_id}/artifacts", response_model=Artifacts)
async def get_artifacts(run: Run = Depends(_find), db: AsyncSession = Depends(session.get_db)):
    found = (await db.exec(select(Artifact).where(Artifact.run_id == run.run_id))).all()
    return {artifact.kind: artifact.content for artifact in found}


@router.delete("/runs/{run_id}")
async def cancel_run(run: Run = Depends(_find)) -> dict[str, str]:
    task = _tasks.get(run.run_id)
    if not task:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This run is not running")
    task.cancel()
    await asyncio.wait([task])
    return {"run_id": run.run_id, "status": RunStatus.CANCELLED.value}
