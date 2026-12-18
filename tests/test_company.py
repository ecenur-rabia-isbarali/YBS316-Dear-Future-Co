"""Offline unit tests: python -m unittest discover tests"""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from dear_future.agents import Agent, CEOAgent, CFOAgent, LegalCounselAgent, Task
from dear_future.compliance import DEFAULT_RULES, ComplianceGate, PolicyRule
from dear_future.company import Company, MessageBus
from dear_future.config import PROMPTS_DIR
from dear_future.llm import LLMClient, LLMError, OfflineClient, OpenAICompatibleClient
from main import STAFF, build_company

ORDER = json.loads((Path(__file__).parent.parent / "scenarios/grandmother_18_letters.json").read_text())


class FakeLLM(LLMClient):
    provider_name = "fake"

    def __init__(self, answer="ok", fail=False):
        super().__init__("fake-model", api_key="sk-SECRET")
        self.answer, self.fail, self.calls = answer, fail, []

    def _complete(self, system_prompt, user_message):
        self.calls.append((system_prompt, user_message))
        if self.fail:
            raise LLMError("boom")
        return self.answer


class OOPTests(unittest.TestCase):
    def test_inheritance(self):
        for cls, *_ in STAFF:
            self.assertTrue(issubclass(cls, Agent))
        with self.assertRaises(TypeError):
            Agent("x", "y", FakeLLM(), PROMPTS_DIR)          # abstract class

    def test_polymorphism_same_command_different_answers(self):
        company = build_company(offline=True)
        answers = {r.text for r in company.standup()}
        self.assertEqual(len(answers), len(STAFF))

    def test_encapsulation_key_and_prices_hidden(self):
        llm = FakeLLM()
        self.assertNotIn("SECRET", repr(llm))
        self.assertFalse(hasattr(llm, "api_key"))
        cfo = CFOAgent("K", "CFO", llm, PROMPTS_DIR)
        self.assertFalse(hasattr(cfo, "PRICE_TABLE"))
        with self.assertRaises(AttributeError):
            cfo.system_prompt = "hacked"                        # read-only property


class BehaviourTests(unittest.TestCase):
    def test_verified_facts_and_system_prompt_sent_to_model(self):
        llm = FakeLLM("quote text")
        cfo = CFOAgent("K", "CFO", llm, PROMPTS_DIR)
        reply = cfo.act(Task("quote", "price it", ORDER))
        system, user = llm.calls[0]
        self.assertIn("Chief Financial Officer", system)
        self.assertIn(str(reply.facts["total_try"]), user)
        self.assertTrue(reply.live)

    def test_fallback_when_provider_fails(self):
        counsel = LegalCounselAgent("L", "Counsel", FakeLLM(fail=True), PROMPTS_DIR)
        reply = counsel.act(Task("review", "check", ORDER))
        self.assertFalse(reply.live)
        self.assertIn("LEGAL REVIEW", reply.text)

    def test_bad_ceo_json_gets_safe_plan_with_mandatory_reviews(self):
        company = build_company(offline=True)
        plan = company._safe_plan(company.staff[0], type("R", (), {"text": "not json"})(), ORDER)
        keys = [s["agent"] for s in plan["steps"]]
        self.assertIn("counsel", keys)
        self.assertIn("cfo", keys)

    def test_ceo_plan_filters_unknown_agents_and_orders_cfo_after_ops(self):
        company = build_company(offline=True)
        text = json.dumps({"priority": "high", "rationale": "x", "steps": [
            {"agent": "cfo", "instruction": "a"}, {"agent": "hacker", "instruction": "b"},
            {"agent": "archivist", "instruction": "c"}]})
        plan = company._safe_plan(company.staff[0], type("R", (), {"text": text})(), ORDER)
        self.assertEqual([s["agent"] for s in plan["steps"]], ["archivist", "counsel", "cfo"])

    def test_end_to_end_offline(self):
        company = build_company(offline=True)
        result = company.handle_order(ORDER)
        self.assertTrue(result.final.text.startswith("DECISION"))
        self.assertGreaterEqual(len(company.bus.history), 10)

    def test_legal_block_cannot_be_overruled_by_ceo(self):
        from dear_future.agents import AgentReply
        final = AgentReply("Selin", "CEO", "Top", "x", True, "DECISION: ACCEPTED - X\nDear ...")
        Company._enforce_legal_block(final, {"legal_verdict": "BLOCK"}, "X")
        self.assertTrue(final.text.startswith("DECISION: ON HOLD"))

    def test_schedule_18_birthdays(self):
        cfo = CFOAgent("K", "CFO", OfflineClient("x"), PROMPTS_DIR)
        facts = cfo.prepare(Task("q", "q", ORDER))
        self.assertGreater(facts["total_try"], facts["escrow_try"])


class ComplianceTests(unittest.TestCase):
    def test_gate_finds_all_four_risks_for_grandmother(self):
        flags = ComplianceGate(DEFAULT_RULES).review(ORDER)
        self.assertEqual(len(flags), 4)

    def test_new_rule_is_one_small_class(self):
        class NoSundayRule(PolicyRule):          # e.g. a future law
            risk, action = "test rule", "test action"
            def is_triggered(self, order): return True
        flags = ComplianceGate([NoSundayRule()]).review(ORDER)
        self.assertEqual(flags[0]["risk"], "test rule")

    def test_every_agent_has_a_course_position(self):
        for cls, *_ in STAFF:
            self.assertTrue(cls.course_position.startswith("#"))


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers["Authorization"] == "Bearer test-key"
        assert body["messages"][0]["role"] == "system"
        data = json.dumps({"choices": [{"message": {"content": "hello from fake server"}}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


class HTTPClientTest(unittest.TestCase):
    def test_openai_compatible_client_against_local_server(self):
        server = HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        class LocalClient(OpenAICompatibleClient):
            provider_name = "local"
            base_url = f"http://127.0.0.1:{server.server_port}/v1"

        result = LocalClient("m", "test-key").chat("sys", "hi")
        server.shutdown(); server.server_close()
        self.assertEqual(result.text, "hello from fake server")


if __name__ == "__main__":
    unittest.main()
