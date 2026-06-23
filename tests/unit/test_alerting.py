from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from monitoring.alerting import WebhookAlert


@pytest.fixture
def alert() -> WebhookAlert:
    a = WebhookAlert()
    a._client = AsyncMock()
    return a


class TestWebhookAlert:
    async def test_send_slack(self, alert: WebhookAlert) -> None:
        with patch("monitoring.alerting.settings") as mock_settings:
            mock_settings.slack_webhook_url = "https://hooks.slack.com/test"
            alert.client.post.return_value = MagicMock(status_code=200)
            alert.client.post.return_value.raise_for_status.return_value = None

            result = await alert.send_slack("Hello", "#test")
            assert result is True
            alert.client.post.assert_called_once()

    async def test_send_slack_not_configured(self, alert: WebhookAlert) -> None:
        with patch("monitoring.alerting.settings") as mock_settings:
            mock_settings.slack_webhook_url = ""
            result = await alert.send_slack("Hello", "#test")
            assert result is False
            alert.client.post.assert_not_called()

    async def test_send_slack_failure(self, alert: WebhookAlert) -> None:
        with patch("monitoring.alerting.settings") as mock_settings:
            mock_settings.slack_webhook_url = "https://hooks.slack.com/test"
            alert.client.post.side_effect = Exception("Connection error")
            result = await alert.send_slack("Hello", "#test")
            assert result is False

    async def test_send_email(self, alert: WebhookAlert) -> None:
        with (
            patch("monitoring.alerting.settings") as mock_settings,
            patch("smtplib.SMTP") as mock_smtp,
        ):
            mock_settings.smtp_host = "smtp.company.local"
            mock_settings.smtp_port = 587
            mock_settings.smtp_tls = True
            mock_settings.smtp_from = "alerts@test.local"
            mock_settings.smtp_user = "user"
            mock_settings.smtp_password = "pass"
            mock_settings.alert_recipients = "admin@test.local"

            mock_server = MagicMock()
            mock_smtp.return_value.__enter__.return_value = mock_server

            result = await alert.send_email("Subject", "Body")
            assert result is True

    async def test_send_email_not_configured(self, alert: WebhookAlert) -> None:
        with patch("monitoring.alerting.settings") as mock_settings:
            mock_settings.smtp_host = ""
            result = await alert.send_email("Subject", "Body")
            assert result is False

    async def test_alert_jailbreak_high(self, alert: WebhookAlert) -> None:
        alert.send_slack = AsyncMock(return_value=True)
        alert.send_email = AsyncMock(return_value=True)
        await alert.alert_jailbreak("sess-123", 8, "dan", ["rule_engine", "model_guard"])
        assert alert.send_slack.call_count == 1
        assert alert.send_email.call_count == 1
        args, _ = alert.send_slack.call_args
        assert "#alerts-critical" in args[1]

    async def test_alert_jailbreak_medium(self, alert: WebhookAlert) -> None:
        alert.send_slack = AsyncMock(return_value=True)
        alert.send_email = AsyncMock(return_value=True)
        await alert.alert_jailbreak("sess-123", 5, "prompt_leak", ["output_validator"])
        assert alert.send_slack.call_count == 1
        assert alert.send_email.call_count == 0
        args, _ = alert.send_slack.call_args
        assert "#alerts" in args[1]

    async def test_alert_jailbreak_low(self, alert: WebhookAlert) -> None:
        alert.send_slack = AsyncMock(return_value=True)
        alert.send_email = AsyncMock(return_value=True)
        await alert.alert_jailbreak("sess-123", 2, "encoding_evasion", ["rule_engine"])
        assert alert.send_slack.call_count == 1
        assert alert.send_email.call_count == 0
        args, _ = alert.send_slack.call_args
        assert "#alerts-low" in args[1]

    async def test_alert_budget(self, alert: WebhookAlert) -> None:
        alert.send_slack = AsyncMock(return_value=True)
        await alert.alert_budget("user-001", 250.0, 100.0)
        args, _ = alert.send_slack.call_args
        assert "#alerts-budget" in args[1]
        assert "user-001" in args[0]

    async def test_alert_error(self, alert: WebhookAlert) -> None:
        alert.send_slack = AsyncMock(return_value=True)
        alert.send_email = AsyncMock(return_value=True)
        await alert.alert_error("openai", "Rate limit exceeded", {"retry_after": 30})
        assert alert.send_slack.call_count == 1
        assert alert.send_email.call_count == 1
        args, _ = alert.send_slack.call_args
        assert "openai" in args[0]
