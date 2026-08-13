from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, classes, registers, students, teachers, terms, wallets
from app.core.config import settings

app = FastAPI(title=settings.app_name)

# Allow the Vue dev server to call this API from another origin/port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(auth.router)
app.include_router(teachers.router)
app.include_router(classes.router)
app.include_router(registers.router)
app.include_router(students.router)
app.include_router(wallets.router)
app.include_router(terms.router)


@app.get("/health")
def health_check():
    """
    Public health check — no authentication required.
    """
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }
