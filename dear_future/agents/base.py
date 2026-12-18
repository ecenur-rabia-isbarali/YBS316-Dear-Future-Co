"""The abstract Agent: one employee of Dear Future Co.

``act()`` is a Template Method: every role follows the same steps
(prepare facts -> build message -> ask the model -> finish), but each subclass
overrides the steps it needs. The same command therefore produces different
behaviour in different roles (polymorphism).
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from ..llm import LLMClient, LLMError


@dataclass
class Task:
    """A unit of work handed to an agent by the Company / CEO."""
    title: str
    instruction: str
    order: dict
    context: dict = field(default_factory=dict)   # earlier agents' outputs
    mode: str = "work"                              # e.g. "plan", "synthesize", "introduce"
    shared_facts: dict = field(default_factory=dict)  # verified numbers from other departments


@dataclass
class AgentReply:
    agent: str
    role: str
    department: str
    model: str
    live: bool
    text: str
    facts: dict = field(default_factory=dict)
    latency_s: float = 0.0
    note: str = ""


class Agent(ABC):
    """Base class for every corporate role."""

    key: str = "agent"           # short id used by the company
    department: str = "General"  # one of the five areas from the course
    prompt_file: str = ""        # file name inside prompts/
    course_position: str = ""    # position number in the course's "50 Positions" list

    def __init__(self, name: str, role: str, llm: LLMClient, prompts_dir: Path) -> None:
        self._name = name
        self._role = role
        self._llm = llm
        self.__system_prompt = (prompts_dir / self.prompt_file).read_text(encoding="utf-8")
        self.__memory: list[AgentReply] = []      # private work history

    # ---- read-only properties (encapsulation) ------------------------------
    @property
    def name(self) -> str:
        return self._name

    @property
    def role(self) -> str:
        return self._role

    @property
    def model(self) -> str:
        return self._llm.label

    @property
    def system_prompt(self) -> str:
        return self.__system_prompt

    @property
    def tasks_done(self) -> int:
        return len(self.__memory)

    # ---- the template method -----------------------------------------------
    def act(self, task: Task) -> AgentReply:
        facts = self.prepare(task)
        message = self.build_message(task, facts)
        note, latency = "", 0.0
        if self._llm.is_live:
            try:
                result = self._llm.chat(self.__system_prompt, message)
                text, latency = result.text, result.latency_s
            except LLMError as exc:          # never crash the whole company
                text = self.offline_draft(task, facts)
                note = f"live call failed ({exc}); rule-based fallback used"
        else:
            text = self.offline_draft(task, facts)
            note = "offline mode: rule-based draft (no API key)"
        reply = AgentReply(agent=self._name, role=self._role, department=self.department,
                           model=self.model, live=self._llm.is_live and not note,
                           text=self.finish(text, task, facts), facts=facts,
                           latency_s=latency, note=note)
        self.__memory.append(reply)
        return reply

    # ---- hooks: subclasses override what they need ---------------------------
    def prepare(self, task: Task) -> dict:
        """Deterministic, tool-like work done in Python before asking the model."""
        return {}

    def build_message(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":   # stand-up: no order, ignore the usual output format
            return ("MORNING STAND-UP - there is no customer order today. Ignore your usual "
                    "output format. Reply with exactly ONE sentence (max 30 words) introducing "
                    "yourself by name and your responsibility in the company.")
        parts = [f"## TASK: {task.title}", task.instruction,
                 "## CUSTOMER ORDER (JSON)", json.dumps(task.order, ensure_ascii=False, indent=2)]
        if facts:
            parts += ["## VERIFIED FACTS (computed by company systems - do not change numbers)",
                      json.dumps(facts, ensure_ascii=False, indent=2, default=str)]
        for author, text in task.context.items():
            parts += [f"## INPUT FROM {author.upper()}", text]
        return "\n\n".join(parts)

    def finish(self, text: str, task: Task, facts: dict) -> str:
        return text.strip()

    def introduce(self) -> AgentReply:
        """Same command for everyone - each role answers in its own way."""
        return self.act(Task(title="Morning stand-up",
                             instruction="Introduce yourself and your responsibility in ONE sentence.",
                             order={}, mode="introduce"))

    @abstractmethod
    def offline_draft(self, task: Task, facts: dict) -> str:
        """Rule-based answer used when no live model is available."""

    def __str__(self) -> str:
        return f"{self._name} | {self._role} | {self.course_position} -> {self.model}"
