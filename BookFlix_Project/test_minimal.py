"""Minimal test to isolate the Jinja2 template rendering issue."""
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.testclient import TestClient
from pathlib import Path

app = FastAPI()
templates = Jinja2Templates(directory=str(Path("app/templates")))

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

client = TestClient(app)
r = client.get("/")
print("Status:", r.status_code)
print("Body snippet:", r.text[:200])
