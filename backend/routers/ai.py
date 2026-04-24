from fastapi import APIRouter

from backend import ai

router = APIRouter(prefix="/api/ai")


@router.post("/ping")
async def ping():
    response = await ai.chat([{"role": "user", "content": "What is 2+2?"}])
    return {"response": response}
