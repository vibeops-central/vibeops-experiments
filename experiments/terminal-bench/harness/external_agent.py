"""A Harbor agent that hands the environment to an agent running outside Harbor.

Harbor builds the task's environment and, afterwards, runs the task's own
verifier. In between, this agent publishes the container's id, waits for a
start signal, and then waits until the outside agent says it is done or the
time limit passes.
"""

import asyncio
import json
import time
from pathlib import Path

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext


class ExternalAgent(BaseAgent):
    def __init__(self, *args, handoff_dir: str, limit_sec: float = 1500, **kwargs):
        super().__init__(*args, **kwargs)
        self.handoff = Path(handoff_dir)
        self.limit_sec = float(limit_sec)

    @staticmethod
    def name() -> str:
        return "external"

    def version(self) -> str:
        return "1.0.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        pass

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        container = (await environment.exec("hostname")).stdout.strip()
        trial = self.logs_dir.parent.name
        slot = self.handoff / trial
        slot.mkdir(parents=True, exist_ok=True)
        (slot / "instruction.md").write_text(instruction)
        (slot / "ready.json").write_text(json.dumps({"trial": trial, "container": container, "ready_at": time.time()}))
        while not (slot / "go").exists():
            await asyncio.sleep(2)
        started = time.time()
        ended_by = "time_limit"
        while time.time() - started < self.limit_sec:
            if (slot / "done").exists():
                ended_by = "agent_done"
                break
            await asyncio.sleep(2)
        record = {"trial": trial, "container": container, "started_at": started, "ended_at": time.time(),
                  "seconds": time.time() - started, "ended_by": ended_by, "limit_sec": self.limit_sec}
        (slot / "end.json").write_text(json.dumps(record))
        (self.logs_dir / "external.json").write_text(json.dumps(record))
