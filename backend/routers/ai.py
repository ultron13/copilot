import json
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend import ai
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.routers.board import BoardOut, _board_out, _get_user_board

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai")


class PingBody(BaseModel):
    pass


@router.post("/ping")
async def ping():
    response = await ai.chat([{"role": "user", "content": "What is 2+2?"}])
    return {"response": response}


class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, str]] = []


class ChatResponse(BaseModel):
    message: str
    updated_board: BoardOut | None = None


def _build_system_prompt(username: str, board_out: BoardOut) -> str:
    columns_info = json.dumps(board_out.model_dump()["columns"], indent=2)
    return f"""You are an expert Kanban assistant for the user '{username}'.

The user's current board state is:
{columns_info}

You can help the user manage their Kanban board by:
- Creating cards: use action type 'CardCreate' with column_id, title, and optionally details
- Updating cards: use action type 'CardUpdate' with card_id and optionally title/details
- Moving cards: use action type 'CardMove' with card_id, target_column_id, and position
- Deleting cards: use action type 'CardDelete' with card_id
- Renaming columns: use action type 'ColumnRename' with column_id and title

Always respond with a JSON object containing 'message' (your text response) and 'actions' (list of any changes to make).
If no changes are needed, return an empty actions list.
Keep your message helpful and concise."""


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    board_out = _board_out(board)

    system_prompt = _build_system_prompt(username, board_out)
    messages = [
        {"role": "system", "content": system_prompt},
        *body.history,
        {"role": "user", "content": body.message},
    ]

    ai_response = await ai.structured_chat(messages)

    for action in ai_response.actions:
        action_type = type(action).__name__
        match action_type:
            case "CardCreate":
                await _apply_create_card(action, username, db)
            case "CardUpdate":
                await _apply_update_card(action, username, db)
            case "CardMove":
                await _apply_move_card(action, username, db)
            case "CardDelete":
                await _apply_delete_card(action, username, db)
            case "ColumnRename":
                await _apply_rename_column(action, username, db)
            case _:
                log.warning("Unknown action type: %s", action_type)

    db.expire_all()
    refreshed = await _get_user_board(username, db)
    return ChatResponse(message=ai_response.message, updated_board=_board_out(refreshed))


async def _apply_create_card(action: ai.CardCreate, username: str, db: AsyncSession):
    from fastapi import HTTPException

    board = await _get_user_board(username, db)
    col = next((c for c in board.columns if c.id == action.column_id), None)
    if col is None:
        log.warning("Column %s not found for CardCreate", action.column_id)
        return
    from backend.models import Card

    position = len(col.cards)
    card = Card(
        column_id=action.column_id,
        title=action.title.strip(),
        details=action.details,
        position=position,
    )
    db.add(card)
    await db.flush()


async def _apply_update_card(action: ai.CardUpdate, username: str, db: AsyncSession):
    from fastapi import HTTPException
    from backend.routers.board import _find_card

    board = await _get_user_board(username, db)
    try:
        card = _find_card(board, action.card_id)
    except HTTPException:
        log.warning("Card %s not found for CardUpdate", action.card_id)
        return
    if action.title is not None:
        card.title = action.title.strip() or card.title
    if action.details is not None:
        card.details = action.details
    await db.flush()


async def _apply_move_card(action: ai.CardMove, username: str, db: AsyncSession):
    from backend.routers.board import _find_card

    board = await _get_user_board(username, db)
    try:
        card = _find_card(board, action.card_id)
    except Exception:
        log.warning("Card %s not found for CardMove", action.card_id)
        return
    target_col = next((c for c in board.columns if c.id == action.target_column_id), None)
    if target_col is None:
        log.warning("Target column %s not found for CardMove", action.target_column_id)
        return
    src_col = next(c for c in board.columns if c.id == card.column_id)
    src_siblings = sorted(
        [c for c in src_col.cards if c.id != action.card_id], key=lambda c: c.position
    )
    for i, c in enumerate(src_siblings):
        c.position = i
    dst_siblings = sorted(
        [c for c in target_col.cards if c.id != action.card_id], key=lambda c: c.position
    )
    pos = max(0, min(action.position, len(dst_siblings)))
    for c in dst_siblings[pos:]:
        c.position += 1
    card.column_id = action.target_column_id
    card.position = pos
    await db.flush()


async def _apply_delete_card(action: ai.CardDelete, username: str, db: AsyncSession):
    from fastapi import HTTPException
    from backend.routers.board import _find_card

    board = await _get_user_board(username, db)
    try:
        card = _find_card(board, action.card_id)
    except HTTPException:
        log.warning("Card %s not found for CardDelete", action.card_id)
        return
    col = next(c for c in board.columns if c.id == card.column_id)
    await db.delete(card)
    await db.flush()
    siblings = sorted([c for c in col.cards if c.id != action.card_id], key=lambda c: c.position)
    for i, c in enumerate(siblings):
        c.position = i


async def _apply_rename_column(action: ai.ColumnRename, username: str, db: AsyncSession):
    board = await _get_user_board(username, db)
    col = next((c for c in board.columns if c.id == action.column_id), None)
    if col is None:
        log.warning("Column %s not found for ColumnRename", action.column_id)
        return
    col.title = action.title.strip() or col.title
    await db.flush()
