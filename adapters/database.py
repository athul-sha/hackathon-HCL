
import aiosqlite
import json
from pathlib import Path
from datetime import datetime, timezone


# Keep the database in the main project folder,
# regardless of where Uvicorn is started.
DATABASE_URL = str(
    Path(__file__).resolve().parent.parent / "supplyguard.db"
)


def current_time():
    return datetime.now(timezone.utc).isoformat()


def to_json(data):
    return json.dumps(data, default=str)


async def get_connection():
    db = await aiosqlite.connect(DATABASE_URL)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON")
    return db


# --------------------------------------------------
# 1. INITIALIZE DATABASE
# --------------------------------------------------

async def init_db():
    db = await get_connection()

    try:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                incident_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                confidence_score REAL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS incident_states (
                incident_id TEXT PRIMARY KEY,
                current_stage TEXT NOT NULL,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(incident_id)
                    ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS mitigation_reports (
                incident_id TEXT PRIMARY KEY,
                report_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(incident_id)
                    ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL UNIQUE,
                approval_status TEXT NOT NULL DEFAULT 'PENDING',
                approved_at TEXT,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(incident_id)
                    ON DELETE CASCADE
            )
        """)

        await db.commit()

    finally:
        await db.close()


# --------------------------------------------------
# 2. CREATE INCIDENT + IDEMPOTENCY
# --------------------------------------------------

async def create_incident(
    incident_id,
    idempotency_key,
    request_hash,
    status="PROCESSING",
    confidence_score=None
):
    """
    Creates an incident only once for an Idempotency-Key.

    Returns:
        (incident_data, created)

    created = True  -> New incident
    created = False -> Existing incident
    """

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        now = current_time()

        cursor = await db.execute("""
            INSERT OR IGNORE INTO incidents (
                incident_id,
                idempotency_key,
                request_hash,
                status,
                confidence_score,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            incident_id,
            idempotency_key,
            request_hash,
            status,
            confidence_score,
            now,
            now
        ))

        created = cursor.rowcount == 1

        cursor = await db.execute("""
            SELECT * FROM incidents
            WHERE idempotency_key = ?
        """, (idempotency_key,))

        row = await cursor.fetchone()

        await db.commit()

        return dict(row), created

    except Exception:
        await db.rollback()
        raise

    finally:
        await db.close()


# --------------------------------------------------
# 3. GET INCIDENT
# --------------------------------------------------

async def get_incident(incident_id):
    db = await get_connection()

    try:
        cursor = await db.execute("""
            SELECT * FROM incidents
            WHERE incident_id = ?
        """, (incident_id,))

        row = await cursor.fetchone()

        return dict(row) if row else None

    finally:
        await db.close()


# --------------------------------------------------
# 4. SAVE WORKFLOW STATE
# --------------------------------------------------

async def save_incident_state(
    incident_id,
    current_stage,
    state
):
    """
    Saves intermediate workflow data.

    Example stages:
    EXTRACTION_COMPLETED
    CONTRACT_RETRIEVAL_COMPLETED
    FINANCIAL_CALCULATION_COMPLETED
    PAUSED_FOR_APPROVAL
    """

    db = await get_connection()

    try:
        await db.execute("""
            INSERT INTO incident_states (
                incident_id,
                current_stage,
                state_json,
                updated_at
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(incident_id)
            DO UPDATE SET
                current_stage = excluded.current_stage,
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
        """, (
            incident_id,
            current_stage,
            to_json(state),
            current_time()
        ))

        await db.commit()

    finally:
        await db.close()


async def get_incident_state(incident_id):
    db = await get_connection()

    try:
        cursor = await db.execute("""
            SELECT * FROM incident_states
            WHERE incident_id = ?
        """, (incident_id,))

        row = await cursor.fetchone()

        if not row:
            return None

        result = dict(row)
        result["state_json"] = json.loads(result["state_json"])

        return result

    finally:
        await db.close()


# --------------------------------------------------
# 5. SAVE MITIGATION REPORT
# --------------------------------------------------

async def save_mitigation_report(incident_id, report):
    db = await get_connection()

    try:
        await db.execute("""
            INSERT INTO mitigation_reports (
                incident_id,
                report_json,
                updated_at
            )
            VALUES (?, ?, ?)

            ON CONFLICT(incident_id)
            DO UPDATE SET
                report_json = excluded.report_json,
                updated_at = excluded.updated_at
        """, (
            incident_id,
            to_json(report),
            current_time()
        ))

        await db.commit()

    finally:
        await db.close()


async def get_mitigation_report(incident_id):
    db = await get_connection()

    try:
        cursor = await db.execute("""
            SELECT report_json FROM mitigation_reports
            WHERE incident_id = ?
        """, (incident_id,))

        row = await cursor.fetchone()

        if not row:
            return None

        return json.loads(row["report_json"])

    finally:
        await db.close()


# --------------------------------------------------
# 6. UPDATE INCIDENT STATUS
# --------------------------------------------------

async def update_incident_status(
    incident_id,
    status,
    confidence_score=None
):
    db = await get_connection()

    try:
        await db.execute("""
            UPDATE incidents
            SET status = ?,
                confidence_score = COALESCE(?, confidence_score),
                updated_at = ?
            WHERE incident_id = ?
        """, (
            status,
            confidence_score,
            current_time(),
            incident_id
        ))

        await db.commit()

    finally:
        await db.close()


# --------------------------------------------------
# 7. HUMAN APPROVAL
# --------------------------------------------------

async def record_approval(incident_id):
    """
    Records approval after the API has authenticated
    the X-API-Key and verified that the incident is paused.
    """

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        cursor = await db.execute("""
            SELECT status FROM incidents
            WHERE incident_id = ?
        """, (incident_id,))

        incident = await cursor.fetchone()

        if not incident:
            await db.rollback()
            return False

        if incident["status"] != "PAUSED_HITL_REQUIRED":
            await db.rollback()
            return False

        await db.execute("""
            INSERT INTO approvals (
                incident_id,
                approval_status,
                approved_at
            )
            VALUES (?, 'APPROVED', ?)

            ON CONFLICT(incident_id)
            DO UPDATE SET
                approval_status = 'APPROVED',
                approved_at = excluded.approved_at
        """, (
            incident_id,
            current_time()
        ))

        await db.execute("""
            UPDATE incidents
            SET status = 'PROCESSING',
                updated_at = ?
            WHERE incident_id = ?
        """, (
            current_time(),
            incident_id
        ))

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise

    finally:
        await db.close()


async def get_approval(incident_id):
    db = await get_connection()

    try:
        cursor = await db.execute("""
            SELECT * FROM approvals
            WHERE incident_id = ?
        """, (incident_id,))

        row = await cursor.fetchone()

        return dict(row) if row else None

    finally:
        await db.close()


# --------------------------------------------------
# 8. GET COMPLETE INCIDENT DETAILS
# --------------------------------------------------

async def get_incident_details(incident_id):
    incident = await get_incident(incident_id)

    if not incident:
        return None

    state = await get_incident_state(incident_id)
    report = await get_mitigation_report(incident_id)
    approval = await get_approval(incident_id)

    return {
        "incident": incident,
        "workflow_state": state,
        "mitigation_report": report,
        "approval": approval
    }
