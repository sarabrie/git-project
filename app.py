import threading
from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

app = FastAPI()

# אחסון המשלוחים בזיכרון ומונה מזהים
deliveries_db: Dict[int, Dict[str, Any]] = {}
current_id = 1
db_lock = threading.Lock()

# הגדרת מעברי סטטוס חוקיים: created -> in_transit -> delivered
VALID_TRANSITIONS = {
    "created": "in_transit",
    "in_transit": "delivered"
}

VALID_STATUSES = {"created", "in_transit", "delivered"}


# טיפול בשגיאות HTTP והחזרת תשובה במבנה {"error": "..."}
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail)}
    )


# טיפול בשגיאות ולידציה של הבקשה (החזרת 400 במקום 422)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "Invalid request payload or parameters"}
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/deliveries", status_code=status.HTTP_201_CREATED)
async def create_delivery(request: Request):
    global current_id

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Body must be a JSON object")

    recipient = data.get("recipient")
    address = data.get("address")

    if not isinstance(recipient, str) or not recipient.strip():
        raise HTTPException(status_code=400, detail="recipient must be a non-empty string")
    if not isinstance(address, str) or not address.strip():
        raise HTTPException(status_code=400, detail="address must be a non-empty string")

    with db_lock:
        delivery_id = current_id
        current_id += 1
        new_delivery = {
            "id": delivery_id,
            "recipient": recipient,
            "address": address,
            "status": "created"
        }
        deliveries_db[delivery_id] = new_delivery

    return new_delivery


@app.get("/deliveries")
def get_deliveries(status: Optional[str] = None):
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status query parameter")

    with db_lock:
        results = list(deliveries_db.values())

    if status:
        results = [d for d in results if d["status"] == status]

    return results


@app.get("/deliveries/{delivery_id}")
def get_delivery(delivery_id: int):
    with db_lock:
        delivery = deliveries_db.get(delivery_id)
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")
    return delivery


@app.patch("/deliveries/{delivery_id}/status")
async def update_delivery_status(delivery_id: int, request: Request):
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Body must be a JSON object")

    new_status = data.get("status")
    if not new_status or new_status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status value")

    with db_lock:
        delivery = deliveries_db.get(delivery_id)
        if not delivery:
            raise HTTPException(status_code=404, detail="Delivery not found")

        current_status = delivery["status"]

        if new_status == current_status or VALID_TRANSITIONS.get(current_status) != new_status:
            raise HTTPException(
                status_code=409,
                detail=f"Invalid status transition from {current_status} to {new_status}"
            )

        delivery["status"] = new_status
        return delivery


@app.delete("/deliveries/{delivery_id}")
def delete_delivery(delivery_id: int):
    with db_lock:
        delivery = deliveries_db.get(delivery_id)
        if not delivery:
            raise HTTPException(status_code=404, detail="Delivery not found")

        if delivery["status"] != "created":
            raise HTTPException(
                status_code=409,
                detail="Cannot delete delivery that is in transit or delivered",
            )

        del deliveries_db[delivery_id]

    return Response(status_code=status.HTTP_204_NO_CONTENT)
