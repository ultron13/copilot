export type CardData = {
  id: number;
  title: string;
  details: string;
  position: number;
};

export type ColumnData = {
  id: number;
  title: string;
  position: number;
  cards: CardData[];
};

export type BoardData = {
  columns: ColumnData[];
};

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    credentials: "include",
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Request failed: ${res.status}`);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json();
}

export const api = {
  getBoard: () => fetchApi<BoardData>("/api/board"),

  chat: (body: { message: string; history: Array<{ role: string; content: string }> }) =>
    fetchApi<{ message: string; updated_board: BoardData | null }>("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  renameColumn: (columnId: number, title: string) =>
    fetchApi<ColumnData>(`/api/board/columns/${columnId}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),

  createCard: (columnId: number, title: string, details: string = "") =>
    fetchApi<CardData>("/api/board/cards", {
      method: "POST",
      body: JSON.stringify({ column_id: columnId, title, details }),
    }),

  updateCard: (cardId: number, title?: string, details?: string) =>
    fetchApi<CardData>(`/api/board/cards/${cardId}`, {
      method: "PATCH",
      body: JSON.stringify({ title, details }),
    }),

  deleteCard: (cardId: number) =>
    fetchApi<void>(`/api/board/cards/${cardId}`, {
      method: "DELETE",
    }),

  moveCard: (cardId: number, targetColumnId: number, position: number) =>
    fetchApi<BoardData>(`/api/board/cards/${cardId}/move`, {
      method: "PATCH",
      body: JSON.stringify({ target_column_id: targetColumnId, position }),
    }),
};