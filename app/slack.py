"""Slack payload builder and sender."""

from __future__ import annotations

import os

import httpx

from app.models import DriftExplanation, SlackAlert


class SlackNotifier:
    def __init__(self, webhook_url: str | None = None) -> None:
        self.webhook_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")

    def build_alert(
        self, explanation: DriftExplanation, channel: str = "#data-alerts"
    ) -> SlackAlert:
        findings_text = (
            "\n".join(
                f"• [{finding.severity.value}] {finding.summary}"
                for finding in explanation.findings
            )
            or "• No drift detected"
        )

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Data Contract Status:* `{explanation.contract}` is *{explanation.status}*",
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Impact:* {explanation.impact.summary}\n*Findings:*\n{findings_text}",
                },
            },
        ]

        return SlackAlert(
            channel=channel,
            text=f"Contract {explanation.contract} status: {explanation.status}",
            blocks=blocks,
        )

    async def send(self, alert: SlackAlert) -> dict:
        if not self.webhook_url:
            return {"sent": False, "reason": "missing_webhook"}

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(self.webhook_url, json=alert.model_dump())
            response.raise_for_status()
        return {"sent": True}
