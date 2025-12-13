import uvicorn

from app.api import create_app
from app.scheduler import start_scheduler


app = create_app()


@app.on_event("startup")
def _start_scheduler() -> None:
    start_scheduler()


if __name__ == "__main__":
    start_scheduler()
    uvicorn.run(app, host="0.0.0.0", port=5000)
