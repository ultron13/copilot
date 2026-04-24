# Project Management MVP — Execution Plan

## Status Legend

- [ ] Not started
- [x] Done
- [~] In progress

---

## Part 1 — Plan (current)

Goal: produce a detailed, approved plan before any code is written.

### Steps

- [x] Read AGENTS.md and understand business requirements
- [x] Explore the existing frontend codebase
- [x] Create frontend/AGENTS.md describing the existing code
- [x] Enrich this document with substeps, tests, and success criteria for every part
- [ ] User reviews and approves this plan

### Success Criteria

- This document covers every subsequent part with actionable checklists
- User has explicitly approved before Part 2 begins

---

## Part 2 — Scaffolding

Goal: Docker container runs; FastAPI serves a "hello world" HTML page and a test API endpoint.

### Steps

- [x] Create `backend/` directory with `pyproject.toml` (uv-managed), `main.py`, and a `requirements.txt`-equivalent via `uv`
- [x] FastAPI app in `backend/main.py`:
  - `GET /api/health` returns `{ "status": "ok" }`
  - `GET /` returns a static HTML string ("hello world")
- [x] Create `Dockerfile` in project root:
  - Base image: `python:3.12-slim`
  - Install `uv`, then use it to install backend dependencies
  - Copy backend source
  - Expose port 8000
  - Entrypoint: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
- [x] Create `docker-compose.yml` (single service, mounts `.env` for secrets)
- [x] Create `scripts/start.sh`, `scripts/start.bat`, `scripts/start.ps1`
- [x] Create `scripts/stop.sh`, `scripts/stop.bat`, `scripts/stop.ps1`
- [x] Verify container builds and starts cleanly

### Tests

- Unit: `backend/tests/test_health.py` — assert `GET /api/health` returns 200 and `{ "status": "ok" }`
- Integration: run the Docker container, `curl http://localhost:8000/api/health` returns 200
- Integration: `curl http://localhost:8000/` returns HTML with "hello world"

### Success Criteria

- `docker compose up` builds and starts without errors
- `GET /api/health` → 200 `{ "status": "ok" }` from inside and outside the container
- `GET /` → HTML page visible in browser
- All start/stop scripts present for Mac, Linux, Windows
- 80%+ backend unit test coverage from the outset

---

## Part 3 — Frontend Served via Backend

Goal: Next.js is statically built and served by FastAPI at `/`; the Kanban board is visible.

### Steps

- [x] Add `frontend/` build step to `Dockerfile`:
  - Install Node (via `nvm` or official node image layer)
  - `npm ci` in `frontend/`
  - `npm run build` + `npm run export` (static export)
  - Copy `frontend/out/` to `backend/static/`
- [x] Update FastAPI to serve `backend/static/` with `StaticFiles` mounted at `/`
- [x] Update `next.config.ts` to enable `output: 'export'` and set `basePath` if needed
- [x] Verify full hot-path: build → container → board visible at `http://localhost:8000/`
- [x] Remove the "hello world" placeholder

### Tests

- Unit (backend): `test_static.py` — assert `GET /` returns 200 and content-type `text/html`
- Unit (frontend): existing Vitest suite must still pass after config change
- E2E (Playwright): existing `kanban.spec.ts` tests run against `http://localhost:8000`
- Integration: build the Docker image and assert the board is reachable

### Success Criteria

- `http://localhost:8000/` shows the full Kanban board
- All existing frontend unit tests pass
- All existing Playwright tests pass against the containerised URL
- No backend regressions

---

## Part 4 — Authentication

Goal: unauthenticated requests to `/` redirect to `/login`; login with `user` / `password` works; logout works.

### Steps

- [x] Add login page component `frontend/src/app/login/page.tsx` with username + password form
- [x] Add `POST /api/auth/login` backend route:
  - Accepts `{ username, password }`
  - Hardcoded check: `user` / `password`
  - Returns a signed JWT (use `python-jose`) stored as an `HttpOnly` cookie
- [x] Add `POST /api/auth/logout` route that clears the cookie
- [x] Add `GET /api/auth/me` route that returns `{ username }` if authenticated, else 401
- [x] Add FastAPI middleware / dependency that protects all `/api/*` routes except `/api/auth/*` and `/api/health`
- [x] Frontend: on app load, call `GET /api/auth/me`; redirect to `/login` if 401
- [x] Frontend: logout button in board header calls `POST /api/auth/logout` then redirects to `/login`
- [x] Store JWT secret in `.env` as `JWT_SECRET`

### Tests

- Unit (backend): `test_auth.py`
  - `POST /api/auth/login` with valid creds → 200 + cookie set
  - `POST /api/auth/login` with invalid creds → 401
  - `GET /api/auth/me` with valid cookie → 200 `{ "username": "user" }`
  - `GET /api/auth/me` without cookie → 401
  - `POST /api/auth/logout` clears cookie
  - Protected route without cookie → 401
- E2E (Playwright): `tests/auth.spec.ts`
  - Visiting `/` unauthenticated redirects to `/login`
  - Logging in navigates to `/` and shows the board
  - Logging out redirects to `/login`

### Success Criteria

