# Agentic AI Projects

> Two production-grade agentic AI systems: an autonomous **DevOps SRE Agent** and a **Cross-Agent Collaboration Gateway**.  
> Built with Claude API, Python, WebSockets, Slack, and Docker.

---

## Projects

| Project | Description |
|---------|-------------|
| [`sre_agent/`](#1-devops-on-call-sre-agent) | Autonomous incident triage agent with Slack reporting and human-in-the-loop remediation |
| [`agent_gateway/`](#2-cross-agent-collaboration-gateway) | A2A WebSocket router that enables agents to discover peers and chain autonomously |

---

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)
- (Optional) A Slack Incoming Webhook URL for the SRE agent

---

## 1. DevOps On-Call SRE Agent

### What it does

When a production alert fires, the agent:

1. **Triages** — runs diagnostic tools autonomously (service status, logs, disk, memory, CPU, network)
2. **Analyzes** — uses Claude to identify root cause and assess impact
3. **Reports** — prints a structured incident report to terminal and posts it to Slack
4. **Remediates** — proposes exact fix commands; executes them **only** after you type `/execute`

```
Production alert received
        │
        ▼
┌───────────────────┐
│   Claude (LLM)    │  ◄──── system prompt: SRE persona
│  tool_use loop    │
└────────┬──────────┘
         │  calls diagnostic tools
         ▼
┌──────────────────────────────────────────────────────┐
│  run_diagnostic │ check_service │ get_logs │ check_resources │
└──────────────────────────────────────────────────────┘
         │  results fed back into Claude
         ▼
  Root cause identified
        │
        ├──► Incident report → Terminal
        ├──► Slack Block Kit post (async)
        │
        └──► Proposed fix commands
                    │
             User types /execute
                    │
                    ▼
            Fixes run on system
```

### Project structure

```
sre_agent/
├── agent.py          # Core SREAgent class — Claude API agentic loop
├── tools.py          # Diagnostic tool definitions (Claude schemas + implementations)
├── slack_reporter.py # Slack Incoming Webhook poster with Block Kit
├── main.py           # CLI entry point — alert simulation + /execute gate
├── requirements.txt
└── .env.example
```

### Setup

```bash
cd sre_agent
pip install -r requirements.txt
cp .env.example .env
# Edit .env and fill in your keys
```

**.env**
```
ANTHROPIC_API_KEY=sk-ant-...
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/your/webhook/url
```

### Running

```bash
# PowerShell
$env:ANTHROPIC_API_KEY="sk-ant-..."
$env:SLACK_WEBHOOK_URL="https://hooks.slack.com/..."   # optional

python main.py --alert service_down   # nginx health check failing
python main.py --alert disk           # high disk usage
python main.py --alert oom            # OOM killer triggered
python main.py --alert high_cpu       # CPU spike

# Custom alert
python main.py --custom '{"title": "Redis down", "service": "redis", "host": "prod-db-01"}'
```

### Example output

```
[SRE Agent] Triaging: Health check failing: nginx not responding
--------------------------------------------------

  > check_service({"service": "nginx"})
    ● nginx.service - A high performance web server
       Loaded: loaded (/lib/systemd/system/nginx.service)
       Active: failed (Result: exit-code)

  > get_logs({"target": "nginx", "lines": 30})
    Jun 01 03:15:22 nginx[1234]: bind() to 0.0.0.0:80 failed (98: Address already in use)

  > check_resources({"resource": "network"})
    tcp  LISTEN  0  128  0.0.0.0:80  0.0.0.0:*  users:(("python3",pid=5678))

============================================================
  INCIDENT REPORT
============================================================
  Title     : nginx failed to start — port 80 conflict
  Severity  : P1
  Time      : 2026-06-01T03:17:44

  Root Cause:
  nginx could not bind to port 80 because python3 (PID 5678) is already
  listening on that port, likely a stale development server.

  Impact:
  All HTTP traffic is down. Users cannot reach the application.

  Proposed Fixes (2):
    1. kill -9 5678
    2. systemctl start nginx
============================================================

[Slack] Report sent

Type /execute to run the proposed fixes, or press Enter to skip:
> /execute

[Executing 2 approved fix(es)...]

  [exec] kill -9 5678
  (process killed)

  [exec] systemctl start nginx
  Started nginx.service

[Remediation complete]
```

### Available diagnostic tools

| Tool | Description |
|------|-------------|
| `run_diagnostic` | Run any read-only shell command |
| `check_service` | `systemctl status <service>` (Linux) / `sc query` (Windows) |
| `get_logs` | `journalctl -u <service>` or `tail -n <file>` |
| `check_resources` | disk / memory / cpu / processes / network |

---

## 2. Cross-Agent Collaboration Gateway

### What it does

A centralized WebSocket router that lets multiple AI agents:

- **Register** with a unique ID
- **Discover** which peer agents are currently online
- **Message** any peer directly with a typed JSON payload
- **Broadcast** to all connected agents
- **Chain autonomously** — agents iterate on results without human intervention

```
┌──────────────────────────────────────────────────┐
│              AgentGateway (WebSocket)             │
│                  ws://localhost:8765              │
│                                                  │
│   registry = { agent_id: websocket_connection }  │
│                                                  │
│   register → discover → message → broadcast      │
└───────────────┬──────────────┬───────────────────┘
                │              │
    ┌───────────▼──┐      ┌────▼──────────────┐
    │ DesignAgent  │      │  ExecutorAgent    │
    │              │      │                   │
    │ Claude →     │      │ Claude →          │
    │ creates &    │◄────►│ evaluates design  │
    │ refines      │      │ approved/feedback │
    │ technical    │      │                   │
    │ design       │      │                   │
    └──────────────┘      └───────────────────┘
         Autonomous loop (up to 4 iterations)
```

### Message protocol

All messages are JSON objects sent over WebSocket:

```json
// Register
{ "type": "register", "agent_id": "my_agent" }

// Discover peers
{ "type": "discover" }

// Send to specific agent
{ "type": "message", "to": "executor_agent", "payload": { "design": "..." } }

// Broadcast to all
{ "type": "broadcast", "payload": { "event": "task_complete" } }
```

### Project structure

```
agent_gateway/
├── gateway.py        # WebSocket server — register/discover/message/broadcast
├── base_agent.py     # Reusable agent base class (connect, send_to, receive, discover)
├── design_agent.py   # Creates and iteratively refines a technical design via Claude
├── executor_agent.py # Evaluates designs as a senior engineer — approved or feedback
├── main.py           # Starts gateway + runs the autonomous design loop demo
├── requirements.txt
└── .env.example
```

### Setup

```bash
cd agent_gateway
pip install -r requirements.txt
cp .env.example .env
```

**.env**
```
ANTHROPIC_API_KEY=sk-ant-...
```

### Running

```bash
# PowerShell
$env:ANTHROPIC_API_KEY="sk-ant-..."

# Default task (rate limiter design)
python main.py

# Custom task
python main.py "Design a distributed task queue using Redis with dead-letter support"
python main.py "Build a real-time WebSocket notification system for 100k concurrent users"
```

### Example output

```
08:14:01 [Gateway] Starting on ws://localhost:8765
08:14:01 [Gateway] Registered: 'design_agent'  |  Active agents: ['design_agent']
08:14:01 [Gateway] Registered: 'executor_agent'  |  Active agents: ['design_agent', 'executor_agent']

Task: Build a rate-limiting middleware using token bucket algorithm
Agents connected. Starting autonomous design loop...

08:14:01 [DesignAgent] Initial design ready (612 chars)
08:14:01 [DesignAgent] Iteration 1 — sending to executor_agent
08:14:03 [ExecutorAgent] Evaluating iteration 1
08:14:04 [ExecutorAgent] Result → needs work: Missing Redis key expiry strategy for token buckets
08:14:04 [DesignAgent] Feedback: Missing Redis key expiry strategy for token buckets
08:14:05 [DesignAgent] Iteration 2 — sending to executor_agent
08:14:07 [ExecutorAgent] Evaluating iteration 2
08:14:08 [ExecutorAgent] Result → APPROVED
08:14:08 [DesignAgent] APPROVED at iteration 2

============================================================
FINAL APPROVED DESIGN  (iteration 2)
============================================================
• Token Bucket stored in Redis as HASH: {tokens, last_refill_ts, ttl=3600s}
• Refill on each request: compute elapsed time × rate, cap at bucket capacity
• Atomic check-and-decrement via Redis Lua script to prevent race conditions
• Per-user key format: rate_limit:{user_id} with sliding TTL reset on activity
• Middleware returns 429 + Retry-After header when tokens < 1
• Prometheus counter for rejected requests; Grafana alert at >5% rejection rate
============================================================
```

### Building your own agents

Extend `BaseAgent` and implement your logic:

```python
from base_agent import BaseAgent
import anthropic, os

class MyAgent(BaseAgent):
    def __init__(self, gateway_url="ws://localhost:8765"):
        super().__init__("my_agent", gateway_url)
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    async def run(self):
        peers = await self.discover()        # find other agents
        await self.send_to("other_agent", {"task": "do something"})
        reply = await self.receive()         # wait for response
        print(reply["payload"])
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Claude API (Anthropic) — `claude-sonnet-4-6`, `claude-haiku-4-5` |
| Agent Framework | Custom agentic loops with tool use |
| Transport | WebSockets (`websockets` 12+) |
| Notifications | Slack Incoming Webhooks (Block Kit) |
| Runtime | Python 3.11+, asyncio |
| Diagnostics | Bash / PowerShell subprocess |

---

## Environment Variables

| Variable | Project | Required | Description |
|----------|---------|----------|-------------|
| `ANTHROPIC_API_KEY` | Both | Yes | Anthropic API key |
| `SLACK_WEBHOOK_URL` | sre_agent | No | Slack Incoming Webhook URL |
| `GATEWAY_HOST` | agent_gateway | No | Gateway host (default: localhost) |
| `GATEWAY_PORT` | agent_gateway | No | Gateway port (default: 8765) |

---

## Author

**Md. Asif Shahriar Arpon**
[GitHub](https://github.com/Arpon13) · [LinkedIn](https://www.linkedin.com/in/md-asif-shahriar-arpon-71240a417/) · [Portfolio](https://arpon-portfolio.vercel.app/)
