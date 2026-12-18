# Dear Future Co. — an Agentic Imaginary Company

**YBS316 Object-Oriented Programming · Term Project (Agentic Imaginary Company)**
Student: **Ecenur Rabia İşbaralı** · Student No: **20210305058** · Section: **2**
GitHub: **https://github.com/ecenur-rabia-isbarali/YBS316-Dear-Future-Co** · Video: submitted separately (see the PRU Online submission / e-mail)
> *"Your words, on time, whatever happens."*

Dear Future Co. is an imaginary Istanbul company that keeps letters, voice recordings and
photos **today** and delivers them on a chosen **future** date — a birthday, a graduation,
a wedding — even decades later and even if the sender is no longer alive.
The company is run by **7 AI agents** built with object-oriented Python and powered by
**two different LLM providers** (Google Gemini and Groq/GPT-OSS).

## 1. Requirements
- Python 3.9 or newer (tested on 3.9 and 3.13)
- Two free API keys (no credit card needed):
  - Google Gemini → https://aistudio.google.com/apikey
  - Groq → https://console.groq.com/keys

## 2. Setup
```bash
cd dear_future_co
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
# open .env and paste GEMINI_API_KEY and GROQ_API_KEY
```

## 3. Run
```bash
python main.py                                            # main scenario (grandmother, 18 letters)
python main.py --scenario scenarios/school_time_capsule.json   # second scenario
python main.py --standup                                  # same command to all 7 agents (polymorphism)
python main.py --offline                                  # no keys: rule-based drafts, no API calls
python -m unittest discover tests -v                      # 14 offline tests
```
Each run prints the whole conversation and saves three files in `logs/`:
`.log` (console output), `.md` (readable transcript) and `.json` (full trace).
If a key is missing or a provider fails, that agent automatically falls back to a
rule-based draft and the log says so — the company never crashes.

## 4. The agents (linked to the course's "50 Positions and OOP" list)
| Agent | Role | Course position (Weeks 12-14) | Default model |
|---|---|---|---|
| Selin Arda | CEO / orchestrator | #01 CEO - Facade & Orchestrator | Gemini 3.5 Flash-Lite |
| Mira | Customer Success Manager (Letter Concierge) | #37 Customer Success Manager | Groq GPT-OSS 120B |
| Orhan | Warehouse & Delivery Manager (Head Archivist) | #43 Warehouse Manager (+ #42 Logistics) | Groq GPT-OSS 120B |
| Deniz | Database Administrator (Digital Vault) | #17 Database Administrator | Groq GPT-OSS 120B |
| Lale | Compliance & Legal Counsel | #29 Compliance Specialist (+ #28 Legal Counsel) | Gemini 3.5 Flash-Lite |
| Kerem | Chief Financial Officer | #03 CFO - Budget Guard | Gemini 3.5 Flash-Lite |
| Nova | Content Strategist (Brand Storyteller) | #34 Content Strategist / Copywriter | Groq GPT-OSS 120B |

Models can be changed in `.env` (e.g. `GEMINI_MODEL=...`, or `COUNSEL_PROVIDER=ollama`
to run one agent on a local Ollama model).

## 5. Project structure
```
main.py                    entry point (CLI)
dear_future/
  config.py                agent -> provider/model map, reads keys from .env
  scheduling.py            exact dates & storage years (pure Python, no AI)
  company.py               Company (Facade), MessageBus (Mediator), RunLogger (Observer)
  compliance.py            PolicyRule objects + ComplianceGate (Specification pattern)
  llm/base.py              LLMClient (abstract)  - Strategy interface
  llm/providers.py         GeminiClient, GroqClient, OllamaClient, OfflineClient
  agents/base.py           Agent (abstract), Task, AgentReply  - Template Method
  agents/roles.py          7 role subclasses
prompts/                   one system prompt per agent (.md)
scenarios/                 example orders (JSON)
logs/                      run logs (sample runs included)
tests/                     unit tests
report/                    short report (DOCX + PDF)
```

## 6. How one case flows
Customer order → **Concierge** writes a brief → **CEO** plans which departments act (JSON)
→ Archivist → Vault Engineer → Legal Counsel → CFO → Storyteller (each sees earlier reports)
→ **CEO** writes the final decision and letter to the customer.
Company rules: legal and CFO review are mandatory; unknown agents in the CEO plan are ignored;
all dates and prices are computed in Python and given to the models as *verified facts*.

## 7. Sample runs (real LLM answers, saved in `logs/`)
| Log | Scenario | Result |
|---|---|---|
| `20261218_031331_standup.*` | Same command to all 7 agents (polymorphism) | 7/7 live answers |
| `20261218_031449_grandmother_18_letters.*` | Grandmother, 18 birthday letters | 8/8 live, 14 messages, ACCEPTED WITH CONDITIONS, 38,790 TRY, package "Timeless Embrace" |
| `20261218_033651_school_time_capsule.*` | School class time capsule (2036) | 8/8 live, 14 messages, ACCEPT WITH CONDITIONS, 75,920 TRY, package "Dreamtime Reunion" |

Models used: `gemini-3.5-flash-lite` (Gemini) and `openai/gpt-oss-120b` (Groq).
If a model is retired later, list the available ones and change `GEMINI_MODEL` / `GROQ_MODEL` in `.env`.
Free tiers have per-minute limits: if an agent shows "live call failed (HTTP 429)", wait a minute and run again.

## 8. Security
API keys are only read from `.env` (ignored by `.gitignore`). They never appear in code,
prompts, logs or the report; `LLMClient.__repr__` masks them.
