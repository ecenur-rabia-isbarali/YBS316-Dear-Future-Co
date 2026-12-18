"""Concrete corporate roles of Dear Future Co.

Each class inherits from ``Agent`` and overrides only what is different about
that job. Every class is linked to a position of the course's
"50 Positions and OOP" list (Weeks 12-14):

  Area                               Class                Course position
  Top management & strategy ........ CEOAgent             #01 CEO (Facade & Orchestrator)
  IT, data & product ............... VaultEngineerAgent   #17 Database Administrator (Repository)
  Finance, law & HR ................ LegalCounselAgent    #29 Compliance Specialist (+ #28 Legal Counsel)
  Finance, law & HR ................ CFOAgent             #03 CFO (Encapsulation & Budget Guard)
  Sales, marketing & customer rel. . ConciergeAgent       #37 Customer Success Manager
  Sales, marketing & customer rel. . StorytellerAgent     #34 Content Strategist / Copywriter
  Operations, logistics & sector ... ArchivistAgent       #43 Warehouse Manager (+ #42 Logistics)
"""
from __future__ import annotations

import json
import re

from ..compliance import DEFAULT_RULES, ComplianceGate
from ..scheduling import delivery_schedule, span_years
from .base import Agent, Task


# ===================================================== Top management
class CEOAgent(Agent):
    """Orchestrator: decides who works on a case and signs the final answer."""
    key = "ceo"
    course_position = "#01 CEO - Facade & Orchestrator"
    department = "Top Management & Strategy"
    prompt_file = "ceo.md"

    def prepare(self, task: Task) -> dict:
        return task.shared_facts if task.mode == "synthesize" else {}

    def build_message(self, task: Task, facts: dict) -> str:
        msg = super().build_message(task, facts)
        if task.mode == "plan":
            msg += ("\n\n## OUTPUT\nReturn ONLY a JSON object: "
                    '{"priority": "low|normal|high", "rationale": "...", '
                    '"steps": [{"agent": "<key>", "instruction": "..."}]}')
        return msg

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return ("I am Selin Arda, CEO: I read every case, decide which departments act, "
                    "and sign the final promise we make to a customer.")
        if task.mode == "plan":
            return json.dumps(self.fallback_plan(task.order), indent=2)
        return self._rule_based_synthesis(task)

    # --- planning ---------------------------------------------------------
    @staticmethod
    def fallback_plan(order: dict) -> dict:
        steps = [{"agent": "archivist",
                  "instruction": "Build the storage and delivery plan for every letter."}]
        if order.get("media"):
            steps.append({"agent": "vault",
                          "instruction": "Plan digitisation and long-term preservation of all media."})
        steps.append({"agent": "counsel",
                      "instruction": "Check consent, privacy and long-term delivery risks."})
        steps.append({"agent": "cfo",
                      "instruction": "Prepare the price quote and the escrow plan."})
        steps.append({"agent": "storyteller",
                      "instruction": "Name the package and write the welcome card."})
        span = span_years(order)
        return {"priority": "high" if span >= 10 else "normal",
                "rationale": f"Promise spans {span} years; long promises need legal, "
                             f"financial and preservation guarantees.",
                "steps": steps}

    @staticmethod
    def parse_plan(text: str) -> dict:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("CEO plan has no JSON object")
        plan = json.loads(match.group(0))
        if not isinstance(plan.get("steps"), list):
            raise ValueError("CEO plan has no 'steps' list")
        return plan

    # --- final answer -----------------------------------------------------
    @staticmethod
    def _rule_based_synthesis(task: Task) -> str:
        o = task.order
        f = task.shared_facts
        quote = f.get("quote", {})
        sched = f.get("schedule", {})
        flags = f.get("legal_flags", [])
        lines = [
            f"DECISION: {'ACCEPTED WITH CONDITIONS' if flags else 'ACCEPTED'} - order {o['order_id']} "
            f"({f.get('package_name', 'Dear Future package')})",
            "",
            f"Dear {o['customer']['name']},",
            "",
            f"Thank you for trusting Dear Future Co. with words meant for {o['recipient']['name']}. "
            f"Our whole team reviewed your request. Here is our promise:",
            (f"  - {sched.get('count')} letters delivered together on {sched.get('first')}"
             if sched.get("first") == sched.get("last") else
             f"  - {sched.get('count')} deliveries between {sched.get('first')} and {sched.get('last')}")
            + ", kept in two climate-controlled vaults plus an encrypted digital copy.",
            f"  - Total price: {quote.get('total_try'):,} TRY "
            f"(or {quote.get('upfront_try'):,} TRY if paid upfront). "
            f"{quote.get('escrow_try'):,} TRY of this is held in an independent escrow account "
            f"so every delivery is paid for even if our company changes.",
        ]
        if flags:
            lines.append(f"  - Before we start we need: " + "; ".join(x["action"] for x in flags[:3]) + ".")
        lines += ["",
                  "Next step: sign the attached service agreement and the consent form; "
                  "our concierge will collect the letters from you in person.",
                  "",
                  "With care,", "Selin Arda - CEO, Dear Future Co."]
        return "\n".join(lines)


