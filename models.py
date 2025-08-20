from typing import Optional
from sqlmodel import SQLModel, Field
from datetime import datetime, date

class Material(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	name: str = Field(index=True, unique=True)
	unit_default: Optional[str] = None

class Company(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	name: str = Field(index=True, unique=True)
	site_url: Optional[str] = None

class Price(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	material_name: str = Field(index=True)
	company_name: str = Field(index=True)
	grade_or_spec: Optional[str] = None
	unit: str
	price: float
	currency: str
	source_url: str
	reported_date: Optional[datetime] = Field(default=None, index=True)
	fetched_at: datetime = Field(default_factory=datetime.utcnow, index=True)

class Device(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	fcm_token: str = Field(index=True, unique=True)
	platform: str = Field(default="ios")
	created_at: datetime = Field(default_factory=datetime.utcnow)

class Subscription(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	device_id: int = Field(foreign_key="device.id", index=True)
	material_name: str = Field(index=True)
	min_drop_percent: Optional[float] = Field(default=1.0)
	notify_on_any_change: bool = Field(default=False)

class DailyBest(SQLModel, table=True):
	id: Optional[int] = Field(default=None, primary_key=True)
	material_name: str = Field(index=True)
	best_price: float
	currency: str
	as_of_date: date = Field(index=True)

