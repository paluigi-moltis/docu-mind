"""Routes package."""

from docu_mind.routes.api import router as api_router
from docu_mind.routes.pages import router as pages_router

__all__ = ["api_router", "pages_router"]
