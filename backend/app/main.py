from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import admin, attendance, auth, leaves, notifications, reports

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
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

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(attendance.router)
app.include_router(leaves.router)
app.include_router(reports.router)
app.include_router(notifications.router)


@app.get("/")
def root():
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
