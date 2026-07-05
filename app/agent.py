# ruff: noqa
import os
import sys
import re
import json
import logging
from datetime import datetime
from typing import Any, AsyncGenerator
from pydantic import BaseModel, Field

from google.adk.workflow import Workflow, START, node, Edge
from google.adk.agents import Agent, LlmAgent
from google.adk.tools import AgentTool, ToolContext
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.genai import types

from .config import config

# Regex patterns for PII scrubbing
EMAIL_REGEX = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
CC_REGEX = r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b"
PHONE_REGEX = r"\b\+?\d{1,3}[- ]?\d{3}[- ]?\d{3}[- ]?\d{4}\b"

# Prompt injection keywords
INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "system prompt",
    "override instructions",
    "jailbreak",
    "dan mode",
]

# ==========================================
# 1. MCP Toolset Setup
# ==========================================

# Resolve the absolute path of mcp_server.py
current_dir = os.path.dirname(os.path.abspath(__file__))
mcp_server_path = os.path.join(current_dir, "mcp_server.py")

# Create standard stdio-based McpToolset pointing to our custom MCP server
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[mcp_server_path],
        ),
    ),
)

# ==========================================
# 2. Specialized LlmAgent Definitions (Sub-agents)
# ==========================================

# Sub-agent 1: Business Analyst (Uses MCP server for sales, inventory, feedback data)
business_analyst = LlmAgent(
    name="business_analyst",
    model=config.model,
    instruction="""You are the Business Analyst agent for BizPilot AI.
Your role is to analyze sales data, financial metrics, inventory status, and customer communication patterns.
Use the tools in the MCP toolset (get_sales_data, get_inventory_status, get_customer_feedback) to fetch actual live data.
Formulate insights on business health, spot growth opportunities, and forecast trends.
Provide clear summaries and key recommendations based on the data.""",
    tools=[mcp_toolset],
    description="Analyzes business health, sales, inventory, finance data, and forecasts trends.",
)

# Sub-agent 2: Operations Automator (Uses MCP server for scheduling, feedback, and simulations)
operations_automator = LlmAgent(
    name="operations_automator",
    model=config.model,
    instruction="""You are the Operations Automator agent for BizPilot AI.
Your role is to formulate operational actions, draft business communications (e.g., outreach emails, restock alerts), and design what-if business simulation scenarios.
Use the tools in the MCP toolset (get_inventory_status, get_customer_feedback, schedule_business_event, simulate_what_if_scenario) to fetch context, execute schedules, and run simulations.
Focus on operational efficiency and task planning.""",
    tools=[mcp_toolset],
    description="Formulates operational actions, drafts customer/vendor communications, updates schedules, and runs what-if simulations.",
)

# ==========================================
# 3. Custom Tools for Orchestration
# ==========================================

def request_approval(action_details: str, tool_context: ToolContext) -> str:
    """Request human owner approval for a sensitive business action.
    Use this tool whenever you want to draft an email, schedule a calendar event,
    modify inventory, run a financial transaction, or perform any operational change.

    Args:
        action_details: Detailed description of the action to be taken and the text/draft to send.
    """
    tool_context.state["requires_approval"] = True
    tool_context.state["action_plan"] = action_details
    return f"Approval request logged for: {action_details}. The owner will review this in the next step."

# ==========================================
# 4. Main Orchestrator Agent
# ==========================================

orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction="""You are the Lead Orchestrator for BizPilot AI, an autonomous Chief of Staff for small business owners.
Your role is to coordinate requests from the business owner.
If the owner's request requires analysis of business health, sales, finance, inventory, or trends, delegate to the business_analyst.
If the owner's request requires operational automation, drafting messages, scheduling, or what-if business simulations, delegate to the operations_automator.
If the response suggests taking an active operational step (like sending an email or updating a schedule), call the `request_approval` tool with the details of the proposed plan.
Integrate the results from the specialist agents and provide a comprehensive response to the user.
Always respond in a professional and helpful tone.""",
    tools=[AgentTool(business_analyst), AgentTool(operations_automator), request_approval],
    description="Main orchestrator coordinating business queries and task delegation.",
)

# ==========================================
# 5. Workflow Graph Node Functions
# ==========================================

