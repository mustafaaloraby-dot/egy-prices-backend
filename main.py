import os, io, csv
from fastapi import FastAPI, BackgroundTasks, Query, Body, HTTPException
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from typing import Optional, List
from datetime import date
from sqlmodel import select
from .db import init_db, get_session
from .models import Price, Device, Subscription, DailyBest
from .crud import list_prices
from .scheduler import start_scheduler, run_daily_crawl
from .search import search_urls
from .extractor import extract_prices_from_url
from .notify import init_firebase

load_dotenv()

app = FastAPI(title="Egypt Materials Prices API", version="0.1.0")

@app.on_event("startup")
async def on_startup() -> None:
	init_db()
	init_firebase()
	start_scheduler()

@app.get("/v1/prices", response_model=List[Price])
def get_prices(material: Optional[str] = Query(default=None, pattern="^[a-zA-Z]+$"), limit: int = 200) -> List[Price]:
	return list_prices(material=material, limit=limit)

@app.get("/v1/export.csv")
def export_csv(material: Optional[str] = None, limit: int = 1000):
	prices = list_prices(material=material, limit=limit)
	stream = io.StringIO()
	writer = csv.writer(stream)
	writer.writerow(["companyName","material","gradeOrSpec","unit","price","currency","sourceUrl","reportedDate","fetchedAt"])
	for p in prices:
		writer.writerow([
			p.company_name, p.material_name, p.grade_or_spec or "",
			p.unit, p.price, p.currency, p.source_url,
			p.reported_date.isoformat() if p.reported_date else "",
			p.fetched_at.isoformat(),
		])
	stream.seek(0)
	return StreamingResponse(iter([stream.getvalue()]), media_type="text/csv")

@app.post("/v1/reindex")
async def reindex(background_tasks: BackgroundTasks):
	background_tasks.add_task(run_daily_crawl)
	return {"status": "queued"}

@app.post("/v1/ingest")
async def ingest(url: str = Body(..., embed=True)):
	records = await extract_prices_from_url(url)
	from .crud import insert_prices
	inserted = insert_prices(records)
	return {"inserted": inserted}

@app.post("/v1/devices/register")
def register_device(token: str = Body(..., embed=True), platform: str = Body("ios", embed=True)):
	with get_session() as s:
		existing = s.exec(select(Device).where(Device.fcm_token == token)).first()
		if existing:
			return {"status": "ok"}
		s.add(Device(fcm_token=token, platform=platform))
		s.commit()
	return {"status": "ok"}

@app.post("/v1/subscriptions")
def create_subscription(device_token: str = Body(..., embed=True), material: str = Body(..., embed=True),
						min_drop_percent: Optional[float] = Body(1.0, embed=True),
						notify_on_any_change: bool = Body(False, embed=True)):
	material = material.lower()
	if material not in {"steel", "cement"}:
		raise HTTPException(status_code=400, detail="material must be 'steel' or 'cement'")
	with get_session() as s:
		device = s.exec(select(Device).where(Device.fcm_token == device_token)).first()
		if not device:
			raise HTTPException(status_code=404, detail="Device not registered")
		s.add(Subscription(
			device_id=device.id, material_name=material,
			min_drop_percent=min_drop_percent, notify_on_any_change=notify_on_any_change
		))
		s.commit()
	return {"status": "ok"}

@app.get("/v1/changes")
def get_changes(material: str):
	today = date.today()
	with get_session() as s:
		row = s.exec(select(DailyBest).where(DailyBest.material_name == material, DailyBest.as_of_date == today)).first()
		return {"material": material, "todayBest": (row.best_price if row else None)}

@app.get("/v1/debug/extract", response_model=List[Price])
async def debug_extract(url: str):
	# Extract without storing, to validate a source URL returns structured prices
	return await extract_prices_from_url(url)

@app.get("/v1/debug/search")
async def debug_search():
	return await search_urls()

