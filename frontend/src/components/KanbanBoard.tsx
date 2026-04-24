"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useSensor,
  useSensors,
  closestCorners,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { KanbanColumn } from "@/components/KanbanColumn";
import { AiSidebar, type Message } from "@/components/AiSidebar";
import { KanbanCardPreview } from "@/components/KanbanCardPreview";
import { api, type BoardData } from "@/lib/api";
import { moveCard } from "@/lib/kanban";

interface KanbanBoardProps {
  username: string;
  onLogout: () => void;
}

function convertApiBoard(apiBoard: BoardData) {
  return {
    columns: apiBoard.columns.map((col) => ({
      id: String(col.id),
      title: col.title,
      cardIds: col.cards.map((c) => String(c.id)),
    })),
    cards: Object.fromEntries(
      apiBoard.columns.flatMap((col) =>
        col.cards.map((c) => [String(c.id), { id: String(c.id), title: c.title, details: c.details }])
      )
    ),
  };
}

export const KanbanBoard = ({ username, onLogout }: KanbanBoardProps) => {
  const [board, setBoard] = useState<{ columns: { id: string; title: string; cardIds: string[] }[]; cards: Record<string, { id: string; title: string; details: string }> } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

  const loadBoard = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getBoard();
      setBoard(convertApiBoard(data));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load board");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBoard();
  }, [loadBoard]);

  const cardsById = useMemo(() => board?.cards ?? {}, [board?.cards]);

  const handleDragStart = (event: DragStartEvent) => {
    setActiveCardId(event.active.id as string);
  };

  const handleDragEnd = useCallback(async (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveCardId(null);

    if (!over || active.id === over.id || !board) {
      return;
    }

    const activeId = String(active.id);
    const overId = String(over.id);

    const newColumns = moveCard(board.columns, activeId, overId);
    const movedColumnId = board.columns.find((col) => {
      const oldCardIds = col.cardIds;
      const newCardIds = newColumns.find((c) => c.id === col.id)?.cardIds ?? oldCardIds;
      return oldCardIds.includes(activeId) !== newCardIds.includes(activeId) ||
        oldCardIds.indexOf(activeId) !== newCardIds.indexOf(activeId);
    });

    if (!movedColumnId) return;

    const sourceCol = board.columns.find((col) => col.cardIds.includes(activeId));
    const targetCol = newColumns.find((col) => col.cardIds.includes(activeId));
    if (!sourceCol || !targetCol) return;

    const targetColumnId = Number(targetCol.id);
    const position = targetCol.cardIds.indexOf(activeId);
    const cardId = Number(activeId);

    setBoard((prev) => prev ? { ...prev, columns: newColumns } : null);

    try {
      await api.moveCard(cardId, targetColumnId, position);
    } catch (err) {
      setBoard((prev) => prev ? { ...prev, columns: board.columns } : null);
      setError(err instanceof Error ? err.message : "Failed to move card");
    }
  }, [board]);

  const handleRenameColumn = useCallback(async (columnId: string, title: string) => {
    if (!board) return;
    const colId = Number(columnId);

    const originalTitle = board.columns.find((c) => c.id === columnId)?.title ?? title;
    setBoard((prev) => prev ? {
      ...prev,
      columns: prev.columns.map((col) => col.id === columnId ? { ...col, title } : col),
    } : null);

    try {
      await api.renameColumn(colId, title);
    } catch (err) {
      setBoard((prev) => prev ? {
        ...prev,
        columns: prev.columns.map((col) => col.id === columnId ? { ...col, title: originalTitle } : col),
      } : null);
      setError(err instanceof Error ? err.message : "Failed to rename column");
    }
  }, [board]);

  const handleAddCard = useCallback(async (columnId: string, title: string, details: string) => {
    if (!board) return;
    const colId = Number(columnId);
    const tempId = `temp-${Date.now()}`;
    const newCard = { id: tempId, title, details };

    setBoard((prev) => prev ? {
      ...prev,
      cards: { ...prev.cards, [tempId]: newCard },
      columns: prev.columns.map((col) =>
        col.id === columnId ? { ...col, cardIds: [...col.cardIds, tempId] } : col
      ),
    } : null);

    try {
      const created = await api.createCard(colId, title, details);
      const createdCard = { id: String(created.id), title: created.title, details: created.details };
      setBoard((prev) => prev ? {
        ...prev,
        cards: {
          ...Object.fromEntries(Object.entries(prev.cards).filter(([id]) => id !== tempId)),
          [String(created.id)]: createdCard,
        },
        columns: prev.columns.map((col) =>
          col.id === columnId
            ? { ...col, cardIds: col.cardIds.map((id) => id === tempId ? String(created.id) : id) }
            : col
        ),
      } : null);
    } catch (err) {
      setBoard((prev) => prev ? {
        ...prev,
        cards: Object.fromEntries(Object.entries(prev.cards).filter(([id]) => id !== tempId)),
        columns: prev.columns.map((col) =>
          col.id === columnId ? { ...col, cardIds: col.cardIds.filter((id) => id !== tempId) } : col
        ),
      } : null);
      setError(err instanceof Error ? err.message : "Failed to add card");
    }
  }, [board]);

  const handleDeleteCard = useCallback(async (columnId: string, cardId: string) => {
    if (!board) return;
    const numericCardId = Number(cardId);

    setBoard((prev) => prev ? {
      ...prev,
      cards: Object.fromEntries(Object.entries(prev.cards).filter(([id]) => id !== cardId)),
      columns: prev.columns.map((col) =>
        col.id === columnId ? { ...col, cardIds: col.cardIds.filter((id) => id !== cardId) } : col
      ),
    } : null);

    try {
      await api.deleteCard(numericCardId);
    } catch (err) {
      await loadBoard();
      setError(err instanceof Error ? err.message : "Failed to delete card");
    }
  }, [board, loadBoard]);

  const activeCard = activeCardId ? cardsById[activeCardId] : null;

  const handleAiSend = async (text: string) => {
    const userMsg: Message = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);

    const history = messages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    const res = await api.chat({ message: text, history });
    setMessages((prev) => [...prev, { role: "assistant", content: res.message }]);

    if (res.updated_board) {
      setBoard(convertApiBoard(res.updated_board));
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-[var(--primary-blue)] border-t-transparent" />
          <p className="text-sm text-[var(--gray-text)]">Loading board...</p>
        </div>
      </div>
    );
  }

  if (error && !board) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-4 text-center">
          <p className="text-sm font-semibold text-red-600">{error}</p>
          <button
            onClick={loadBoard}
            className="rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!board) return null;

  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />

      <main className="relative mx-auto flex min-h-screen max-w-[1500px] flex-col gap-10 px-6 pb-16 pt-12">
        <header className="flex flex-col gap-6 rounded-[32px] border border-[var(--stroke)] bg-white/80 p-8 shadow-[var(--shadow)] backdrop-blur">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--gray-text)]">
                Single Board Kanban
              </p>
              <h1 className="mt-3 font-display text-4xl font-semibold text-[var(--navy-dark)]">
                Kanban Studio
              </h1>
              <p className="mt-3 max-w-xl text-sm leading-6 text-[var(--gray-text)]">
                Keep momentum visible. Rename columns, drag cards between stages,
                and capture quick notes without getting buried in settings.
              </p>
            </div>
            <div className="flex items-start gap-4">
              <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-5 py-4">
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
                  Focus
                </p>
                <p className="mt-2 text-lg font-semibold text-[var(--primary-blue)]">
                  One board. Five columns. Zero clutter.
                </p>
              </div>
              <div className="flex flex-col items-end gap-2 pt-1">
                <p className="text-xs text-[var(--gray-text)]">{username}</p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setSidebarOpen(true)}
                    className="flex items-center gap-2 rounded-xl border border-[var(--stroke)] bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110"
                    aria-label="Open AI Assistant"
                  >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                    </svg>
                    AI
                  </button>
                  <button
                    onClick={onLogout}
                    className="rounded-xl border border-[var(--stroke)] bg-white px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)] transition hover:bg-[var(--surface)]"
                  >
                    Sign out
                  </button>
                </div>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            {board.columns.map((column) => (
              <div
                key={column.id}
                className="flex items-center gap-2 rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)]"
              >
                <span className="h-2 w-2 rounded-full bg-[var(--accent-yellow)]" />
                {column.title}
              </div>
            ))}
          </div>
          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-600">
              {error}
            </div>
          )}
        </header>

        <DndContext
          sensors={sensors}
          collisionDetection={closestCorners}
          onDragStart={handleDragStart}
          onDragEnd={handleDragEnd}
        >
          <section className="grid gap-6 lg:grid-cols-5">
            {board.columns.map((column) => (
              <KanbanColumn
                key={column.id}
                column={column}
                cards={column.cardIds.map((cardId) => board.cards[cardId]).filter(Boolean)}
                onRename={handleRenameColumn}
                onAddCard={handleAddCard}
                onDeleteCard={handleDeleteCard}
              />
            ))}
          </section>
          <DragOverlay>
            {activeCard ? (
              <div className="w-[260px]">
                <KanbanCardPreview card={activeCard} />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>
      </main>

      <AiSidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        messages={messages}
        onSend={handleAiSend}
      />
    </div>
  );
};