"""
Cross-Agent Collaboration Gateway
A WebSocket router that lets agents register, discover peers,
and exchange JSON payloads over isolated sessions.
"""

import asyncio
import json
import logging
import websockets
from websockets.server import WebSocketServerProtocol

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [Gateway] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)


class AgentGateway:
    """
    Message protocol:
      register  : {"type": "register", "agent_id": "my_agent"}
      discover  : {"type": "discover"}
      message   : {"type": "message", "to": "target_id", "payload": {...}}
      broadcast : {"type": "broadcast", "payload": {...}}
    """

    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.registry: dict[str, WebSocketServerProtocol] = {}

    async def _send(self, ws: WebSocketServerProtocol, data: dict):
        await ws.send(json.dumps(data))

    async def handler(self, websocket: WebSocketServerProtocol):
        agent_id: str | None = None
        try:
            async for raw in websocket:
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    await self._send(websocket, {"type": "error", "detail": "Invalid JSON"})
                    continue

                msg_type = msg.get("type")

                if msg_type == "register":
                    agent_id = msg.get("agent_id", "").strip()
                    if not agent_id:
                        await self._send(websocket, {"type": "error", "detail": "agent_id required"})
                        continue
                    if agent_id in self.registry:
                        await self._send(websocket, {"type": "error", "detail": f"'{agent_id}' already registered"})
                        continue
                    self.registry[agent_id] = websocket
                    log.info(f"Registered: {agent_id!r}  |  Active agents: {list(self.registry)}")
                    await self._send(websocket, {"type": "registered", "agent_id": agent_id})

                elif msg_type == "discover":
                    peers = [aid for aid in self.registry if aid != agent_id]
                    await self._send(websocket, {"type": "peers", "agents": peers})

                elif msg_type == "message":
                    if not agent_id:
                        await self._send(websocket, {"type": "error", "detail": "Register first"})
                        continue
                    target = msg.get("to")
                    target_ws = self.registry.get(target)
                    if target_ws is None:
                        await self._send(websocket, {"type": "error", "detail": f"Agent '{target}' not found"})
                        continue
                    await self._send(target_ws, {
                        "type": "message",
                        "from": agent_id,
                        "to": target,
                        "msg_id": msg.get("msg_id"),
                        "payload": msg.get("payload", {})
                    })

                elif msg_type == "broadcast":
                    if not agent_id:
                        await self._send(websocket, {"type": "error", "detail": "Register first"})
                        continue
                    payload_msg = {
                        "type": "broadcast",
                        "from": agent_id,
                        "payload": msg.get("payload", {})
                    }
                    for aid, ws in list(self.registry.items()):
                        if aid != agent_id:
                            await self._send(ws, payload_msg)

                else:
                    await self._send(websocket, {"type": "error", "detail": f"Unknown message type: {msg_type!r}"})

        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            log.error(f"Handler error for {agent_id!r}: {e}")
        finally:
            if agent_id and agent_id in self.registry:
                del self.registry[agent_id]
                log.info(f"Disconnected: {agent_id!r}  |  Remaining: {list(self.registry)}")

    async def start(self):
        log.info(f"Starting on ws://{self.host}:{self.port}")
        async with websockets.serve(self.handler, self.host, self.port):
            await asyncio.Future()  # run until cancelled
