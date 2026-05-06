from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base
from routes import doctors, patients, auth as auth_router, appointments, billings, reports
from logging_config import logger
import time
from typing import Dict
from datetime import datetime, timedelta

# Initialize Database - Since models changed, drop and recreate
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

from database import SessionLocal
import models, auth

app = FastAPI(
    title="Healthcare Management System API",
    description="API for managing doctors, patients, and appointments with role-based access",
    version="1.1.0",
)

@app.on_event("startup")
def create_default_admin():
    db = SessionLocal()
    try:
        admin_email = "admin@example.com"
        admin = db.query(models.User).filter(models.User.email == admin_email).first()
        if not admin:
            admin_user = models.User(
                email=admin_email,
                hashed_password=auth.get_password_hash("adminpass"),
                role=models.Role.admin
            )
            db.add(admin_user)
            db.commit()
            logger.info("Default admin user created: admin@example.com / adminpass")
    finally:
        db.close()


# CORS configuration
origins = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:8080",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Basic Rate Limiting Middleware ---
class RateLimiter:
    def __init__(self, requests_per_minute: int):
        self.requests_per_minute = requests_per_minute
        self.clients: Dict[str, list] = {}

    def is_allowed(self, ip: str) -> bool:
        now = datetime.now()
        minute_ago = now - timedelta(minutes=1)
        
        if ip not in self.clients:
            self.clients[ip] = []
            
        # Clean up old requests
        self.clients[ip] = [req_time for req_time in self.clients[ip] if req_time > minute_ago]
        
        if len(self.clients[ip]) >= self.requests_per_minute:
            return False
            
        self.clients[ip].append(now)
        return True

limiter = RateLimiter(requests_per_minute=100)

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if not limiter.is_allowed(client_ip):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"error": "Too Many Requests", "details": "Rate limit exceeded. Try again later."}
        )
    return await call_next(request)

# --- Response Time Middleware ---
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    logger.info(f"Path: {request.url.path} Method: {request.method} Time: {process_time:.4f}s")
    return response

# --- Global Exception Handlers ---
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal Server Error", "details": "An unexpected error occurred."}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "Validation Error", "details": exc.errors()}
    )

logger.info("Starting Healthcare Management System API")

app.include_router(auth_router.router, prefix="/api/v1")
app.include_router(doctors.router, prefix="/api/v1")
app.include_router(patients.router, prefix="/api/v1")
app.include_router(appointments.router, prefix="/api/v1")
app.include_router(billings.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {"message": "Welcome to the Healthcare Management System API"}
