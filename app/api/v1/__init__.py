from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.tickets import router as ticket_router
from app.api.v1.users import router as user_router
from app.api.v1.ai import router as ai_router
from app.api.v1.reports import router as report_router
from app.api.v1.logs import router as log_router

router = APIRouter()

router.include_router(auth_router, prefix="/auth", tags=["auth"])
router.include_router(ticket_router, prefix="/tickets", tags=["tickets"])
router.include_router(user_router, prefix="", tags=["users/departments/roles"])
router.include_router(ai_router, prefix="/ai", tags=["ai"])
router.include_router(report_router, prefix="", tags=["dashboard/reports"])
router.include_router(log_router, prefix="", tags=["logs/notifications"])
