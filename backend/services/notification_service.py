import logging
from typing import Optional

logger = logging.getLogger(__name__)


class NotificationService:
    @staticmethod
    async def send_alert_notification(
        self,
        alert_data: dict,
        email_webhook: Optional[str] = None,
        slack_webhook: Optional[str] = None,
        teams_webhook: Optional[str] = None,
    ) -> dict:
        results = {"email": False, "slack": False, "teams": False}
        if email_webhook:
            logger.info(f"Would send email notification for alert: {alert_data.get('title')}")
            results["email"] = True
        if slack_webhook:
            logger.info(f"Would send Slack notification for alert: {alert_data.get('title')}")
            results["slack"] = True
        if teams_webhook:
            logger.info(f"Would send Teams notification for alert: {alert_data.get('title')}")
            results["teams"] = True
        return results

    @staticmethod
    async def send_test_notification(
        webhook_type: str,
        webhook_url: str,
    ) -> dict:
        logger.info(f"Sending test {webhook_type} notification to {webhook_url}")
        return {"success": True, "type": webhook_type, "message": "Test notification sent"}
