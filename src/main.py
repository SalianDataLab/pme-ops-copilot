from fastapi import FastAPI
from fastapi.responses import JSONResponse

from src.etl import run_etl

app = FastAPI()


@app.post("/run-etl")
def trigger_etl():
    try:
        run_etl()
        return {"status": "ETL OK"}
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"status": "ERROR", "detail": str(exc)},
        )
