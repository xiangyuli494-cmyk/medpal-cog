"""OpenAI-compatible local MiniLM service; weights are configured outside the package."""

from __future__ import annotations

import os

import torch
import uvicorn
from fastapi import FastAPI, HTTPException
from transformers import AutoModel, AutoTokenizer

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
model_path = os.environ.get("MEDPAL_EMBEDDING_MODEL", MODEL_ID)
options = {"local_files_only": os.environ.get("MEDPAL_MODEL_OFFLINE", "1") == "1"}
if model_path == MODEL_ID:
    options["revision"] = os.environ.get("MEDPAL_MODEL_REVISION", REVISION)
torch.set_num_threads(int(os.environ.get("MEDPAL_CPU_THREADS", "2")))
tokenizer = AutoTokenizer.from_pretrained(model_path, **options)
model = AutoModel.from_pretrained(model_path, **options).eval()
app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True, "model": MODEL_ID, "dimensions": 384, "max_wordpieces": 256}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "all-MiniLM-L6-v2", "object": "model"}]}


@app.post("/v1/embeddings")
def embeddings(body: dict):
    values = body.get("input", [])
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list) or not values:
        raise HTTPException(status_code=400, detail="non-empty input is required")
    if isinstance(values[0], int):
        values = [values]
    values = [tokenizer.decode(x) if isinstance(x, list) else str(x) for x in values]
    inputs = tokenizer(values, padding=True, truncation=True, max_length=256, return_tensors="pt")
    with torch.inference_mode():
        state = model(**inputs).last_hidden_state
        mask = inputs["attention_mask"].unsqueeze(-1)
        mean = (state * mask).sum(1) / mask.sum(1).clamp(min=1)
        vectors = torch.nn.functional.normalize(mean, p=2, dim=1).tolist()
    count = int(inputs["attention_mask"].sum())
    return {
        "object": "list",
        "model": "all-MiniLM-L6-v2",
        "data": [
            {"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)
        ],
        "usage": {"prompt_tokens": count, "total_tokens": count},
    }


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("MEDPAL_EMBEDDING_HOST", "0.0.0.0"), port=8092)
