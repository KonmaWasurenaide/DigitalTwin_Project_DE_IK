from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .ml.predictor import predictor
from .routers import auth, locations, simulations, seasonal


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create PostgreSQL tables automatically on startup
    Base.metadata.create_all(bind=engine)
    # Load trained Week 7 Random Forest artifacts into memory
    predictor.load()
    yield


app = FastAPI(
    title="Indoor PM2.5 Digital Twin API",
    description="AI-Enhanced Digital Twin backend for indoor PM2.5 prediction, What-If analysis, and CSV export.",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow React Vite frontend (Phase 4) to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(locations.router)
app.include_router(simulations.router)
app.include_router(seasonal.router)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "models_loaded": predictor.model_a3 is not None}