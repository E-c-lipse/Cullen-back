from fastapi import FastAPI

from app.database import init_db
from app.routers import blood_types, donations, hospitals, inventory, requests, seed, users

app = FastAPI(title="Cullen API", version="0.1.0")

init_db()

app.include_router(hospitals.router, prefix="/hospitals", tags=["hospitals"])
app.include_router(blood_types.router, prefix="/blood-types", tags=["blood_types"])
app.include_router(donations.router, prefix="/donations", tags=["donations"])
app.include_router(requests.router, prefix="/requests", tags=["requests"])
app.include_router(inventory.router, prefix="/inventory", tags=["inventory"])
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(seed.router, prefix="/seed", tags=["seed"])


@app.get("/")
def root():
    return {"message": "Bienvenido a Cullen"}