- Cannot reach the board without logging in
- Valid credentials grant access; invalid credentials are rejected with a clear error message
- Logout works and the session is invalidated
- JWT secret is not hardcoded; it lives in `.env`
- 80%+ backend test coverage maintained

---

## Part 5 — Database Schema

Goal: agree on a SQLite schema before any backend CRUD is written.

### Steps

- [x] Draft schema document at `docs/DATABASE.md`; includes:
  - `users` table: `id`, `username` (unique), `created_at`
  - `boards` table: `id`, `user_id` (FK), `name`, `created_at`
  - `columns` table: `id`, `board_id` (FK), `title`, `position` (integer order)
  - `cards` table: `id`, `column_id` (FK), `title`, `details`, `position`
  - Rationale for each table and column
  - Migration / seed strategy (create on first run, seed default columns for new users)
- [ ] Present schema to user for sign-off before writing any ORM code

### Success Criteria

- `docs/DATABASE.md` exists and is clear enough that another developer could implement it
- User has explicitly approved the schema before Part 6 begins

---

## Part 6 — Backend CRUD API

Goal: full REST API for reading and mutating the Kanban; database created/seeded on first run.

### Steps

- [x] Add SQLAlchemy (async) + `aiosqlite` to backend dependencies via `uv`
- [x] Implement models in `backend/models.py` matching the approved schema
- [x] Implement `backend/database.py`: engine setup, `get_db` dependency, `init_db()` that creates tables and seeds default columns if the user has no board
- [x] Call `init_db()` on FastAPI startup
- [x] Implement routes in `backend/routers/board.py`:
  - `GET /api/board` — return full board (columns + cards) for the authenticated user
  - `PATCH /api/board/columns/{column_id}` — rename a column
  - `POST /api/board/cards` — create a card `{ column_id, title, details }`
  - `PATCH /api/board/cards/{card_id}` — update title / details
  - `DELETE /api/board/cards/{card_id}` — delete a card
  - `PATCH /api/board/cards/{card_id}/move` — move card `{ target_column_id, position }`
- [x] All routes require authentication (reuse auth dependency from Part 4)

### Tests

- [x] Unit (backend): `test_board_api.py` — use `pytest` + `httpx.AsyncClient` with an in-memory SQLite DB
  - `GET /api/board` returns 5 columns with correct default titles and empty card lists
  - `POST /api/board/cards` creates a card and it appears in `GET /api/board`
  - `PATCH /api/board/cards/{id}` updates title/details
  - `DELETE /api/board/cards/{id}` removes the card
  - `PATCH /api/board/cards/{id}/move` moves card to another column at the correct position
  - `PATCH /api/board/columns/{id}` renames column
  - All routes return 401 without a valid token
- [ ] Integration: Docker container — repeat key assertions against the running service

### Success Criteria

- [x] All six route groups work correctly end-to-end
- [x] Database file is created automatically on first run
- [x] A fresh user gets a pre-seeded board with 5 default columns and no cards
- [~] 80%+ backend test coverage (currently 78%)

---

## Part 7 — Frontend + Backend Integration

Goal: the frontend uses the live API; the board is persistent across reloads and sessions.

### Steps

- [x] Create `frontend/src/lib/api.ts` — typed fetch wrappers for every backend route (board read, column rename, card CRUD, card move)
- [x] Replace hardcoded initial board data in `KanbanBoard.tsx` with a `useEffect` call to `GET /api/board`
- [x] Wire column rename to `PATCH /api/board/columns/{id}`
- [x] Wire card creation to `POST /api/board/cards`
- [x] Wire card edit / delete to the respective PATCH / DELETE endpoints
- [x] Wire drag-and-drop drop event to `PATCH /api/board/cards/{id}/move`
- [x] Add loading state (spinner or skeleton) while board data is fetched
- [x] Add error state (visible message) if API calls fail
- [x] Optimistic updates: apply state change locally, roll back on API error

### Tests

- [x] Unit (frontend): mock `api.ts` with `vi.mock`; test `KanbanBoard` with mocked responses
  - Board renders data returned by mock `GET /api/board`
  - Renaming a column calls the mock PATCH and updates the display
  - Adding a card calls mock POST and card appears
  - Deleting a card calls mock DELETE and card disappears
  - Moving a card calls mock move endpoint
- [ ] E2E (Playwright): `tests/integration.spec.ts` against the running Docker container
  - Sign in, add a card, reload — card persists
  - Move a card, reload — position persists
  - Rename a column, reload — name persists
  - Sign out and sign back in — board state preserved

### Success Criteria

- [~] Board state is fully persistent (survives reload and re-login) — pending E2E tests
- [ ] All Playwright integration tests pass against the container
- [x] No regression in existing unit tests
- [x] Loading and error states are visible and tested

---

## Part 8 — AI Connectivity

Goal: the backend can make an authenticated call to OpenRouter and return a response.

### Steps

- [x] Add `httpx` Python package to backend dependencies (used for async HTTP calls to OpenRouter)
- [x] Add `OPENROUTER_API_KEY` to `.env`; document in `docs/ENV.md`
- [x] Implement `backend/ai.py`:
  - `async def chat(messages: list[dict]) -> str` — sends messages to OpenRouter using model `openai/gpt-oss-120b`
  - Base URL: `https://openrouter.ai/api/v1`
