import requests


def post_to_slack(webhook_url: str, report: dict) -> bool:
    """Post a structured incident report to a Slack incoming webhook."""
    fixes = report.get("proposed_fixes", [])
    fix_text = "\n".join(f"• `{cmd}`" for cmd in fixes) if fixes else "_None_"

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f":rotating_light: Incident: {report.get('title', 'Unknown')}"
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Severity:*\n{report.get('severity', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Time:*\n{report.get('timestamp', 'N/A')}"}
            ]
        },
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Root Cause:*\n{report.get('root_cause', '_Under investigation_')}"
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Impact:*\n{report.get('impact', '_Unknown_')}"
            }
        },
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Proposed Fixes:*\n{fix_text}"
            }
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": ":pause_button: Awaiting `/execute` approval — no changes applied yet"
                }
            ]
        }
    ]

    try:
        resp = requests.post(
            webhook_url,
            json={"blocks": blocks},
            timeout=5
        )
        return resp.status_code == 200
    except Exception as e:
        print(f"[Slack] Post failed: {e}")
        return False
