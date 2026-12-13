"""
Cross-Agent Collaboration Gateway — demo runner.
Starts the WebSocket gateway, then launches DesignAgent and ExecutorAgent.
They iterate autonomously until the design is approved.

Usage:
    python main.py
    python main.py "Build a JWT auth middleware for a FastAPI service"
"""

import asyncio
import logging
import os
import sys

from gateway import AgentGateway
from design_agent import DesignAgent
from executor_agent import ExecutorAgent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    datefmt="%H:%M:%S"
)

GATEWAY_URL = "ws://localhost:8765"
DEFAULT_TASK = (
    "Build a rate-limiting middleware for a REST API using the token bucket algorithm. "
    "It must support per-user limits stored in Redis and return 429 with Retry-After header."
)


async def run_collaboration(task: str):
    design = DesignAgent(GATEWAY_URL)
    executor = ExecutorAgent(GATEWAY_URL)

    # Connect both agents to the gateway
    await asyncio.gather(design.connect(), executor.connect())

    print(f"\nTask: {task}")
    print("Agents connected. Starting autonomous design loop...\n")

    # Run both agents concurrently — they message each other through the gateway
    await asyncio.gather(
        design.run(task),
        executor.run()
    )

    await asyncio.gather(design.close(), executor.close())


async def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY environment variable is not set.")
        print("  Set it: $env:ANTHROPIC_API_KEY='sk-ant-...'  (PowerShell)")
        sys.exit(1)

    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else DEFAULT_TASK

    gateway = AgentGateway(host="localhost", port=8765)
    gateway_task = asyncio.create_task(gateway.start())

    await asyncio.sleep(0.2)  # give gateway time to bind

    try:
        await run_collaboration(task)
    finally:
        gateway_task.cancel()
        try:
            await gateway_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())
