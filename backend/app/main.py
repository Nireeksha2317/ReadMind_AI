from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    health,
    books,
    chunks,
    indexing,
    search,
    chat,
)
from app.api.routes import knowledge_agent, cross_book

app = FastAPI(
    title="ReadMind AI",
    description="Intelligent Reading and Knowledge Agent",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health.router)
app.include_router(books.router)
app.include_router(chunks.router)
app.include_router(indexing.router)
app.include_router(search.router)
app.include_router(chat.router)
app.include_router(knowledge_agent.router)
app.include_router(cross_book.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to ReadMind AI!",
        "status": "running",
    }
