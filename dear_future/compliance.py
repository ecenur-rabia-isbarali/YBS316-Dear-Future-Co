"""Compliance rules as objects (Specification pattern).

Course link: position #29 "Uyum (Compliance) Uzmani" - every legal rule is an
independent PolicyRule object, and a ComplianceGate checks them all. When the
law changes, we add or replace one small class; the gate does not change.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from .scheduling import span_years


class PolicyRule(ABC):
    """One legal rule. Subclasses decide when it applies (polymorphism)."""
    risk: str = ""
    action: str = ""

    @abstractmethod
    def is_triggered(self, order: dict) -> bool:
        """True if this order needs the rule's action."""

    def describe(self, order: dict) -> dict:
        return {"risk": self.risk, "action": self.action}


class PosthumousDeliveryRule(PolicyRule):
    risk = "posthumous delivery"
    action = "name an executor / back-up contact in the contract"
    AGE_LIMIT = 75

    def is_triggered(self, order: dict) -> bool:
        text = (order.get("message", "") + " " + order.get("emotional_need", "")).lower()
        return (order["customer"].get("age", 0) >= self.AGE_LIMIT
                or "no longer" in text or "after i die" in text)


class MinorRecipientRule(PolicyRule):
    risk = "recipient is under 18 today"
    action = "parent/guardian consent and acknowledgement"

    def is_triggered(self, order: dict) -> bool:
        return bool(order["recipient"].get("minor")) or order["package"]["schedule"] == "every_birthday"


class PersonalDataConsentRule(PolicyRule):
    """KVKK / GDPR: voice, photos and drawings are personal data."""
    PLURAL = {"voice_recording": "voice recordings", "photo": "photos",
              "drawing": "drawings", "video": "videos"}

    def is_triggered(self, order: dict) -> bool:
        return bool(order.get("media"))

    def describe(self, order: dict) -> dict:          # overrides the base text
        kinds = " and ".join(sorted({self.PLURAL.get(m["type"], m["type"])
                                     for m in order["media"]}))
        return {"risk": f"personal data ({kinds}) under KVKK/GDPR",
                "action": f"explicit written consent for storing {kinds}"}


class LongPromiseRule(PolicyRule):
    risk = "promise of 10 years or more"
    action = "escrow + successor-company clause"
    YEARS = 10

    def is_triggered(self, order: dict) -> bool:
        return span_years(order) >= self.YEARS


class ComplianceGate:
    """Runs every rule; the rule list is private and fixed at creation."""

    def __init__(self, rules: list[PolicyRule]) -> None:
        self.__rules = tuple(rules)

    def review(self, order: dict) -> list[dict]:
        return [rule.describe(order) for rule in self.__rules if rule.is_triggered(order)]


DEFAULT_RULES = [PosthumousDeliveryRule(), MinorRecipientRule(),
                 PersonalDataConsentRule(), LongPromiseRule()]