# ===================================================== Sales & customer relations
class ConciergeAgent(Agent):
    """Front desk: turns the customer's own words into a clear internal brief."""
    key = "concierge"
    course_position = "#37 Customer Success Manager"
    department = "Sales, Marketing & Customer Relations"
    prompt_file = "concierge.md"

    def prepare(self, task: Task) -> dict:
        o = task.order
        if not o:
            return {}
        return {"letters": o["package"]["letters"],
                "media_items": sum(int(m.get("count", 1)) for m in o.get("media", [])),
                "customer_age": o["customer"].get("age")}

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Mira, Letter Concierge: I listen to customers and turn their wishes into a clear brief."
        o = task.order
        media = ", ".join(f"{m.get('count', 1)}x {m['type']}" for m in o.get("media", [])) or "none"
        return "\n".join([
            "CUSTOMER BRIEF",
            f"- Who: {o['customer']['name']} (age {o['customer'].get('age', 'n/a')}, {o['customer'].get('city', '')})",
            f"- For: {o['recipient']['name']} ({o['recipient'].get('relationship', 'recipient')})",
            f"- What: {facts['letters']} letters, schedule '{o['package']['schedule']}', media: {media}",
            f"- Emotional need: {o.get('emotional_need', 'make sure the words arrive, whatever happens')}",
            "- Open questions: who is the back-up contact? may we open sealed media to digitise it?",
        ])


class StorytellerAgent(Agent):
    """Marketing: names the package and writes the welcome card."""
    key = "storyteller"
    course_position = "#34 Content Strategist / Copywriter"
    department = "Sales, Marketing & Customer Relations"
    prompt_file = "storyteller.md"

    def prepare(self, task: Task) -> dict:
        if not task.order:
            return {}
        return {"final_delivery_year": delivery_schedule(task.order)[-1]["date"][:4]}

    def finish(self, text: str, task: Task, facts: dict) -> str:
        return re.sub(r"\n{3,}", "\n\n", text)

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Nova, Brand Storyteller: I give every promise a name and a voice."
        o = task.order
        name = o["recipient"]["name"].split(" ")[0]
        group = o["package"]["schedule"] == "single_date"
        title = f"Opening Day {facts['final_delivery_year']}" if group else f"The {name} Years"
        if group:
            name = "every one of them"
        return "\n".join([
            f"PACKAGE NAME: \"{title}\"",
            "",
            "WELCOME CARD:",
            f"\"Somewhere in the future, {name} will open an envelope and find you there. "
            "We will keep your words safe, dry and on time - every single one.\"",
            "",
            f"SOCIAL POST (only with written permission): \"Some letters are written today and read in "
            f"{facts['final_delivery_year']}.\"",
        ])


# ===================================================== Operations & logistics
class ArchivistAgent(Agent):
    """Operations: when, how and from where every letter is delivered."""
    key = "archivist"
    course_position = "#43 Warehouse Manager (+ #42 Logistics)"
    department = "Operations, Production & Logistics"
    prompt_file = "archivist.md"
    VAULTS = ("Istanbul Tuzla vault (primary)", "Ankara backup vault")

    def prepare(self, task: Task) -> dict:
        sched = delivery_schedule(task.order) if task.order else []
        if not sched:
            return {}
        modes = sorted({s["mode"] for s in sched})
        return {"count": len(sched), "first": sched[0]["date"], "last": sched[-1]["date"],
                "delivery_modes": modes, "vaults": list(self.VAULTS),
                "dates": [f"#{s['letter']} {s['date']}" + (f" (age {s['recipient_age']})"
                                                           if s["recipient_age"] else "")
                          for s in sched]}

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Orhan, Head Archivist: every letter has a shelf, a date and a route - I keep all three."
        d = facts
        shown = d["dates"] if len(d["dates"]) <= 6 else d["dates"][:3] + ["..."] + d["dates"][-2:]
        return "\n".join([
            "DELIVERY & STORAGE PLAN",
            f"- {d['count']} deliveries from {d['first']} to {d['last']}: " + ", ".join(shown),
            f"- Modes: {', '.join(d['delivery_modes'])}",
            f"- Storage: acid-free sealed sleeves, 18 C / 40% humidity, original in {d['vaults'][0]}, "
            f"duplicate set in {d['vaults'][1]}.",
            "- Address check: confirm recipient address 60 days before each delivery; "
            "if unreachable, contact the back-up person on file.",
        ])


