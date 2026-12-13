"""
ExecutorAgent — receives designs from DesignAgent, evaluates them
with Claude as a senior engineer, and replies with approval or specific feedback.
Loops autonomously until the design is approved or the design agent gives up.
"""

import logging
import os
import anthropic
from base_agent import BaseAgent

log = logging.getLogger(__name__)

DESIGN_ID = "design_agent"


class ExecutorAgent(BaseAgent):
    def __init__(self, gateway_url: str = "ws://localhost:8765"):
        super().__init__("executor_agent", gateway_url)
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def _evaluate(self, task: str, design: str, iteration: int) -> tuple[bool, str]:
        response = self.client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            messages=[{
                "role": "user",
                "content": (
                    f"You are a senior engineer reviewing a technical design (iteration {iteration}).\n\n"
                    f"Task: {task}\n\n"
                    f"Design:\n{design}\n\n"
                    "Is this design complete, scalable, and implementable without major gaps?\n"
                    "Reply ONLY with one of:\n"
                    "  APPROVED\n"
                    "  FEEDBACK: <one or two sentences on the most critical missing piece>"
                )
            }]
        )
        text = response.content[0].text.strip()
        if text.upper().startswith("APPROVED"):
            return True, ""
        feedback = text.removeprefix("FEEDBACK:").strip()
        return False, feedback

    async def run(self):
        log.info("[ExecutorAgent] Ready — listening for design reviews")
        while True:
            msg = await self.receive()
            payload = msg.get("payload", {})
            task = payload.get("task", "")
            design = payload.get("design", "")
            iteration = payload.get("iteration", 1)
            sender = msg.get("from", DESIGN_ID)

            log.info(f"[ExecutorAgent] Evaluating iteration {iteration} from {sender!r}")
            approved, feedback = self._evaluate(task, design, iteration)

            await self.send_to(sender, {
                "approved": approved,
                "feedback": feedback,
                "iteration": iteration
            })

            status = "APPROVED" if approved else f"needs work: {feedback[:80]}"
            log.info(f"[ExecutorAgent] Result → {status}")

            if approved:
                break
