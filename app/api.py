"""FastAPI backend exposing the agent over REST."""
import io
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import db
from .agent import ask
from .llm import LLM, get_llm


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Ask Your Data", version="1.0.0", lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/schema")
def schema():
    return db.get_schema()


@app.post("/ask")
def ask_endpoint(req: AskRequest, llm: LLM = Depends(get_llm)):
    return ask(req.question, llm).to_dict()


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a .csv file.")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "File too large (10 MB max).")
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"Could not read CSV: {e}")
    if df.empty:
        raise HTTPException(400, "The CSV has no rows.")
    table = file.filename.rsplit(".", 1)[0]
    return db.load_dataframe(df, table)
