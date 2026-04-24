# Database Schema

SQLite database file at `data/pm.db`, created automatically on first run.

---

## Tables

### `users`

| Column       | Type         | Constraints         |
|--------------|--------------|---------------------|
| `id`         | INTEGER      | PRIMARY KEY         |
| `username`   | TEXT         | NOT NULL, UNIQUE    |
| `created_at` | DATETIME     | NOT NULL, default now |

Stores one row per user. For this MVP the only valid user is `user` (credentials hardcoded in `config.py`); the table exists so that boards have a proper foreign key owner and the model is ready for real user management later.

---

### `boards`

| Column       | Type         | Constraints              |
|--------------|--------------|--------------------------|
| `id`         | INTEGER      | PRIMARY KEY              |
| `user_id`    | INTEGER      | NOT NULL, FK → users.id  |
| `name`       | TEXT         | NOT NULL                 |
| `created_at` | DATETIME     | NOT NULL, default now    |

One board per user in this MVP (enforced by the seed logic, not a DB constraint). The table exists as its own entity so multi-board support can be added without a schema change.

---

### `columns`

| Column      | Type    | Constraints              |
|-------------|---------|--------------------------|
| `id`        | INTEGER | PRIMARY KEY              |
| `board_id`  | INTEGER | NOT NULL, FK → boards.id |
| `title`     | TEXT    | NOT NULL                 |
| `position`  | INTEGER | NOT NULL                 |

`position` is a zero-based integer that determines display order. Positions are kept contiguous (0, 1, 2, …) within a board. Column count is fixed at 5 for this MVP; the column titles are the only user-editable field.

---

### `cards`

| Column      | Type    | Constraints                |
|-------------|---------|----------------------------|
| `id`        | INTEGER | PRIMARY KEY                |
| `column_id` | INTEGER | NOT NULL, FK → columns.id  |
| `title`     | TEXT    | NOT NULL                   |
| `details`   | TEXT    | NOT NULL, default ''       |
| `position`  | INTEGER | NOT NULL                   |

`position` is zero-based within a column. When a card is moved or deleted, positions of remaining cards in the affected column(s) are rewritten to stay contiguous.

---

## Seed Strategy

`init_db()` runs at FastAPI startup and is idempotent:

1. `CREATE TABLE IF NOT EXISTS` for all four tables (SQLAlchemy `metadata.create_all`).
2. If no row exists in `users` with `username = 'user'`, insert it.
3. If that user has no board, insert a board named `"My Board"` with the five default columns at positions 0–4:

| position | title       |
|----------|-------------|
| 0        | Backlog     |
| 1        | Discovery   |
| 2        | In Progress |
| 3        | Review      |
| 4        | Done        |

No seed cards are inserted; the board starts empty.

---

## Notes

- Foreign keys are enabled per-connection via SQLite `PRAGMA foreign_keys = ON`.
- The `data/` directory is created by `init_db()` if it does not exist.
- `data/pm.db` is mounted as a Docker volume so data survives container restarts.
