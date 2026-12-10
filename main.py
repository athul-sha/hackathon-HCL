
from fastapi import FastAPI

from adapters.database import init_db
from routers.incidents import router as incidents_router

# Create FastAPI application FIRST
app = FastAPI(
    title="SupplyGuard API",
    description="Autonomous Supply Chain and SLA Disruption Resolver",
    version="1.0.0"
)

# Register incident routes AFTER creating app
app.include_router(incidents_router)


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/")
async def home():
    return {
        "message": "SupplyGuard Backend Running",
        "status": "success"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "application": "SupplyGuard"
    }
