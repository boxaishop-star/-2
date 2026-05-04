from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.db import Base, engine


app = FastAPI(
    title="BusinessHub API",
    description="Система управления бизнесом с ролевой моделью",
    version="0.2.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Роуты
app.include_router(auth_router)


@app.on_event("startup")
async def on_startup():
    """Создание таблиц при старте (для разработки)"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/")
async def root():
    return {"message": "BusinessHub API v0.2.0", "docs": "/docs"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
