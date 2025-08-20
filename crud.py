from typing import Iterable, List, Optional
from sqlmodel import select
from .models import Material, Company, Price
from .db import get_session

def upsert_material(name: str, unit_default: Optional[str] = None) -> None:
	with get_session() as s:
		existing = s.exec(select(Material).where(Material.name == name)).first()
		if existing:
			if unit_default and existing.unit_default != unit_default:
				existing.unit_default = unit_default
			s.add(existing)
		else:
			s.add(Material(name=name, unit_default=unit_default))
		s.commit()

def upsert_company(name: str, site_url: Optional[str] = None) -> None:
	with get_session() as s:
		existing = s.exec(select(Company).where(Company.name == name)).first()
		if existing:
			if site_url and existing.site_url != site_url:
				existing.site_url = site_url
			s.add(existing)
		else:
			s.add(Company(name=name, site_url=site_url))
		s.commit()

def insert_prices(records: Iterable[Price]) -> int:
	with get_session() as s:
		count = 0
		for r in records:
			s.add(r)
			count += 1
		s.commit()
		return count

def list_prices(material: Optional[str] = None, limit: int = 200) -> List[Price]:
	with get_session() as s:
		query = select(Price).order_by(Price.reported_date.desc().nullslast(), Price.fetched_at.desc())
		if material:
			query = query.where(Price.material_name == material)
		return list(s.exec(query.limit(limit)))

