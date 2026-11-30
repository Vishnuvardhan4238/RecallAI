from fastapi import APIRouter

from app.api.routes import health, records, upload, intelligence, dialogue, memory, knowledge, proactive

router = APIRouter()
router.include_router(health.router)
router.include_router(upload.router)
router.include_router(records.router)
router.include_router(intelligence.router)
router.include_router(dialogue.router)
router.include_router(memory.router)
router.include_router(knowledge.router)
router.include_router(proactive.router)
