"""Optional n8n workflow automation webhook integration."""

import requests

from backend.core.config import Settings, get_settings
from backend.core.logging_config import logger


class N8NWebhookService:
    """Sends optional event notifications to an n8n webhook URL."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def emit_event(self, event_type: str, payload: dict) -> bool:
        """Send an event payload to n8n if N8N_WEBHOOK_URL is configured."""
        url = (self.settings.N8N_WEBHOOK_URL or "").strip()
        if not url:
            return False

        try:
            response = requests.post(
                url,
                json={"event": event_type, "payload": payload},
                timeout=3,
            )
            response.raise_for_status()
            logger.info("Triggered n8n webhook event=%s", event_type)
            return True
        except Exception as exc:
            logger.warning("n8n webhook notification failed (%s): %s", event_type, exc)
            return False
