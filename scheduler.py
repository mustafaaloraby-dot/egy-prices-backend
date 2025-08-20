from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from zoneinfo import ZoneInfo
from typing import List, Tuple, Optional
from datetime import date, timedelta
from sqlmodel import select, func
from .search import search_urls, CURATED_SOURCES
from .extractor import extract_prices_from_url
from .crud import insert_prices
from .db import get_session
from .models import Price, DailyBest, Subscription, Device
from .notify import send_price_alert

scheduler = AsyncIOScheduler(timezone=ZoneInfo("Africa/Cairo"))

def upsert_daily_best(material: str) -> Tuple[Optional[float], Optional[float]]:
	today = date.today()
	yesterday = today - timedelta(days=1)
	with get_session() as s:
		# compute today's best
		best_today = s.exec(
			select(func.min(Price.price)).where(
				Price.material_name == material,
				func.date(Price.fetched_at) == today,
			)
		).first()
		today_best = best_today[0] if best_today else None

		# get yesterday best from table
		y_row = s.exec(select(DailyBest).where(DailyBest.material_name == material, DailyBest.as_of_date == yesterday)).first()
		y_best = y_row.best_price if y_row else None

		if today_best is not None:
			s.add(DailyBest(material_name=material, best_price=today_best, currency="EGP", as_of_date=today))
			s.commit()

		return today_best, y_best

async def run_daily_crawl() -> int:
	urls = CURATED_SOURCES + await search_urls()
	total = 0
	for u in urls:
		try:
			records = await extract_prices_from_url(u)
			if records:
				total += insert_prices(records)
		except Exception:
			continue

	# after crawl, compute best and notify
	for mat in ["steel", "cement"]:
		today_best, y_best = upsert_daily_best(mat)
		if today_best is None or y_best is None:
			continue
		if today_best < y_best:
			drop_pct = (y_best - today_best) / y_best * 100.0
			with get_session() as s:
				subs = s.exec(select(Subscription, Device).join(Device, Device.id == Subscription.device_id).where(
					Subscription.material_name == mat
				))
				for sub, device in subs:
					if sub.notify_on_any_change or (sub.min_drop_percent is not None and drop_pct >= sub.min_drop_percent):
						title = f"{mat.title()} price dropped {drop_pct:.1f}%"
						body = f"Best {mat} now {today_best:.2f} EGP (was {y_best:.2f})."
						send_price_alert(device.fcm_token, title, body, data={"material": mat})
	return total

def start_scheduler() -> None:
	trigger = CronTrigger(hour=7, minute=0)  # 07:00 Africa/Cairo
	scheduler.add_job(run_daily_crawl, trigger, id="daily_crawl", replace_existing=True)
	scheduler.start()

