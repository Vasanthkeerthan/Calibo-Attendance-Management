from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import admin, attendance, auth, leaves, notifications, reports

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    openapi_url=None if settings.app_env == "production" else "/openapi.json",
    version="1.0.0",
    description="Role-based Attendance & Leave Tracking System for Calibo AI Academy",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail": "Check the submitted fields and try again."}, status_code=422)


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(attendance.router)
app.include_router(leaves.router)
app.include_router(reports.router)
app.include_router(notifications.router)


@app.get("/")
def root():
    if settings.app_env == "production":
        return {"app": settings.app_name}
    return {
        "app": settings.app_name,
        "status": "running",
        "api_docs": "/docs",
        "frontend_dev_url": "http://localhost:5173",
    }


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": settings.app_name}


def init_db() -> None:
    """Create tables if they do not exist."""
    Base.metadata.create_all(bind=engine)
