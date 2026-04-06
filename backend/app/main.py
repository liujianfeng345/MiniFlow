#!/usr/bin/env python3
"""
MiniFlow 后端入口点
"""

import uvicorn
from fastapi import FastAPI

app = FastAPI(title="MiniFlow API", version="0.1.0")


@app.get("/")
async def root():
    return {"message": "MiniFlow API is running"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
