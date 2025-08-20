import os
from typing import Dict, Optional
import firebase_admin
from firebase_admin import credentials, messaging

_firebase_initialized = False

def init_firebase() -> None:
	global _firebase_initialized
	if _firebase_initialized:
		return
	creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
	if not creds_path or not os.path.exists(creds_path):
		return
	cred = credentials.Certificate(creds_path)
	firebase_admin.initialize_app(cred)
	_firebase_initialized = True

def send_price_alert(token: str, title: str, body: str, data: Optional[Dict[str, str]] = None) -> None:
	if not _firebase_initialized:
		return
	message = messaging.Message(
		token=token,
		notification=messaging.Notification(title=title, body=body),
		data=data or {},
	)
	try:
		messaging.send(message)
	except Exception:
		pass

