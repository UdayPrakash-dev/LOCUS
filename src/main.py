from fastapi import FastAPI

from src.api.health import router

app = FastAPI()

app.include_router(router)


@app.get("/")
def hello():
    return {"message": "Vannakkam"}
