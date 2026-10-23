# Team Project Planner

Simple project planning tool with JSON APIs for managing users, teams, and task boards. Also comes with a FastAPI REST layer if you want HTTP endpoints on top.

## Setup

```bash
# install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# install deps
uv sync

# run tests
uv run pytest tests/ -v

# fire up the API server (optional)
uv run uvicorn app:app --reload
```

API server runs on `http://127.0.0.1:8000`. Swagger docs at `/docs`, ReDoc at `/redoc`.

## Structure

```
app.py                  FastAPI routes
user_base.py            base class for user APIs (provided)
team_base.py            base class for team APIs (provided)
project_board_base.py   base class for board APIs (provided)
user.py                 User implementation
team.py                 Team implementation
project_board.py        ProjectBoard implementation
storage.py              JSON file persistence helper
tests/test_all.py       test suite
db/                     runtime data (gitignored)
out/                    exported board reports
```

## How it works

### Storage

Each collection (users, teams, boards, tasks) gets its own JSON file inside `db/`. All reads and writes go through `storage.py` — keeps the file handling in one place so it's easy to swap out later if needed (e.g. SQLite).

Went with flat JSON files because:
- no extra dependencies needed
- easy to inspect during development
- works fine for the scope of this project

### IDs

Everything uses `uuid4` for primary keys. No need for auto-increment logic or worrying about collisions across restarts.

### Validation

Each method checks its inputs before doing anything:
- character limits on names/descriptions (64 and 128 respectively)
- uniqueness checks are case-insensitive (so "Backend" and "backend" can't coexist)
- referential checks (can't create a team with a non-existent admin, etc.)
- business logic (can't close a board that has unfinished tasks, can't add tasks to a closed board)

Throws `ValueError` with a descriptive message on any violation.

### REST endpoints

| Method | Path | What it does |
|--------|------|-------------|
| POST | `/users` | Create user |
| GET | `/users` | List users |
| GET | `/users/{id}` | Get user details |
| PUT | `/users` | Update user |
| GET | `/users/{id}/teams` | User's teams |
| POST | `/teams` | Create team |
| GET | `/teams` | List teams |
| GET | `/teams/{id}` | Get team details |
| PUT | `/teams` | Update team |
| POST | `/teams/{id}/members` | Add members |
| DELETE | `/teams/{id}/members` | Remove members |
| GET | `/teams/{id}/members` | List members |
| POST | `/boards` | Create board |
| GET | `/boards/{team_id}` | List open boards |
| POST | `/boards/{id}/close` | Close board |
| POST | `/boards/{id}/export` | Export to txt |
| POST | `/tasks` | Add task |
| PUT | `/tasks/status` | Update task status |

## Assumptions I made

- **Name is immutable on users** — the docstring says "user name cannot be updated" so I block it. Changing `display_name` is fine though.
- **Admin gets auto-added as a team member** — seemed weird to have an admin who isn't technically "in" the team.
- **Board name uniqueness is per-team** — two different teams should be allowed to both have a "Sprint 1" board.
- **No task deletion** — wasn't in the spec so I left it out. Moving a task to COMPLETE serves as archiving.
- **`describe_user` returns display_name as "description"** — that's what the base class docstring shows in the return format, so I followed it.

## Tests

24 tests covering all the APIs plus edge cases like duplicate names, length limits, membership cap (50), board close rules, and invalid status values.

## Dependencies

- **fastapi** + **uvicorn** for the REST layer
- **pytest** for testing
- everything else is stdlib
