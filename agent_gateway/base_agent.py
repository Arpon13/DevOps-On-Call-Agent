"""
BaseAgent — connects to the gateway, handles registration,
peer discovery, and message send/receive over WebSocket.
"""

import asyncio
import json
import logging
import uuid
import websockets

log = logging.getLogger(__name__)


class BaseAgent:
    def __init__(self, agent_id: str, gateway_url: str = "ws://localhost:8765"):
        self.agent_id = agent_id
        self.gateway_url = gateway_url
        self._ws = None

    async def connect(self):
        """Connect to the gateway and register this agent."""
        self._ws = await websockets.connect(self.gateway_url)
        await self._send({"type": "register", "agent_id": self.agent_id})
        ack = await self._recv()
        if ack.get("type") != "registered":
            raise RuntimeError(f"[{self.agent_id}] Registration failed: {ack}")
        log.info(f"[{self.agent_id}] Connected and registered")

    async def discover(self) -> list[str]:
        """Return a list of currently registered peer agent IDs."""
        await self._send({"type": "discover"})
        resp = await self._recv()
        return resp.get("agents", [])

    async def send_to(self, target_id: str, payload: dict) -> str:
        """Send a JSON payload to a specific agent. Returns a message ID."""
        msg_id = uuid.uuid4().hex[:8]
        await self._send({
            "type": "message",
            "to": target_id,
            "msg_id": msg_id,
            "payload": payload
        })
        return msg_id

    async def receive(self) -> dict:
        """Block until the next inbound message arrives."""
        return await self._recv()

    async def close(self):
        if self._ws:
            await self._ws.close()
            log.info(f"[{self.agent_id}] Disconnected")

    # ── internal helpers ──────────────────────────────────────────────

    async def _send(self, data: dict):
        await self._ws.send(json.dumps(data))

    async def _recv(self) -> dict:
        raw = await self._ws.recv()
        return json.loads(raw)
