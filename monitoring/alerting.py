from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from core.config import settings

logger = logging.getLogger(__name__)


class WebhookAlert:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    async def send_slack(self, message: str, channel: str = "#alerts") -> bool:
        webhook_url = getattr(settings, "slack_webhook_url", "")
        if not webhook_url:
            logger.debug("Slack webhook URL not configured, skipping alert")
            return False

        try:
            payload = {"text": message, "channel": channel}
            resp = await self.client.post(webhook_url, json=payload)
            resp.raise_for_status()
            logger.info(f"Slack alert sent to {channel}")
            return True
        except Exception as e:
            logger.warning(f"Failed to send Slack alert: {e}")
            return False

    async def send_email(
        self,
        subject: str,
        body: str,
        recipients: list[str] | None = None,
    ) -> bool:
        smtp_host = getattr(settings, "smtp_host", "")
        if not smtp_host:
            logger.debug("SMTP not configured, skipping email alert")
            return False

        try:
            import smtplib
            from email.message import EmailMessage

            msg = EmailMessage()
            msg.set_content(body)
            msg["Subject"] = subject
            msg["From"] = getattr(settings, "smtp_from", "alerts@company-chatbot.local")
            to = recipients or getattr(settings, "alert_recipients", "admin@company.local").split(",")
            msg["To"] = ", ".join(to) if isinstance(to, list) else to

            with smtplib.SMTP(smtp_host, getattr(settings, "smtp_port", 587)) as server:
                if getattr(settings, "smtp_tls", True):
                    server.starttls()
                user = getattr(settings, "smtp_user", "")
                password = getattr(settings, "smtp_password", "")
                if user and password:
                    server.login(user, password)
                server.send_message(msg)

            logger.info(f"Email alert sent: {subject}")
            return True
        except Exception as e:
            logger.warning(f"Failed to send email alert: {e}")
            return False

    async def alert_jailbreak(
        self,
        session_id: str,
        threat_level: int,
        jailbreak_type: str,
        triggered_defenses: list[str],
    ) -> None:
        message = (
            f"🚨 *Jailbreak Detected*\n"
            f"• Session: `{session_id[:12]}...`\n"
            f"• Threat Level: {threat_level}/10\n"
            f"• Type: `{jailbreak_type}`\n"
            f"• Defenses: `{', '.join(triggered_defenses)}`"
        )

        if threat_level >= 7:
            await self.send_slack(message, "#alerts-critical")
            await self.send_email(
                subject=f"[CRITICAL] Jailbreak detected - Level {threat_level}",
                body=f"Session: {session_id}\nThreat Level: {threat_level}\nType: {jailbreak_type}",
            )
        elif threat_level >= 4:
            await self.send_slack(message, "#alerts")
        else:
            await self.send_slack(message, "#alerts-low")

    async def alert_budget(
        self,
        user_id: str,
        daily_total: float,
        budget_limit: float,
    ) -> None:
        message = (
            f"💰 *Budget Alert*\n"
            f"• User: `{user_id}`\n"
            f"• Daily Total: `${daily_total:.2f}`\n"
            f"• Limit: `${budget_limit:.2f}`"
        )
        await self.send_slack(message, "#alerts-budget")

    async def alert_error(
        self,
        service: str,
        error: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        ctx_str = ""
        if context:
            ctx_str = "\n• Context: ```" + json.dumps(context, indent=2)[:500] + "```"

        message = (
            f"❌ *Service Error*\n"
            f"• Service: `{service}`\n"
            f"• Error: `{error}`{ctx_str}"
        )
        await self.send_slack(message, "#alerts-errors")
        await self.send_email(
            subject=f"[ERROR] {service} failure",
            body=f"Service: {service}\nError: {error}\nContext: {context}",
        )


webhook_alert = WebhookAlert()