# ===================================================== IT, data & product
class VaultEngineerAgent(Agent):
    """IT/Data: keeps voice recordings and photos readable for decades."""
    key = "vault"
    course_position = "#17 Database Administrator - Repository"
    department = "IT, Data & Product"
    prompt_file = "vault_engineer.md"
    FORMATS = {"voice_recording": "FLAC master + MP3 copy + written transcript",
               "photo": "600 dpi TIFF master + JPEG copy",
               "drawing": "600 dpi TIFF scan, original kept physically",
               "video": "FFV1/MKV master + MP4 copy"}
    MIGRATION_EVERY_YEARS = 5

    def prepare(self, task: Task) -> dict:
        if not task.order:
            return {}
        span = span_years(task.order)
        media = [{"type": m["type"], "count": m.get("count", 1),
                  "preservation_format": self.FORMATS.get(m["type"], "PDF/A")}
                 for m in task.order.get("media", [])]
        return {"media": media, "span_years": span,
                "format_migrations": span // self.MIGRATION_EVERY_YEARS,
                "copies": "3 (2 physical vaults + 1 encrypted cloud, AES-256)",
                "integrity": "SHA-256 checksum verified every year"}

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Deniz, Digital Vault Engineer: I make sure a voice recorded today can still be played in 2045."
        lines = ["DIGITAL PRESERVATION PLAN"]
        for m in facts["media"]:
            lines.append(f"- {m['count']}x {m['type']}: {m['preservation_format']}")
        lines += [f"- Copies: {facts['copies']}; {facts['integrity']}",
                  f"- {facts['format_migrations']} planned format migrations over {facts['span_years']} years",
                  "- Recipient gets a printed QR code + a USB card, so no app is needed to listen."]
        return "\n".join(lines)


# ===================================================== Finance, law & HR
class LegalCounselAgent(Agent):
    """Legal: consent, privacy (KVKK/GDPR) and promises that outlive people."""
    key = "counsel"
    course_position = "#29 Compliance Specialist (+ #28 Legal Counsel)"
    department = "Finance, Law & HR"
    prompt_file = "legal_counsel.md"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.__gate = ComplianceGate(DEFAULT_RULES)   # rule objects (Specification pattern)

    def prepare(self, task: Task) -> dict:
        if not task.order:
            return {}
        flags = self.__gate.review(task.order)
        level = "high" if len(flags) >= 3 else "medium" if flags else "low"
        return {"risk_level": level, "flags": flags}

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Lale, Legal & Privacy Counsel: I make sure every promise we sign is lawful and survivable."
        lines = [f"LEGAL REVIEW - risk level: {facts['risk_level'].upper()}"]
        for f in facts["flags"]:
            lines.append(f"- {f['risk']}: {f['action']}")
        lines.append("- Verdict: APPROVE WITH CONDITIONS above. (Not formal legal advice; "
                     "contract must be checked by a licensed lawyer.)")
        return "\n".join(lines)


class CFOAgent(Agent):
    """Finance: exact price, payment options and the escrow reserve."""
    key = "cfo"
    course_position = "#03 CFO - Budget Guard"
    department = "Finance, Law & HR"
    prompt_file = "cfo.md"

    __PRICE_TABLE = {                     # private: only the CFO knows the price list
        "letter_handling": 650,          # TRY per letter
        "storage_per_letter_year": 90,
        "post": 180, "hand_delivery": 2500, "ceremony": 15000,
        "voice_recording": 1500, "photo": 150, "drawing": 80, "video": 2500,
        "escrow_rate": 0.20, "upfront_discount": 0.08,
    }

    def prepare(self, task: Task) -> dict:
        return self._quote(task.order) if task.order else {}

    def _quote(self, order: dict) -> dict:
        p = self.__PRICE_TABLE
        sched = delivery_schedule(order)
        handling = p["letter_handling"] * len(sched)
        storage = p["storage_per_letter_year"] * sum(s["storage_years"] for s in sched)
        if order["package"]["schedule"] == "single_date":   # one ceremony for the group
            delivery = p.get(order["package"].get("delivery_mode", "post"), 0)
        else:
            delivery = sum(p.get(s["mode"], p["post"]) for s in sched)
        media = sum(p.get(m["type"], 0) * int(m.get("count", 1)) for m in order.get("media", []))
        subtotal = handling + storage + delivery + media
        escrow = round((storage + delivery) * p["escrow_rate"])
        total = subtotal + escrow
        return {"lines_try": {"letter_handling": handling, "vault_storage": storage,
                              "deliveries": delivery, "media_digitisation": media,
                              "escrow_reserve": escrow},
                "total_try": total,
                "upfront_try": round(total * (1 - p["upfront_discount"])),
                "monthly_12_try": round(total / 12),
                "escrow_try": escrow}

    def offline_draft(self, task: Task, facts: dict) -> str:
        if task.mode == "introduce":
            return "I am Kerem, CFO: I price every promise so that it is still paid for on the day it is delivered."
        lines = ["PRICE QUOTE (TRY)"]
        for k, v in facts["lines_try"].items():
            lines.append(f"- {k.replace('_', ' ')}: {v:,}")
        lines += [f"- TOTAL: {facts['total_try']:,}  |  upfront (-8%): {facts['upfront_try']:,}  "
                  f"|  12 x {facts['monthly_12_try']:,}",
                  f"- Escrow: {facts['escrow_try']:,} TRY held by an independent trust; "
                  "released only when deliveries happen."]
        return "\n".join(lines)


ROLE_CLASSES = (CEOAgent, ConciergeAgent, ArchivistAgent, VaultEngineerAgent,
                LegalCounselAgent, CFOAgent, StorytellerAgent)
