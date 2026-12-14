"""FastAPI application entry point."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin import mount_admin
from app.config import settings
from app.frontend import mount_frontend
from app.routers import admin_api, auth, chat, community, therapist, users, wellness

app = FastAPI(title="Uns API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, users, chat, wellness, community, therapist, admin_api):
    app.include_router(r.router)

mount_admin(app)  # SQLAdmin panel at /admin


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}


# Must be last: its catch-all route answers every path not matched above.
mount_frontend(app, Path(settings.frontend_dist))
