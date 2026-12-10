
import json
import hashlib
from uuid import uuid4
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Header, HTTPException

from adapters.database import (
    create_incident,
    save_incident_state
)

router = APIRouter(
    prefix="/api/v1/incidents",
    tags=["Incidents"]
)

# Project root and upload folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/ingest")
async def ingest_incident(
    disruption_text: str = Form(""),
    order_data: str = Form(...),
    file: UploadFile | None = File(None),
    idempotency_key: str = Header(..., alias="Idempotency-Key")
):
    # 1. Validate the Idempotency-Key
    if not idempotency_key.strip():
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key cannot be empty"
        )

    # 2. Validate purchase order JSON
    try:
        orders = json.loads(order_data)

        if not isinstance(orders, (dict, list)):
            raise ValueError("Order data must be a JSON object or array")

    except (json.JSONDecodeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Invalid order_data JSON"
        )

    # 3. Read the uploaded file, if provided
    file_content = None
    file_name = None

    if file is not None:
        file_content = await file.read()

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty"
            )

        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 10 MB"
            )

        suffix = Path(file.filename or "").suffix.lower()

        if suffix not in [".pdf", ".txt"]:
            raise HTTPException(
                status_code=400,
                detail="Only PDF and TXT files are supported"
            )

        file_name = f"{uuid4().hex}{suffix}"

    # Require either disruption text or an uploaded file
    if not disruption_text.strip() and file_content is None:
        raise HTTPException(
            status_code=400,
            detail="Provide disruption_text or upload a PDF/TXT file"
        )

    # 4. Generate a hash of the complete request
    file_hash = (
        hashlib.sha256(file_content).hexdigest()
        if file_content is not None
        else None
    )

    request_content = {
        "disruption_text": disruption_text,
        "orders": orders,
        "file_hash": file_hash
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request_content,
            sort_keys=True,
            separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()

    # 5. Create a unique incident ID
    incident_id = str(uuid4())

    try:
        incident, created = await create_incident(
            incident_id=incident_id,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            status="PROCESSING"
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not create incident"
        )

    # 6. Handle duplicate requests
    if not created:
        if incident["request_hash"] != request_hash:
            raise HTTPException(
                status_code=409,
                detail="This Idempotency-Key was already used with different data"
            )

        return {
            "incident_id": incident["incident_id"],
            "status": incident["status"],
            "created": False,
            "message": "This request has already been received"
        }

    # 7. Save uploaded file, if any
    saved_file_path = None

    if file_content is not None:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        saved_path = UPLOAD_DIR / file_name
        saved_path.write_bytes(file_content)

        saved_file_path = str(
            saved_path.relative_to(PROJECT_ROOT)
        )

    # 8. Save input data for the next workflow stages
    initial_state = {
        "disruption_text": disruption_text,
        "orders": orders,
        "uploaded_file": saved_file_path,
        "current_stage": "INGESTION_COMPLETED"
    }

    await save_incident_state(
        incident_id=incident["incident_id"],
        current_stage="INGESTION_COMPLETED",
        state=initial_state
    )

    # 9. Return the response
    return {
        "incident_id": incident["incident_id"],
        "status": "PROCESSING",
        "created": True,
        "message": "Incident successfully received",
        "next_stage": "DISRUPTION_ANALYSIS"
    }
from adapters.database import get_incident_details


@router.get("/{incident_id}")
async def get_incident(incident_id: str):

    incident = await get_incident_details(incident_id)

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident