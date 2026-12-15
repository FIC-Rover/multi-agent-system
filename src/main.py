import uvicorn
from fastapi import FastAPI

from api.chat import router
from core.lifespan import lifespan

app = FastAPI(title="Multi-agent systems", lifespan=lifespan)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
