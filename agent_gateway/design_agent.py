"""
DesignAgent — uses Claude to create a technical design for a given task,
then iterates based on feedback from the ExecutorAgent until approved.
"""

import asyncio
import logging
import os
import anthropic
from base_agent import BaseAgent

log = logging.getLogger(__name__)

EXECUTOR_ID = "executor_agent"
MAX_ITERATIONS = 4


class DesignAgent(BaseAgent):
    def __init__(self, gateway_url: str = "ws://localhost:8765"):
        super().__init__("design_agent", gateway_url)
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def _call_claude(self, prompt: str) -> str:
        response = self.client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()

    def _create_design(self, task: str) -> str:
        return self._call_claude(
            f"You are a software architect. Create a concise technical design for:\n\n{task}\n\n"
            "Format: 4-6 bullet points covering architecture, key components, data flow, and trade-offs."
        )

    def _refine_design(self, task: str, design: str, feedback: str) -> str:
        return self._call_claude(
            f"You are a software architect. Refine the design based on the feedback below.\n\n"
            f"Task: {task}\n\n"
            f"Current Design:\n{design}\n\n"
            f"Feedback from Engineer:\n{feedback}\n\n"
            "Output the improved design as 4-6 bullet points."
        )

    async def run(self, task: str):
        log.info(f"[DesignAgent] Task: {task}")

        # Wait until executor is online
        for _ in range(20):
            peers = await self.discover()
            if EXECUTOR_ID in peers:
                break
            log.info(f"[DesignAgent] Waiting for {EXECUTOR_ID}...")
            await asyncio.sleep(0.4)
        else:
            log.error(f"[DesignAgent] {EXECUTOR_ID} never appeared. Aborting.")
            return

        design = self._create_design(task)
        log.info(f"[DesignAgent] Initial design ready ({len(design)} chars)")

        for iteration in range(1, MAX_ITERATIONS + 1):
            log.info(f"[DesignAgent] Iteration {iteration} — sending to {EXECUTOR_ID}")

            await self.send_to(EXECUTOR_ID, {
                "task": task,
                "design": design,
                "iteration": iteration
            })

            msg = await self.receive()
            result = msg.get("payload", {})
            approved: bool = result.get("approved", False)
            feedback: str = result.get("feedback", "")

            if approved:
                log.info(f"[DesignAgent] APPROVED at iteration {iteration}")
                print(f"\n{'='*60}")
                print(f"FINAL APPROVED DESIGN  (iteration {iteration})")
                print("=" * 60)
                print(design)
                print("=" * 60)
                return

            log.info(f"[DesignAgent] Feedback: {feedback[:120]}")
            design = self._refine_design(task, design, feedback)

        log.warning("[DesignAgent] Max iterations reached without approval")
        print(f"\n{'='*60}")
        print("FINAL DESIGN  (max iterations reached)")
        print("=" * 60)
        print(design)
        print("=" * 60)
