"""API 路由模块"""

from backend.app.routers.chat import router as chat_router
from backend.app.routers.upload import router as upload_router
from backend.app.routers.skills import router as skills_router
from backend.app.routers.memory import router as memory_router

__all__ = ["chat_router", "upload_router", "skills_router", "memory_router"]
