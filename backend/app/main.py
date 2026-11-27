from fastapi import FastAPI

from app.api.routes.research import router as research_router

app = FastAPI(title="Web Research Agent", version="0.1.0")
app.include_router(research_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
