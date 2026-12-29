"""FastAPI application entrypoint for PrismPM."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import APP_NAME
from backend.routes import agent, auth_routes, documents, features, feedback
from database.connection import init_db

app = FastAPI(
    title=f"{APP_NAME} — AI Product Manager Copilot API",
    description="Evidence-grounded Product Manager Copilot with workspace isolation, RAG, LangGraph agents, and human-in-the-loop prioritization.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok", "app": APP_NAME}


app.include_router(auth_routes.router)
app.include_router(feedback.router)
app.include_router(features.router)
app.include_router(documents.router)
app.include_router(agent.router)
