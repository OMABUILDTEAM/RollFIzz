from fastapi import APIRouter

from app.api.v1.routes import admin, me

api_router = APIRouter()
api_router.include_router(me.router)
api_router.include_router(admin.router)
