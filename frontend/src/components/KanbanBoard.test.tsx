import { render, screen, within, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, describe, it, expect, beforeEach } from "vitest";
import { KanbanBoard } from "@/components/KanbanBoard";
import type { BoardData } from "@/lib/api";

const mockBoard: BoardData = {
  columns: [
    { id: 1, title: "Backlog", position: 0, cards: [{ id: 1, title: "Card A", details: "Details A", position: 0 }] },
    { id: 2, title: "Discovery", position: 1, cards: [] },
    { id: 3, title: "In Progress", position: 2, cards: [] },
    { id: 4, title: "Review", position: 3, cards: [] },
    { id: 5, title: "Done", position: 4, cards: [] },
  ],
};

const getBoardMock = vi.hoisted(() => vi.fn<() => Promise<BoardData>>());
const renameColumnMock = vi.hoisted(() => vi.fn<() => Promise<unknown>>());
const createCardMock = vi.hoisted(() => vi.fn<() => Promise<unknown>>());
const deleteCardMock = vi.hoisted(() => vi.fn<() => Promise<void>>());

vi.mock("@/lib/api", () => ({
  api: {
    getBoard: getBoardMock,
    renameColumn: renameColumnMock,
    createCard: createCardMock,
    updateCard: vi.fn(),
    deleteCard: deleteCardMock,
    moveCard: vi.fn(),
  },
}));

const getFirstColumn = () => screen.getAllByTestId(/column-/i)[0];

describe("KanbanBoard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getBoardMock.mockResolvedValue(mockBoard);
  });

  it("renders five columns", async () => {
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    expect(await screen.findAllByTestId(/column-/i)).toHaveLength(5);
  });

  it("renders loading state initially", () => {
    getBoardMock.mockReturnValue(new Promise(() => {}));
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it("renders error state when fetch fails", async () => {
    getBoardMock.mockRejectedValue(new Error("Network error"));
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    expect(await screen.findByText(/network error/i)).toBeInTheDocument();
  });

  it("calls renameColumn API on column rename", async () => {
    renameColumnMock.mockResolvedValue({ id: 1, title: "New Name", position: 0, cards: [] });
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    await screen.findAllByTestId(/column-/i);
    const column = getFirstColumn();
    const input = within(column).getByLabelText("Column title");
    await act(async () => {
      await userEvent.clear(input);
      await userEvent.type(input, "New Name");
    });
    expect(renameColumnMock).toHaveBeenCalledWith(1, "New Name");
  });

  it("calls createCard API when adding a card", async () => {
    createCardMock.mockResolvedValue({ id: 99, title: "New card", details: "Notes", position: 0 });
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    await screen.findAllByTestId(/column-/i);
    const column = getFirstColumn();
    const addButton = within(column).getByRole("button", { name: /add a card/i });
    await act(async () => {
      await userEvent.click(addButton);
    });
    const titleInput = within(column).getByPlaceholderText(/card title/i);
    await act(async () => {
      await userEvent.type(titleInput, "New card");
      const detailsInput = within(column).getByPlaceholderText(/details/i);
      await userEvent.type(detailsInput, "Notes");
      await userEvent.click(within(column).getByRole("button", { name: /add card/i }));
    });
    expect(createCardMock).toHaveBeenCalledWith(1, "New card", "Notes");
    expect(await screen.findByText("New card")).toBeInTheDocument();
  });

  it("calls deleteCard API when deleting a card", async () => {
    deleteCardMock.mockResolvedValue(undefined);
    render(<KanbanBoard username="user" onLogout={() => {}} />);
    await screen.findAllByTestId(/column-/i);
    const column = getFirstColumn();
    expect(await within(column).findByText("Card A")).toBeInTheDocument();
    const deleteButton = within(column).getByRole("button", { name: /delete card a/i });
    await act(async () => {
      await userEvent.click(deleteButton);
    });
    expect(deleteCardMock).toHaveBeenCalledWith(1);
  });
});