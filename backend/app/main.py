from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import auth, commerce
from app.core.errors import DomainError
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed()
    yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(commerce.router)


@app.exception_handler(DomainError)
async def domain_error(_: Request, exc: DomainError):
    return JSONResponse({"error": exc.as_dict()}, status_code=exc.status)


@app.get("/health")
def health():
    return {"ok": True}
