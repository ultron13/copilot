from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Board, Card, Column, User

router = APIRouter(prefix="/api/board")


# ── response shapes ──────────────────────────────────────────────────────────

class CardOut(BaseModel):
    id: int
    title: str
    details: str
    position: int


class ColumnOut(BaseModel):
    id: int
    title: str
    position: int
    cards: list[CardOut]


class BoardOut(BaseModel):
    columns: list[ColumnOut]


# ── helpers ──────────────────────────────────────────────────────────────────

async def _get_user_board(username: str, db: AsyncSession) -> Board:
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None:
        raise HTTPException(404, "User not found")
    board = (
        await db.execute(
            select(Board)
            .where(Board.user_id == user.id)
            .options(
                selectinload(Board.columns).selectinload(Column.cards)
            )
        )
    ).scalar_one_or_none()
    if board is None:
        raise HTTPException(404, "Board not found")
    return board


def _board_out(board: Board) -> BoardOut:
    return BoardOut(
        columns=[
            ColumnOut(
                id=col.id,
                title=col.title,
                position=col.position,
                cards=[
                    CardOut(id=c.id, title=c.title, details=c.details, position=c.position)
                    for c in sorted(col.cards, key=lambda c: c.position)
                ],
            )
            for col in sorted(board.columns, key=lambda col: col.position)
        ]
    )


# ── routes ───────────────────────────────────────────────────────────────────

@router.get("", response_model=BoardOut)
async def get_board(
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    return _board_out(board)


class RenameColumnBody(BaseModel):
    title: str


@router.patch("/columns/{column_id}", response_model=ColumnOut)
async def rename_column(
    column_id: int,
    body: RenameColumnBody,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    col = next((c for c in board.columns if c.id == column_id), None)
    if col is None:
        raise HTTPException(404, "Column not found")
    col.title = body.title.strip() or col.title
    await db.commit()
    await db.refresh(col)
    return ColumnOut(
        id=col.id, title=col.title, position=col.position,
        cards=[CardOut(id=c.id, title=c.title, details=c.details, position=c.position) for c in col.cards],
    )


class CreateCardBody(BaseModel):
    column_id: int
    title: str
    details: str = ""


@router.post("/cards", response_model=CardOut, status_code=201)
async def create_card(
    body: CreateCardBody,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    col = next((c for c in board.columns if c.id == body.column_id), None)
    if col is None:
        raise HTTPException(404, "Column not found")
    position = len(col.cards)
    card = Card(column_id=body.column_id, title=body.title.strip(), details=body.details, position=position)
    db.add(card)
    await db.commit()
    await db.refresh(card)
    return CardOut(id=card.id, title=card.title, details=card.details, position=card.position)


class UpdateCardBody(BaseModel):
    title: str | None = None
    details: str | None = None


@router.patch("/cards/{card_id}", response_model=CardOut)
async def update_card(
    card_id: int,
    body: UpdateCardBody,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    card = _find_card(board, card_id)
    if body.title is not None:
        card.title = body.title.strip() or card.title
    if body.details is not None:
        card.details = body.details
    await db.commit()
    await db.refresh(card)
    return CardOut(id=card.id, title=card.title, details=card.details, position=card.position)


@router.delete("/cards/{card_id}", status_code=204)
async def delete_card(
    card_id: int,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    card = _find_card(board, card_id)
    col = next(c for c in board.columns if c.id == card.column_id)
    await db.delete(card)
    await db.flush()
    # compact positions
    siblings = sorted([c for c in col.cards if c.id != card_id], key=lambda c: c.position)
    for i, c in enumerate(siblings):
        c.position = i
    await db.commit()


class MoveCardBody(BaseModel):
    target_column_id: int
    position: int


@router.patch("/cards/{card_id}/move", response_model=BoardOut)
async def move_card(
    card_id: int,
    body: MoveCardBody,
    username: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await _get_user_board(username, db)
    card = _find_card(board, card_id)
    target_col = next((c for c in board.columns if c.id == body.target_column_id), None)
    if target_col is None:
        raise HTTPException(404, "Target column not found")

    src_col = next(c for c in board.columns if c.id == card.column_id)

    # remove from source
    src_siblings = sorted([c for c in src_col.cards if c.id != card_id], key=lambda c: c.position)
    for i, c in enumerate(src_siblings):
        c.position = i

    # insert into target
    card.column_id = body.target_column_id
    dst_siblings = sorted([c for c in target_col.cards if c.id != card_id], key=lambda c: c.position)
    pos = max(0, min(body.position, len(dst_siblings)))
    for c in dst_siblings[pos:]:
        c.position += 1
    card.position = pos

    await db.commit()

    # expire so selectinload re-fetches the updated column→card mapping
    db.expire_all()
    refreshed = await _get_user_board(username, db)
    return _board_out(refreshed)


# ── private ──────────────────────────────────────────────────────────────────

def _find_card(board: Board, card_id: int) -> Card:
    for col in board.columns:
        for card in col.cards:
            if card.id == card_id:
                return card
    raise HTTPException(404, "Card not found")
