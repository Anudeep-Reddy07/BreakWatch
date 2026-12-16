from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import manifests, packages

app = FastAPI(title="BreakWatch")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(packages.router)
app.include_router(manifests.router)
