from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine
from . import models  # noqa: F401  确保建表
from .routers import cooperations, benefits, agreements, misc


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="EVT-02 合作资源与权益", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok", "service": "evt02-backend"}


app.include_router(cooperations.router)
app.include_router(benefits.router)
app.include_router(agreements.router)
app.include_router(misc.router)
