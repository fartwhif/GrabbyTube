"""GrabbyTube - YouTube to MP3 web app."""
import logging
import os
import re as _re
from contextlib import asynccontextmanager
from hmac import compare_digest

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from db import init_db, get_config
from api.routes import router, start_worker
import tunester

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("grabbytube")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("GrabbyTube starting up...")
    init_db()
    persisted_ua = get_config("user_agent")
    if persisted_ua and "GRABBY_USER_AGENT" not in os.environ:
        settings.user_agent = persisted_ua
        logger.info("User agent restored from database")
    # A batch left running when this process went away comes back: its queue
    # list is re-shown and its unfinished tracks keep tuning (tunester.restore).
    # Needs the event loop, so it happens here rather than at import time.
    resumed = tunester.restore()
    if resumed:
        logger.info(f"Tunester batch resumed: {resumed} track(s) still queued")
    start_worker()
    logger.info(f"Output directory: {settings.output_path}")
    yield
    logger.info("GrabbyTube shutting down")


app = FastAPI(title="GrabbyTube", lifespan=lifespan)

# Guarded endpoints require a shared secret (X-Grabby-Token header) when
# GRABBY_API_TOKEN is set. Protects the public API (grabbytube.example.com) from
# arbitrary track deletion / name rewrites / library-wide flag resets; DrivePod
# sends the same token from its .env.
PROTECTED_DELETE_PATHS = (
    "/tracks/",          # DELETE /tracks/{video_id}, POST /tracks/batch-delete
    "/jobs",             # DELETE /jobs, /jobs/all
)
PROTECTED_POST_PATHS = (
    "/tracks/batch-delete",
    "/tracks/clear-tuned",       # library-wide tuned-flag reset
    "/tracks/reset-source",      # replaces library audio with re-fetched source
    "/tracks/tunester/clear",    # cancels a running tunester batch
)
# POST /tracks/{video_id}/meta rewrites that track's MP3 tags, item JSON and
# catalog entry, so it is guarded like the destructive paths. Regex instead of
# a prefix: "/tracks/" would also catch POST /tracks/tunester (a run request).
_PROTECTED_POST_TRACK_META = _re.compile(r"^/tracks/[^/]+/meta$")
# POST /tracks/{video_id}/sources makes one cached candidate this track's audio
# (a manual override of a tuning verdict): the same class of change - library
# audio gets replaced - so the same token. The GET on that path is a read and
# stays unguarded.
_PROTECTED_POST_TRACK_SOURCES = _re.compile(r"^/tracks/[^/]+/sources$")


@app.middleware("http")
async def verify_guarded_token(request: Request, call_next):
    path = request.url.path
    is_destructive = (
        request.method == "DELETE" and path.startswith(PROTECTED_DELETE_PATHS)
    ) or (request.method == "POST" and (path in PROTECTED_POST_PATHS
                                        or _PROTECTED_POST_TRACK_META.match(path)
                                        or _PROTECTED_POST_TRACK_SOURCES.match(path)))
    if is_destructive and settings.api_token and not compare_digest(request.headers.get("x-grabby-token", ""), settings.api_token):
        return JSONResponse(status_code=401, content={"detail": "Invalid or missing token"})
    return await call_next(request)


app.include_router(router)
app.mount("/static", StaticFiles(directory="static", html=True), name="static")


@app.get("/")
async def serve_index():
    return FileResponse("static/index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )
