from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
import os
import logging

app = FastAPI()
logger = logging.getLogger(__name__)

app.mount("/static", StaticFiles(directory="."), name="static")
@app.get("/api/district/{district_name}")
def get_district(district_name: str):
    if district_name == "palm_jumeirah":
        return FileResponse("palm_jumeirah.json")
    return {"error": "District not found"}, 404
@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    if os.path.exists(full_path) and full_path != "main.py":
        return FileResponse(full_path)
    return FileResponse("index.html")
if __name__ == "__main__":
    logger.info("Запуск сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")