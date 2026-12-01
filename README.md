# Device API

A small modular FastAPI service for registering and managing network devices. Routes handle HTTP requests, the service layer applies device rules, the SQLAlchemy repository persists data to SQLite, and the events module creates alerts when a device goes offline.

The app initializes a local SQLite database (`netpulse.db`) with device and alert tables on startup. Device and alert routes use the SQLAlchemy repository, so records persist across server restarts.

## Setup

From the project root, create and activate a virtual environment, then install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

Start the development server from the project root:

```bash
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the interactive Swagger UI. The generated OpenAPI document is at [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json).

Uvicorn is the ASGI server, and FastAPI is the ASGI application it serves. ASGI supports asynchronous endpoints such as the simulated probe, unlike the older synchronous WSGI interface. In this small lab, the async probe endpoint does a synchronous SQLAlchemy lookup before awaiting the simulated probe; that lookup can briefly block the event loop. For production database work, prefer a synchronous `def` route for the lookup (FastAPI runs it in a worker thread) or use an async database driver.

Run the standalone asynchronous probe timing demo from the project root (no database or API server required):

```bash
python -m examples.async_probe_demo
```

Run the standalone SQLite CRUD demo from the project root. It uses a temporary database and does not touch `netpulse.db`:

```bash
python -m examples.sqlite_crud_demo
```

## Endpoints

- `POST /devices` registers a device and returns `201`.
- `GET /devices` lists registered devices.
- `GET /devices/summary` returns device totals, status counts, and sorted unique device types.
- `GET /devices/{device_id}` retrieves a device.
- `PATCH /devices/{device_id}/status` updates a device to `online` or `offline`.
- `GET /alerts` lists offline alerts. An alert is created when an existing device changes from `online` to `offline`.
- `GET /health` returns `{"status":"ok"}`.

Device types are `router`, `switch`, or `server`; IP addresses must be IPv4. Status defaults to `online` when omitted during registration.

## Tests

Run the service tests from the project root:

```bash
python -m pytest -q
```
