"""Compatibility entry point for `python api.py`."""

import uvicorn

from backend.app.main import app

__all__ = ["app"]

if __name__ == "__main__":
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8002, reload=False)
