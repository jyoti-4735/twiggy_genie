from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, chat, commerce
from app.core.config import settings
from app.core.errors import DomainError
from app.mcp.server import build_mcp_app
from app.seed import seed


def create_app() -> FastAPI:
    mcp, mcp_app = build_mcp_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        seed()
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
    app.include_router(auth.router)
    app.include_router(commerce.router)
    app.include_router(chat.router)

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError):
        return JSONResponse({"error": exc.as_dict()}, status_code=exc.status)

    @app.get("/health")
    def health():
        return {"ok": True}

    dist = settings.web_dist
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        def web_app():
            return FileResponse(dist / "index.html")

    app.mount("/", mcp_app)  # last, so it only receives what the routes above did not: /mcp
    return app


app = create_app()
