import os, json, random, asyncio
import httpx
import trafilatura
from bs4 import BeautifulSoup
import google.generativeai as genai
from datetime import datetime
from typing import Any, Dict, List
from .models import Price

# Support both GOOGLE_API_KEY and GEMINI_API_KEY
_GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
genai.configure(api_key=_GOOGLE_API_KEY)

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")

USER_AGENTS = [
	"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
	"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
	"Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
]

async def fetch_readable_text(url: str) -> str:
	last_exc: Exception | None = None
	for attempt in range(4):
		headers = {
			"User-Agent": random.choice(USER_AGENTS),
			"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
			"Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
			"Referer": url,
		}
		try:
			async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0), headers=headers) as client:
				r = await client.get(url, follow_redirects=True)
				if r.status_code in (403, 429) and attempt < 3:
					await asyncio.sleep(1.5 * (attempt + 1))
					continue
				r.raise_for_status()
				html = r.text
				text = trafilatura.extract(html, url=url) or ""
				if not text:
					# Fallback: simple HTML text extraction
					soup = BeautifulSoup(html, "html.parser")
					for tag in soup(["script", "style", "noscript"]):
						tag.extract()
					text = soup.get_text(" ")
				return (text or "").strip()
		except Exception as exc:
			last_exc = exc
			await asyncio.sleep(0.8 * (attempt + 1))
	# If all retries failed, re-raise last
	if last_exc:
		raise last_exc
	return ""

PROMPT = """You extract Egypt construction material prices.
Return STRICT JSON with this schema:
{"records":[{"companyName":str,"material":str,"gradeOrSpec":str|null,"unit":str,"price":number,"currency":"EGP"|"USD","sourceUrl":str,"reportedDate":str|null}]}
Rules:
- Only include real numeric prices from the text
- Prefer EGP; if USD present, keep USD
- reportedDate ISO 8601 if present; else null
Text:
"""

def _strip_code_fences(raw: str) -> str:
	text = raw.strip()
	if text.startswith("```"):
		# remove starting fence line
		lines = text.splitlines()
		# drop first line and trailing fence line if present
		if lines and lines[0].startswith("```"):
			lines = lines[1:]
		if lines and lines[-1].startswith("```"):
			lines = lines[:-1]
		text = "\n".join(lines).strip()
	return text

def _extract_json_substring(raw: str) -> str:
	# Try to find the first {...} that parses
	text = raw
	start = text.find("{")
	while start != -1:
		for end in range(len(text), start, -1):
			snippet = text[start:end]
			try:
				json.loads(snippet)
				return snippet
			except Exception:
				continue
		start = text.find("{", start + 1)
	return raw

def parse_records(js: str) -> List[Dict[str, Any]]:
	text = _strip_code_fences(js)
	try:
		obj = json.loads(text)
		return obj.get("records", [])
	except Exception:
		try:
			clean = _extract_json_substring(text)
			obj = json.loads(clean)
			return obj.get("records", [])
		except Exception:
			return []

async def extract_prices_from_url(url: str) -> List[Price]:
	text = await fetch_readable_text(url)
	if not text:
		return []
	model = genai.GenerativeModel(MODEL_NAME)
	prompt = PROMPT + text + f"\nSource: {url}\nReturn JSON only."
	# Use synchronous API in a thread to avoid ADC requirement of async client
	loop = asyncio.get_event_loop()
	resp = await loop.run_in_executor(None, lambda: model.generate_content(prompt))
	content = resp.text
	records = parse_records(content)
	results: List[Price] = []
	for r in records:
		try:
			results.append(
				Price(
					company_name=r["companyName"].strip()[:200],
					material_name=r["material"].strip().lower(),
					grade_or_spec=(r.get("gradeOrSpec") or None),
					unit=r["unit"].strip().lower(),
					price=float(r["price"]),
					currency=r.get("currency", "EGP").upper(),
					source_url=r.get("sourceUrl", url),
					reported_date=(datetime.fromisoformat(r["reportedDate"]) if r.get("reportedDate") else None),
				)
			)
		except Exception:
			continue
	return results

