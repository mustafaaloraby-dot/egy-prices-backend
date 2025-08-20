import os, httpx

SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")

CURATED_SOURCES = [
	# Steel (often updated daily by retailers/distributors)
	"https://elkadysteel.com/en/blogs/Iron-price-today",
	# Cement (market rate aggregators)
	"https://www.cementintel.com/cement-prices-in-egypt-latest-market-rates/",
	# Finance/commodities hub (overview)
	"https://www.arabfinance.com/Home/Prices/en",
]

QUERIES = [
	"steel price Egypt today ezz",
	"cement price Egypt today lafarge",
	"cement price Egypt today suez",
	"steel rebar price Egypt today",
	"سعر الحديد اليوم مصر",
	"سعر الاسمنت اليوم مصر",
	"سعر طن الحديد اليوم عز",
	"سعر طن الاسمنت اليوم مصر",
]

async def search_urls() -> list[str]:
	urls: list[str] = list(CURATED_SOURCES)
	if not SERPER_API_KEY:
		return urls
	async with httpx.AsyncClient(timeout=20) as client:
		for q in QUERIES:
			resp = await client.post(
				"https://google.serper.dev/search",
				headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
				json={"q": q, "gl": "eg", "hl": "en", "num": 10},
			)
			data = resp.json()
			for item in data.get("organic", []):
				u = item.get("link")
				if u:
					urls.append(u)
	# dedupe
	return list(dict.fromkeys(urls))[:80]