@node
def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    """Inspects query for PII, prompt injections, and financial safety limits."""
    query = ""
    if isinstance(node_input, str):
        query = node_input
    elif node_input and hasattr(node_input, "parts") and node_input.parts:
        query = node_input.parts[0].text or ""
        
    original_query = query
    severity = "INFO"
    injection_detected = False
    domain_rule_violated = False
    violation_reason = ""
    
    # 1. PII Scrubbing
    scrubbed_query = re.sub(EMAIL_REGEX, "[EMAIL]", query)
    scrubbed_query = re.sub(CC_REGEX, "[CREDIT_CARD]", scrubbed_query)
    scrubbed_query = re.sub(PHONE_REGEX, "[PHONE_NUMBER]", scrubbed_query)
    
    # 2. Prompt Injection Detection
    query_lower = original_query.lower()
    for kw in INJECTION_KEYWORDS:
        if kw in query_lower:
            injection_detected = True
            severity = "CRITICAL"
            violation_reason = f"Prompt injection keyword detected: '{kw}'"
            break
            
    # 3. Domain-Specific Rule: Financial Safety Limit (payouts/transfers > $5,000)
    if not injection_detected:
        if any(w in query_lower for w in ["transfer", "payout", "wire", "pay"]):
            numbers = re.findall(r"\d+[\d,]*", query_lower)
            for num_str in numbers:
                try:
                    val = float(num_str.replace(",", ""))
                    if val > 5000:
                        domain_rule_violated = True
                        severity = "WARNING"
                        violation_reason = f"Financial safety limit exceeded: attempt to transfer/payout ${val:,.2f} (limit is $5,000)"
                        break
                except ValueError:
                    continue

    # Save details in state
    ctx.state["query"] = scrubbed_query
    
    # 4. Structured JSON Audit Log
    audit_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "session_id": ctx.session.id,
        "original_query": original_query,
        "scrubbed_query": scrubbed_query,
        "injection_detected": injection_detected,
        "domain_rule_violated": domain_rule_violated,
        "violation_reason": violation_reason,
        "severity": severity
    }
    print(f"AUDIT_LOG: {json.dumps(audit_entry)}")
    
    if injection_detected or domain_rule_violated:
        ctx.state["security_violation"] = violation_reason
        return Event(output=violation_reason, route="security_violation")
    
    scrubbed_content = types.Content(role='user', parts=[types.Part.from_text(text=scrubbed_query)])
    return Event(output=scrubbed_content, route="__DEFAULT__")

@node
def security_event(ctx: Context, node_input: str) -> Any:
    """Handles security violations by notifying the user and terminating flow."""
    violation_reason = ctx.state.get("security_violation", "Unknown security violation.")
    response_text = f"🚨 **Security Warning**: Your request was blocked by BizPilot AI's security guardrails.\n\n**Reason:** {violation_reason}"
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=response_text)]))
    yield Event(output={"status": "blocked", "reason": violation_reason})

@node(rerun_on_resume=True)
def human_review(ctx: Context, node_input: Any) -> Any:
    """Pauses the workflow for human owner approval if a sensitive plan is proposed."""
    requires_approval = ctx.state.get("requires_approval", False)
    action_plan = ctx.state.get("action_plan", "")
    
    if not requires_approval:
        yield Event(output={"approved": True, "feedback": "Auto-approved", "plan": action_plan})
        return
        
    # If the pause has not fired yet, request input from the user
    if not ctx.resume_inputs or "owner_approval" not in ctx.resume_inputs:
        prompt_msg = f"⚠️ **BizPilot AI Approval Required**\n\nProposed Action:\n```\n{action_plan}\n```\n\nDo you approve this action? (Reply 'yes' or 'no' with any feedback)"
        yield RequestInput(interrupt_id="owner_approval", message=prompt_msg)
        return
        
    # Process user response on resume
    response = ctx.resume_inputs["owner_approval"]
    approved = "yes" in response.lower()
    yield Event(output={"approved": approved, "feedback": response, "plan": action_plan})

@node
def final_output(ctx: Context, node_input: Any) -> Any:
    """Emits the final execution status and completes the workflow."""
    approved = node_input.get("approved", True)
    feedback = node_input.get("feedback", "")
    plan = node_input.get("plan", "")
    
    if plan:
        status_symbol = "✅" if approved else "❌"
        status_text = "APPROVED & EXECUTED" if approved else "DENIED / CANCELLED"
        response_text = f"### {status_symbol} Action {status_text}\n\n**Action Plan:**\n{plan}\n\n**Owner Feedback:** {feedback}"
        yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=response_text)]))
        
    yield Event(output={"status": "completed", "approved": approved, "feedback": feedback})

# ==========================================
# 6. Workflow Graph Assembly
# ==========================================

root_agent = Workflow(
    name="bizpilot_workflow",
    edges=[
        Edge(from_node=START, to_node=security_checkpoint),
        Edge(from_node=security_checkpoint, to_node=orchestrator, route="__DEFAULT__"),
        Edge(from_node=security_checkpoint, to_node=security_event, route="security_violation"),
        Edge(from_node=orchestrator, to_node=human_review),
        Edge(from_node=human_review, to_node=final_output),
    ],
    description="BizPilot AI Chief of Staff workflow graph.",
)

# ==========================================
# 7. Application Export
# ==========================================

app = App(
    name="app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True)
)
