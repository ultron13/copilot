# Frontend Codebase — Agent Reference

## Purpose

A single-board Kanban application built as a pure frontend demo. No backend, no persistence — state resets on reload. This will be wired to the FastAPI backend in later phases.

## Tech Stack

- Next.js 15 / React 19 / TypeScript 5
- Tailwind CSS 4 with custom CSS design tokens
- @dnd-kit (core, sortable, utilities) for drag-and-drop
- Vitest + @testing-library/react for unit tests
- Playwright for E2E tests

## Directory Layout

```
src/
  app/
    layout.tsx        Root layout (fonts: Space Grotesk, Manrope)
    page.tsx          Home page — renders KanbanBoard
    globals.css       Design tokens and global resets
  components/
    KanbanBoard.tsx         Main orchestrator; owns all board state
    KanbanBoard.test.tsx    Unit tests for board interactions
    KanbanColumn.tsx        Column container (header, drop zone, card list)
    KanbanCard.tsx          Individual card (title, details, delete)
    KanbanCardPreview.tsx   Semi-transparent overlay shown while dragging
    NewCardForm.tsx         Inline form for adding a card to a column
  lib/
    kanban.ts         Types (BoardData, Column, Card) + moveCard logic
    kanban.test.ts    Unit tests for moveCard
  test/
    setup.ts          Vitest global setup
    vitest.d.ts       Type augmentations for test utilities
tests/
  kanban.spec.ts      Playwright E2E tests
```

## Data Model

```typescript
type Card = { id: string; title: string; details: string };

type Column = { id: string; title: string; cardIds: string[] };

type BoardData = {
  columns: Column[];        // ordered array of the 5 fixed columns
  cards: Record<string, Card>;  // O(1) lookup by card ID
};
```

Cards are stored flat in a map; columns reference them by ID. This makes cross-column moves cheap — update two `cardIds` arrays, touch no card objects.

## State Management

All state lives in `KanbanBoard` via `useState`. No external store.

- `board: BoardData` — single source of truth
- `activeCardId: string | null` — set during drag for the DragOverlay

Updates are immutable (spread). `useMemo` derives a `cardsById` lookup from `board.cards`.

## Columns

Five fixed columns (cannot be added or removed, only renamed):

| ID | Default Title |
|----|---------------|
| col-1 | Backlog |
| col-2 | Discovery |
| col-3 | In Progress |
| col-4 | Review |
| col-5 | Done |

## Drag and Drop

- Sensor: `PointerSensor` with 6 px activation distance
- Collision: `closestCorners`
- Drop target can be a card (insert before/after) or a bare column (append)
- `moveCard()` in `kanban.ts` handles all cases: same-column reorder, cross-column insert

## Design Tokens (globals.css)

```
--accent-yellow:   #ecad0a   highlights, rings
--blue-primary:    #209dd7   links, key UI
--purple-secondary:#753991   submit buttons
--dark-navy:       #032147   headings
--gray-text:       #888888   labels, supporting text
--surface:         #f7f8fb   board background
--surface-strong:  #ffffff   card background
```

## Test Scripts

```
npm run test:unit        vitest run (single pass)
npm run test:unit:watch  vitest (watch mode)
npm run test:e2e         playwright test
npm run test:all         unit + e2e
```

## What Is Not Yet Implemented

- Authentication / sign-in screen
- API calls to the backend
- AI chat sidebar
- Persistent state (everything resets on reload)

These are all added in later phases of docs/PLAN.md.

## Conventions to Preserve

- No external state library — keep state in the component that owns it
- Immutable state updates only
- Test IDs (`data-testid`) on interactive elements for reliable test selection
- No comments unless the WHY is non-obvious
- No emojis anywhere
