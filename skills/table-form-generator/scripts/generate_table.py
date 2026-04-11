#!/usr/bin/env python3
"""
FastAPI data preprocessing for dynamic tables.
Serves JSON data to /api/tables for React consumption.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from typing import List, Dict

app = FastAPI()

# CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/tables", response_model=List[Dict])
async def get_table_data() -> List[Dict]:
    """Example endpoint for React table data."""
    return [
        {"id": 1, "name": "Item A", "value": 100},
        {"id": 2, "name": "Item B", "value": 200},
    ]

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=10100)