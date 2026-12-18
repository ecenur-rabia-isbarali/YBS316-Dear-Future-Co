"""The Company (Facade) and its internal MessageBus (Mediator).

Outside code calls one method, ``Company.handle_order(order)``. Inside, agents
never call each other directly: every hand-over goes through the MessageBus,
which records it. That record is the traceable run log the assignment asks for.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from .agents import Agent, AgentReply, CEOAgent, Task


@dataclass
class Message:
    seq: int
    time: str
    sender: str
    receiver: str
    kind: str          # "order", "assignment", "report", "final"
    content: str


class MessageBus:
    """Mediator: the only channel between departments.

    Course link: position #02 COO (Mediator) - units never talk N x N; and #10
    Internal Audit (Observer) - listeners such as RunLogger record every message.
    The history is append-only, like an event log.
    """

    def __init__(self) -> None:
        self.__history: list[Message] = []
        self.__listeners: list[Callable[[Message], None]] = []

    def subscribe(self, listener: Callable[[Message], None]) -> None:
        self.__listeners.append(listener)

    def publish(self, sender: str, receiver: str, kind: str, content: str) -> Message:
        msg = Message(len(self.__history) + 1, datetime.now().strftime("%H:%M:%S"),
                      sender, receiver, kind, content)
        self.__history.append(msg)
        for listen in self.__listeners:
            listen(msg)
        return msg

    @property
    def history(self) -> tuple[Message, ...]:
        return tuple(self.__history)          # read-only copy


@dataclass
class CaseResult:
    order_id: str
    plan: dict
    replies: list[AgentReply] = field(default_factory=list)
    final: AgentReply | None = None


class Company:
    """Facade + orchestrator. The CEO plans, departments work, the CEO signs.

    Course link: position #01 CEO (Facade & Orchestrator) and Week 1 "human
    orchestrator keeps the decisions": company rules (mandatory reviews, step
    order, allowed agents) are fixed in code, not left to the language model.
    """

    MANDATORY = ("counsel", "cfo")   # company policy: no promise without legal + price check
    ORDER_HINT = ("archivist", "vault", "counsel", "cfo", "storyteller")

    def __init__(self, name: str, bus: MessageBus) -> None:
        self.name = name
        self._bus = bus
        self.__staff: dict[str, Agent] = {}

    # ---- staffing ------------------------------------------------------------
    def hire(self, agent: Agent) -> None:
        self.__staff[agent.key] = agent

    @property
    def bus(self) -> MessageBus:
        return self._bus

    @property
    def staff(self) -> tuple[Agent, ...]:
        return tuple(self.__staff.values())

    def _get(self, key: str) -> Agent:
        return self.__staff[key]

    # ---- the same command to everyone (polymorphism demo) -------------------
    def standup(self) -> list[AgentReply]:
        replies = []
        for agent in self.staff:
            r = agent.introduce()
            tag = f"[{r.model}{'' if r.live else ' | ' + r.note}]"
            self._bus.publish(agent.name, "ALL", "standup", f"{tag}\n{r.text}")
            replies.append(r)
        return replies

    # ---- main workflow -------------------------------------------------------
    def handle_order(self, order: dict) -> CaseResult:
        ceo: CEOAgent = self._get("ceo")  # type: ignore[assignment]
        concierge = self._get("concierge")
        self._bus.publish("Customer", concierge.name, "order", order.get("message", ""))

        # 1) front desk writes the brief
        brief = concierge.act(Task("Write the internal customer brief",
                                   "Summarise the request for the team.", order))
        self._report(concierge, ceo.name, brief)
        context = {f"{concierge.name} ({concierge.role})": brief.text}

        # 2) CEO decides who works on the case
        departments = {a.key: f"{a.name} - {a.role}" for a in self.staff
                       if a.key not in ("ceo", "concierge")}
        plan_reply = ceo.act(Task("Plan this case",
                                  "Choose which departments must act, in which order, and "
                                  f"give each a one-line instruction. Departments: {json.dumps(departments)}",
                                  order, dict(context), mode="plan"))
        plan = self._safe_plan(ceo, plan_reply, order)
        self._bus.publish(ceo.name, "ALL", "plan", json.dumps(plan, ensure_ascii=False, indent=2))
        result = CaseResult(order["order_id"], plan, [brief, plan_reply])

        # 3) departments work in turn; each sees what earlier ones wrote
        shared_facts: dict = {}
        for step in plan["steps"]:
            agent = self._get(step["agent"])
            self._bus.publish(ceo.name, agent.name, "assignment", step["instruction"])
            reply = agent.act(Task(step["instruction"], step["instruction"], order, dict(context)))
            self._report(agent, ceo.name, reply)
            context[f"{agent.name} ({agent.role})"] = reply.text
            shared_facts.update(self._facts_for_ceo(agent.key, reply))
            result.replies.append(reply)

        # 4) CEO writes the final answer to the customer
        final = ceo.act(Task("Final decision and customer proposal",
                             "Write the decision and the letter to the customer.",
                             order, context, mode="synthesize", shared_facts=shared_facts))
        self._enforce_legal_block(final, shared_facts, order["order_id"])
        self._bus.publish(ceo.name, "Customer", "final", final.text)
        result.final = final
        return result

    # ---- helpers -------------------------------------------------------------
    @staticmethod
    def _enforce_legal_block(final: AgentReply, facts: dict, order_id: str) -> None:
        """Company rule in code: a legal BLOCK cannot be overruled by the model."""
        if facts.get("legal_verdict") != "BLOCK":
            return
        first, _, rest = final.text.partition("\n")
        if "ON HOLD" in first.upper() or "DECLINE" in first.upper():
            return
        final.text = f"DECISION: ON HOLD (legal block) - {order_id}\n{rest}"
        final.note = (final.note + "; " if final.note else "") + "decision line set by company rule (legal BLOCK)"

    def _report(self, agent: Agent, to: str, reply: AgentReply) -> None:
        tag = f"[{reply.model}{'' if reply.live else ' | ' + reply.note}]"
        self._bus.publish(agent.name, to, "report", f"{tag}\n{reply.text}")

    def _safe_plan(self, ceo: CEOAgent, reply: AgentReply, order: dict) -> dict:
        try:
            plan = ceo.parse_plan(reply.text)
        except (ValueError, json.JSONDecodeError):
            plan = ceo.fallback_plan(order)
            plan["rationale"] += " (CEO output was not valid JSON - rule-based plan used)"
        steps, seen = [], set()
        for s in plan["steps"]:                     # drop unknown/duplicate agents
            key = str(s.get("agent", "")).lower().strip()
            if key in self.__staff and key not in ("ceo", "concierge") and key not in seen:
                steps.append({"agent": key, "instruction": s.get("instruction", "Do your part.")})
                seen.add(key)
        for key in self.MANDATORY:                  # governance rule
            if key not in seen:
                steps.append({"agent": key, "instruction": "Mandatory review (company policy)."})
        steps.sort(key=lambda s: self.ORDER_HINT.index(s["agent"]))  # CFO after ops & vault
        plan["steps"] = steps
        return plan

    @staticmethod
    def _facts_for_ceo(key: str, reply: AgentReply) -> dict:
        facts = reply.facts
        if key == "storyteller":
            for line in reply.text.splitlines():
                if line.upper().startswith("PACKAGE NAME:"):
                    return {"package_name": line.split(":", 1)[1].strip().strip('"*')}
            return {}
        if key == "cfo":
            return {"quote": {k: facts[k] for k in ("total_try", "upfront_try", "escrow_try",
                                                     "monthly_12_try")}}
        if key == "archivist":
            return {"schedule": {k: facts[k] for k in ("count", "first", "last")}}
        if key == "counsel":
            verdict = "BLOCK" if re.search(r"verdict\W*block", reply.text, re.I) else "APPROVE"
            return {"legal_flags": facts["flags"], "risk_level": facts["risk_level"],
                    "legal_verdict": verdict}
        return {}


class RunLogger:
    """Prints every bus message and writes .log, .md transcript and .json trace."""

    def __init__(self, logs_dir: Path, run_name: str) -> None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        logs_dir.mkdir(parents=True, exist_ok=True)
        self.base = logs_dir / f"{stamp}_{run_name}"
        self._lines: list[str] = []

    def line(self, text: str = "") -> None:
        print(text, flush=True)
        self._lines.append(text)

    def on_message(self, m: Message) -> None:
        self.line(f"\n[{m.time}] #{m.seq:02d} {m.kind.upper():<10} {m.sender} -> {m.receiver}")
        self.line("-" * 78)
        self.line(m.content)

    def save(self, bus: MessageBus, result: CaseResult | None) -> list[Path]:
        log = self.base.with_suffix(".log")
        log.write_text("\n".join(self._lines) + "\n", encoding="utf-8")
        trace = self.base.with_suffix(".json")
        trace.write_text(json.dumps({"messages": [asdict(m) for m in bus.history],
                                     "result": asdict(result) if result else None},
                                    ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md = self.base.with_suffix(".md")
        md.write_text("\n\n".join(f"### #{m.seq} {m.kind}: {m.sender} -> {m.receiver} ({m.time})\n\n"
                                  f"```\n{m.content}\n```" for m in bus.history), encoding="utf-8")
        return [log, trace, md]
