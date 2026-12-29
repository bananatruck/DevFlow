"""The local server behind the dashboard."""

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src import __version__
from src.api.routes import close_unfinished, router
from src.config import get_settings
from src.database import session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await session.connect(settings.database_url)
    await close_unfinished()
    yield
    await session.close()


app = FastAPI(title="DevFlow", version=__version__, lifespan=lifespan)
# There is no login and a run executes code, so no other website may reach this server,
# neither from a page nor through a domain name that points here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.include_router(router)


def serve() -> None:
    uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    serve()
