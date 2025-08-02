from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
import os

app = FastAPI()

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