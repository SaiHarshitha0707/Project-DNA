from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .config import settings
from .database import Base, get_engine, get_session_local
from .routes import (
    auth,
    borrow_requests,
    categories,
    components,
    dashboard,
    history,
    notifications,
    smart_finder,
    users,
)
from .services.seed_service import ensure_initial_admin_from_env, seed_catalog

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize schema tables, baseline catalog, and optional env-configured admin."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    session_factory = get_session_local()
    with session_factory() as db:
        seed_catalog(db)
        ensure_initial_admin_from_env(db)
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

# Enable CORS only for explicitly configured origins (e.g. local dev)
cors_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if settings.environment != "production" and cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
elif cors_origins and settings.environment == "production":
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Return safe JSON errors without leaking stack traces or DB credentials."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again later."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint verifying FastAPI and MySQL database connectivity."""
    try:
        session_factory = get_session_local()
        with session_factory() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "service": settings.app_name}
    except Exception:
        logger.exception("Health check database ping failed.")
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "disconnected"},
        )


# Register API routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(categories.router)
app.include_router(components.router)
app.include_router(borrow_requests.router)
app.include_router(history.router)
app.include_router(dashboard.router)
app.include_router(notifications.router)
app.include_router(smart_finder.router)

# Serve static frontend files on the same public domain
if settings.frontend_dir.exists():
    for subdir in ("css", "js", "images"):
        target = settings.frontend_dir / subdir
        if target.exists():
            app.mount(f"/{subdir}", StaticFiles(directory=str(target)), name=subdir)

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(settings.frontend_dir / "index.html")
