import os
import json
from datetime import datetime
import anthropic
from tools import DIAGNOSTIC_TOOLS, execute_tool
from slack_reporter import post_to_slack

SYSTEM_PROMPT = """You are an autonomous on-call SRE agent. When you receive a production alert:

1. DIAGNOSE — Use the diagnostic tools to gather evidence: check service status, fetch logs,
   inspect resource usage. Run as many tools as needed to find the root cause.

2. ANALYZE — Identify the exact root cause and which services/users are affected.

3. REPORT — Output a single JSON block with this exact structure (no other text after it):
{
  "title": "concise incident title",
  "severity": "P1|P2|P3|P4",
  "root_cause": "detailed technical explanation of what caused the issue",
  "impact": "what is broken, who is affected, data risk level",
  "proposed_fixes": ["exact command 1", "exact command 2"]
}

Severity guide: P1=full outage, P2=major degraded, P3=minor issue, P4=informational.
Proposed fixes must be precise shell commands targeting the identified root cause.
Do NOT execute any fix commands — only diagnose and propose."""


class SREAgent:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self.slack_webhook = os.environ.get("SLACK_WEBHOOK_URL", "")
        self.model = "claude-sonnet-4-6"

    def handle_alert(self, alert: dict) -> dict:
        messages = [
            {
                "role": "user",
                "content": (
                    f"Production alert received:\n\n"
                    f"{json.dumps(alert, indent=2)}\n\n"
                    f"Run diagnostics and produce the incident report JSON."
                )
            }
        ]

        print(f"\n[SRE Agent] Triaging: {alert.get('title', str(alert))}")
        print("-" * 50)

        while True:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=DIAGNOSTIC_TOOLS,
                messages=messages
            )

            tool_uses = [b for b in response.content if b.type == "tool_use"]

            if tool_uses:
                tool_results = []
                for tu in tool_uses:
                    print(f"\n  > {tu.name}({json.dumps(tu.input)})")
                    result = execute_tool(tu.name, tu.input)
                    short = result[:300] + "..." if len(result) > 300 else result
                    print(f"    {short}")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tu.id,
                        "content": result
                    })
                messages.append({"role": "assistant", "content": response.content})
                messages.append({"role": "user", "content": tool_results})

            if response.stop_reason == "end_turn":
                text_blocks = [b for b in response.content if b.type == "text"]
                if text_blocks:
                    raw = text_blocks[-1].text
                    try:
                        start = raw.index("{")
                        end = raw.rindex("}") + 1
                        report = json.loads(raw[start:end])
                    except (ValueError, json.JSONDecodeError):
                        report = {
                            "title": "Report parse error",
                            "severity": "P2",
                            "root_cause": raw,
                            "impact": "Unknown",
                            "proposed_fixes": []
                        }
                    report["timestamp"] = datetime.now().isoformat(timespec="seconds")
                    return report
                break

        return {
            "title": "No report generated",
            "severity": "P2",
            "root_cause": "Agent did not produce a report.",
            "impact": "Unknown",
            "proposed_fixes": [],
            "timestamp": datetime.now().isoformat(timespec="seconds")
        }

    def post_report(self, report: dict):
        if self.slack_webhook:
            ok = post_to_slack(self.slack_webhook, report)
            status = "sent" if ok else "FAILED"
            print(f"\n[Slack] Report {status}")
        else:
            print("\n[Slack] No webhook configured — skipping")

    def execute_fixes(self, commands: list[str]) -> list[dict]:
        from tools import _safe_run
        results = []
        for cmd in commands:
            print(f"\n  [exec] {cmd}")
            output = _safe_run(cmd)
            print(f"  {output[:400]}")
            results.append({"command": cmd, "output": output})
        return results
