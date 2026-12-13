import uvicorn
from fastapi import FastAPI

from api.chat import router as chat_router
from api.workflows import router as workflow_router
from core.lifespan import lifespan

app = FastAPI(title="Multi-agent API", lifespan=lifespan)
app.include_router(chat_router)
app.include_router(workflow_router)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
