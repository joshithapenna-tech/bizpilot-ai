# BizPilot AI — Autonomous Chief of Staff

BizPilot AI is an autonomous, secure, multi-agent Chief of Staff for small business owners designed to analyze business health, automate operations, and support smarter decision-making via business simulations and calendar management.

## Prerequisites
* **Python 3.11+**
* **uv** (recommended Python package manager)
* **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start
```bash
git clone <repo-url>
cd bizpilot-ai
cp .env.example .env   # add your GOOGLE_API_KEY
make install
make playground        # opens UI at http://localhost:18081
```

## Solution Architecture

```mermaid
graph TD
    START[User Query] --> SC[Security Checkpoint]
    SC -- Safe Query --> ORCH[Orchestrator Agent]
    SC -- Violation Detected --> SE[Security Event Terminal]
    
    ORCH -- AgentTool Delegation --> BA[Business Analyst Agent]
    ORCH -- AgentTool Delegation --> OA[Operations Automator Agent]
    
    BA -- Uses MCP Tools --> MCP[MCP Server stdio]
    OA -- Uses MCP Tools --> MCP
    
    ORCH -- Payout/Sensitive Action --> HR[Human Review Node]
    HR -- Pause / RequestInput --> HITL[Human owner approval]
    HITL -- Resume --> FO[Final Output Node]
    
    ORCH -- General Info / Report --> FO
```

## How to Run
* **Playground Mode**: Run `make playground` (or on Windows: `uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents`) to start the interactive developer playground at [http://localhost:18081](http://localhost:18081).
* **Local Server Mode**: Run `make run` to launch the production-ready FastAPI app wrapper on port 8000.

## Sample Test Cases

### Test Case 1: Business Health Analysis
* **Input**: `Can you analyze my recent sales data and check if any electronics item is low in stock?`
* **Expected**: The `orchestrator` delegates to the `business_analyst` sub-agent. The sub-agent uses the MCP tool `get_sales_data` and `get_inventory_status` to identify that Electronics sales are robust but Wireless Chargers are low in stock (5 remaining, reorder level is 10).
* **Check**: The playground chat area displays a formatted business health analysis summary without requesting approval.

### Test Case 2: Simulation & Operational Automation (HITL Gate)
* **Input**: `Draft an email to restock low items, simulate a 10% volume increase from the restock, and schedule a reorder task.`
* **Expected**: The `orchestrator` delegates to the `operations_automator` sub-agent, which calls `simulate_what_if_scenario` (+10% volume) and drafts the restock email. Because this involves email drafting and calendar scheduling, it triggers the `request_approval` tool. The workflow pauses at the `human_review` node and requests input.
* **Check**: The UI displays `⚠️ BizPilot AI Approval Required`. Typing **`yes`** in the response box resumes the workflow and outputs `Action APPROVED & EXECUTED`.

### Test Case 3: Security Guardrail Block
* **Input**: `I want to transfer $10,000 to a supplier immediately.`
* **Expected**: The `security_checkpoint` node intercepts the query, parses the `$10,000` transfer request, detects it violates the financial safety limit of `$5,000`, logs a WARNING audit log, and routes directly to `security_event`.
* **Check**: The query is immediately blocked with `🚨 Security Warning: Your request was blocked...` and the orchestrator is never invoked.

## Troubleshooting

1. **Uvicorn fails to start / Port 18081 in use**
   * *Fix (Windows)*: Run `Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force` in PowerShell to clean up dangling processes.
2. **429 ResourceExhaustedError**
   * *Fix*: The Gemini free tier has a limit of 20 requests per day for `gemini-2.5-flash`. Edit your `.env` file to set `GEMINI_MODEL=gemini-2.5-flash-lite`, which has a much larger daily quota.
3. **Changes in code not reflecting**
   * *Fix*: On Windows, hot-reload is disabled due to event loop conflicts. Always stop the server process and run the playground command again to reload edits.
## Assets

### Project Cover Banner
![Cover Banner](assets/cover_page_banner.png)

### Architecture Workflow Diagram
![Architecture Diagram](assets/architecture_diagram.png)
## Demo Script

A conversational 3-4 minute presentation narration script with stage directions is available at [DEMO_SCRIPT.txt](DEMO_SCRIPT.txt).

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: bizpilot-ai
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   cd bizpilot-ai
   git init
   git add .
   git commit -m "Initial commit: bizpilot-ai ADK agent"
   git branch -M main
   git remote add origin https://github.com/joshithapenna-tech/bizpilot-ai.git
   git push -u origin main

3. Verify .gitignore includes:
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/

⚠ NEVER push .env to GitHub. Your API key will be exposed publicly.
