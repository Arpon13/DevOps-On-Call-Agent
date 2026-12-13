import os
import sys
import json
import argparse
from agent import SREAgent

SAMPLE_ALERTS = {
    "disk": {
        "title": "High disk usage on prod-web-01",
        "host": "prod-web-01",
        "service": "web",
        "metric": "disk_usage",
        "value": "94%",
        "threshold": "85%",
        "env": "production"
    },
    "oom": {
        "title": "OOM killer triggered on api-server",
        "host": "prod-api-01",
        "service": "api",
        "metric": "oom_kill",
        "process": "gunicorn",
        "kill_count": 3,
        "env": "production"
    },
    "service_down": {
        "title": "Health check failing: nginx not responding",
        "host": "prod-lb-01",
        "service": "nginx",
        "metric": "health_check",
        "consecutive_failures": 5,
        "last_ok": "2026-06-01T03:12:00Z",
        "env": "production"
    },
    "high_cpu": {
        "title": "CPU spike on worker node",
        "host": "prod-worker-02",
        "service": "celery",
        "metric": "cpu_usage",
        "value": "98%",
        "duration_minutes": 8,
        "env": "production"
    }
}


def print_report(report: dict):
    print("\n" + "=" * 60)
    print("  INCIDENT REPORT")
    print("=" * 60)
    print(f"  Title     : {report.get('title', 'N/A')}")
    print(f"  Severity  : {report.get('severity', 'N/A')}")
    print(f"  Time      : {report.get('timestamp', 'N/A')}")
    print(f"\n  Root Cause:\n  {report.get('root_cause', 'N/A')}")
    print(f"\n  Impact:\n  {report.get('impact', 'N/A')}")
    fixes = report.get("proposed_fixes", [])
    print(f"\n  Proposed Fixes ({len(fixes)}):")
    for i, cmd in enumerate(fixes, 1):
        print(f"    {i}. {cmd}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="DevOps On-Call SRE Agent — autonomous incident triage with human-in-the-loop remediation"
    )
    parser.add_argument(
        "--alert",
        choices=list(SAMPLE_ALERTS.keys()),
        default="service_down",
        help="Simulate a production alert type"
    )
    parser.add_argument(
        "--custom",
        type=str,
        metavar="JSON",
        help='Custom alert as JSON string, e.g. \'{"title": "DB slow", "service": "postgres"}\''
    )
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY environment variable is not set.")
        print("  Set it: $env:ANTHROPIC_API_KEY='sk-ant-...'  (PowerShell)")
        sys.exit(1)

    if args.custom:
        try:
            alert = json.loads(args.custom)
        except json.JSONDecodeError as e:
            print(f"ERROR: Invalid JSON for --custom: {e}")
            sys.exit(1)
    else:
        alert = SAMPLE_ALERTS[args.alert]

    agent = SREAgent()

    # --- Triage phase ---
    report = agent.handle_alert(alert)

    # --- Display & Slack report ---
    print_report(report)
    agent.post_report(report)

    # --- Human-in-the-loop remediation ---
    fixes = report.get("proposed_fixes", [])
    if not fixes:
        print("\nNo fixes proposed by agent. Investigation complete.")
        return

    print("\nType /execute to run the proposed fixes, or press Enter to skip:")
    try:
        user_input = input("> ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n[Aborted]")
        return

    if user_input == "/execute":
        print(f"\n[Executing {len(fixes)} approved fix(es)...]\n")
        agent.execute_fixes(fixes)
        print("\n[Remediation complete]")
    else:
        print("[Skipped — no changes made to the system]")


if __name__ == "__main__":
    main()
