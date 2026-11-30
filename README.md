# Delivery API

A small REST API for managing deliveries, built with FastAPI and packaged with Docker. Data is kept in memory and is lost on restart.

## Endpoints
| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/deliveries` | Create a delivery (`recipient`, `address`) |
| GET | `/deliveries` | List deliveries, optionally filtered by `?status=` |
| GET | `/deliveries/{id}` | Get one delivery |
| PATCH | `/deliveries/{id}/status` | Advance the status |
| DELETE | `/deliveries/{id}` | Delete a delivery that is still `created` |

Status flow: `created` → `in_transit` → `delivered`. Invalid transitions return 409. Errors have the form `{"error": "..."}`.

## Running with Docker
```sh
docker build -t delivery-api .
docker run -p 8080:8080 delivery-api
```
Interactive docs: http://localhost:8080/docs

## Running without Docker
```sh
pip install -r requirements.txt
uvicorn app:app --port 8080
```
