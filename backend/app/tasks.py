import asyncio
import logging

from app.database import SessionLocal
from app.services.booking import release_expired_holds

log = logging.getLogger("uvicorn.error")  # uvicorn's logger, so messages show in your terminal
SWEEP_INTERVAL_SECONDS = 30


def _sweep_once() -> None:
    with SessionLocal() as db:
        released = release_expired_holds(db)
    if released:
        log.info("released %d expired holds", released)


async def sweep_loop() -> None:
    while True:
        await asyncio.sleep(SWEEP_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(_sweep_once)  # database work runs off the main event loop
        except Exception:
            log.exception("hold sweep failed")  # one failure must not stop the loop