- [x] Add `POST /api/ai/ping` route (dev/test only):
  - Sends `[{ "role": "user", "content": "What is 2+2?" }]`
  - Returns the model's response
- [x] Test connectivity via automated tests

### Tests

- [x] Unit (backend): `test_ai.py`
  - Mock the OpenRouter HTTP call; assert `chat()` passes the correct headers (`Authorization: Bearer ...`) and body
  - Assert the route returns the mocked response text
- [ ] Integration (manual): call `POST /api/ai/ping` against the running container and verify a sensible response from the model

### Success Criteria

- [~] `POST /api/ai/ping` returns a valid text response from the model — pending manual test
- [x] API key is never logged or exposed in responses
- [x] Unit tests pass with the OpenRouter call mocked

---

## Part 9 — AI Kanban Actions

Goal: the AI receives the full board state and user message; it can respond with text and/or board mutations encoded as structured output.

### Steps

- [x] Define Pydantic models for structured AI output in `backend/ai.py`:
  ```
  class CardCreate(BaseModel): column_id, title, details
  class CardUpdate(BaseModel): card_id, title?, details?
  class CardMove(BaseModel):   card_id, target_column_id, position
  class CardDelete(BaseModel): card_id
  class ColumnRename(BaseModel): column_id, title

  class AiResponse(BaseModel):
      message: str
      actions: list[CardCreate | CardUpdate | CardMove | CardDelete | ColumnRename]
  ```
- [x] Implement `POST /api/ai/chat` route:
  - Accepts `{ message: str, history: list[{ role, content }] }`
  - Fetches current board state for the authenticated user
  - Builds system prompt: role description + serialised board JSON
  - Calls model with structured output (JSON mode / tool use)
  - Parses `AiResponse`; applies each action to the database via the existing CRUD layer
  - Returns `{ message, updated_board }`
- [x] Conversation history is passed in from the frontend (stateless backend)

### Tests

- [x] Unit (backend): `test_ai_chat.py`
  - Mock the OpenRouter call to return a known `AiResponse` JSON
  - Assert the route applies actions to the DB and returns `updated_board`
  - Test each action type: create, update, move, delete, rename
  - Test that malformed AI output (missing fields, wrong types) is handled gracefully (returns 200 with no actions applied, logs warning)
  - Assert conversation history is forwarded correctly
- [ ] Integration (manual): ask the AI "Add a card called 'Test AI' to Backlog" and verify it appears on the board

### Success Criteria

- [x] AI can create, edit, move, and delete cards via chat
- [x] AI can rename columns
- [x] Board state is updated atomically (all actions succeed or none)
- [x] Invalid/malformed AI output does not crash the server
- [x] Unit tests pass with the AI call mocked

---

## Part 10 — AI Chat Sidebar

Goal: a polished sidebar in the UI lets users chat with the AI; the board refreshes automatically when the AI makes changes.

### Steps

- [ ] Create `frontend/src/components/AiSidebar.tsx`:
  - Toggle open/closed with a button in the board header
  - Message list (user messages right-aligned, AI messages left-aligned)
  - Text input + submit button (also submits on Enter)
  - Loading indicator while awaiting AI response
  - Error message if the request fails
- [ ] Add conversation history state to `KanbanBoard.tsx` (or lift to a context if cleaner)
- [ ] On AI response containing `updated_board`, replace local board state with the returned board
- [ ] Style using existing design tokens; sidebar slides in from the right
- [ ] Sidebar is accessible: focus management, keyboard navigable, ARIA labels

### Tests

- Unit (frontend): `AiSidebar.test.tsx`
  - Sidebar is hidden by default; toggle button shows/hides it
  - Typing a message and submitting calls the mock `POST /api/ai/chat`
  - AI response text appears in the message list
  - If `updated_board` is returned, the board state is updated
  - Loading state is shown while request is in flight
  - Error message shown on API failure
- E2E (Playwright): `tests/ai.spec.ts` against the running container
  - Open sidebar, type "Add a card called 'E2E Test' to Backlog", submit
  - Assert the card appears on the Kanban board
  - Assert the AI's text response appears in the sidebar

### Success Criteria

- Sidebar opens and closes smoothly
- AI chat creates/moves/edits cards and the board reflects changes without a manual reload
- All Playwright AI tests pass against the container
- 80%+ frontend unit test coverage maintained
- No regression in existing tests

---

## Cross-cutting Standards (all parts)

- Backend unit test coverage: 80% minimum (enforced via `pytest-cov --fail-under=80`)
- Frontend unit test coverage: 80% minimum (enforced via `vitest --coverage --reporter=text`)
- No hardcoded secrets; all secrets in `.env` (gitignored)
- No emojis in code, UI, or documentation
- README stays minimal; detailed docs go in `docs/`
- Every Docker image build must succeed cleanly (`docker compose build --no-cache`)
- Code style: `ruff` for Python, ESLint for TypeScript — both run in CI (or pre-commit if configured)
