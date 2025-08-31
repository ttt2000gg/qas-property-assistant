from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import logging

app = FastAPI()
logger = logging.getLogger(__name__)

# Твои статики (css, js и пр.)
app.mount("/static", StaticFiles(directory="."), name="static")

# 📸 Подключаем папку с фотографиями
app.mount("/photos", StaticFiles(directory="/home/t2g/Codes/work/qas_property/photos"), name="photos")

@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    if os.path.exists(full_path) and full_path != "main.py":
        return FileResponse(full_path)
    return FileResponse("index.html")

if __name__ == "__main__":
    logger.info("Запуск сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
