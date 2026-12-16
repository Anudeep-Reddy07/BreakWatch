from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.packages import router

app = FastAPI(title="BreakWatch")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)
