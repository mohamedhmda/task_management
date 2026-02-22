# Task Management API

A RESTful Task Management API built with FastAPI, featuring JWT authentication, full CRUD operations for tasks, and advanced list querying with filtering, sorting, and pagination. Tasks are user-scoped — each user can only access and modify their own tasks.

## Prerequisites

- Python 3.11+
- pip

## Setup

```bash
# Enter the project directory
cd task_api

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

## Authentication Flow

1. **Register** a new account to create your user.
2. **Login** with your credentials to receive a JWT access token (valid for 30 minutes).
3. **Include the token** in the `Authorization` header of all subsequent requests as `Bearer <token>`.

## API Usage

### Register

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "strongpassword"}'
```

### Login

```bash
curl -X POST http://localhost:8000/auth/login \
  -d "username=user@example.com&password=strongpassword"
```

Save the `access_token` from the response.

### Create a Task

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"title": "Finish report", "description": "Q4 financial report", "due_date": "2025-12-31"}'
```

### List Tasks (with filters)

```bash
# Basic list
curl http://localhost:8000/tasks -H "Authorization: Bearer <token>"

# With filters, sorting, and pagination
curl "http://localhost:8000/tasks?status=incomplete&sort_by=due_date&order=asc&skip=0&limit=10" \
  -H "Authorization: Bearer <token>"

# Filter by due date range
curl "http://localhost:8000/tasks?due_after=2025-01-01&due_before=2025-12-31" \
  -H "Authorization: Bearer <token>"
```

### Get a Task

```bash
curl http://localhost:8000/tasks/1 -H "Authorization: Bearer <token>"
```

### Update a Task

```bash
curl -X PUT http://localhost:8000/tasks/1 \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"title": "Updated title", "status": "complete"}'
```

### Delete a Task

```bash
curl -X DELETE http://localhost:8000/tasks/1 \
  -H "Authorization: Bearer <token>"
```

## Query Parameters for List Endpoint

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `skip` | int | `0` | Pagination offset |
| `limit` | int | `20` | Max results (1–100) |
| `status` | string | — | Filter: `"incomplete"` or `"complete"` |
| `due_before` | date | — | Tasks with due_date ≤ this date |
| `due_after` | date | — | Tasks with due_date ≥ this date |
| `sort_by` | string | `"created_at"` | One of: `created_at`, `due_date`, `title`, `status` |
| `order` | string | `"desc"` | `"asc"` or `"desc"` |

## Running Tests

```bash
pytest tests/ -v
```

## Design Decisions

- **SQLite** is used for simplicity; the SQLAlchemy ORM makes it straightforward to switch to PostgreSQL or MySQL.
- **StaticPool** is used in tests so the in-memory SQLite database persists across connections within a test session.
- **Ownership checks are applied at the query level** (`owner_id = current_user.id` in the WHERE clause) rather than filtering after fetch, preventing any information leakage about other users' tasks.
- **`model_dump(exclude_unset=True)`** is used for partial updates so that only explicitly provided fields are modified, preserving existing values for omitted fields.
- **Task status** uses a database-level `Enum` constraint to enforce allowed values (`incomplete`, `complete`).
