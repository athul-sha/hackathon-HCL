
import asyncio
from adapters.database import init_db, create_incident, get_incident

async def test():
    await init_db()

    incident, created = await create_incident(
        incident_id="test-001",
        idempotency_key="test-key-001",
        request_hash="test-payload-hash"
    )

    print("Incident:", incident)
    print("Created:", created)

    result = await get_incident("test-001")
    print("Retrieved:", result)


asyncio.run(test())
