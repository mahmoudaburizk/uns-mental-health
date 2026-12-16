"""Serve the built React app from FastAPI, so production is one process on one port.

- /assets/*            hashed JS/CSS bundles from `npm run build`
- other real files     e.g. /favicon.svg
- anything else        index.html, so React Router handles /chat, /mood, ... on refresh
/api/* and /admin/* are matched earlier and never reach this fallback.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        return False                    # dev mode: Vite serves the frontend on :5173
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "admin":                 # SQLAdmin lives at /admin/; without the slash the SPA would 404
            return RedirectResponse("/admin/")
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (dist / path).resolve()
        if path and file.is_file() and dist in file.parents:   # no ../ escapes
            return FileResponse(file)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return True
