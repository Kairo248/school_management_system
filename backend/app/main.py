from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, classes, registers, students, teachers, terms, wallets
from app.core.config import settings

app = FastAPI(title=settings.app_name)

# Browser CORS: explicit list + any https://*.onrender.com frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.onrender\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print(
    "CORS allow_origins=",
    settings.cors_origin_list,
    "allow_origin_regex=https://*.onrender.com",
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
        "cors_origins": settings.cors_origin_list,
    }
