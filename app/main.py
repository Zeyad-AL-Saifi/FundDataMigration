from fastapi import FastAPI

from app.api import migration, reports, validation

app = FastAPI(title="Fund Payment Migration", version="1.0.0")

app.include_router(validation.router)
app.include_router(migration.router)
app.include_router(reports.router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
