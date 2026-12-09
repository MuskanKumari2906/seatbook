from fastapi import FastAPI
from sqlalchemy import create_engine, text
import redis

app = FastAPI()
engine = create_engine("postgresql+pg8000://app:app@localhost:5433/seatbook")
cache = redis.Redis()

@app.get("/health")
def health():
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"db": "ok", "redis": cache.ping()}