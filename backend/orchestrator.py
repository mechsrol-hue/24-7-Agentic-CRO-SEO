"""Simple orchestrator for local/dev runs without external API keys."""

import json
import time
from typing import List, TypedDict

from agents.auditor_agent import build_auditor_agent
from agents.researcher_agent import build_researcher_agent
from agents.writer_agent import build_writer_agent
from core.metrics import record_cycle_duration


class AgentState(TypedDict):
    url: str
    target_keyword: str
    research_brief: str
    writer_output: str
    audit_verdict: str
    hitl_override: bool
    messages: List[str]


def researcher_node(state: AgentState) -> AgentState:
    agent = build_researcher_agent()
    prompt = f"URL: {state['url']}\nKEYWORD: {state['target_keyword']}"
    result = agent.invoke({"input": prompt})
    state["research_brief"] = result["output"]
    state["messages"].append("[Researcher] Brief ready.")
    return state


def writer_node(state: AgentState) -> AgentState:
    agent = build_writer_agent()
    result = agent.invoke({"input": state["research_brief"]})
    state["writer_output"] = result["output"]
    state["messages"].append("[Writer] Content generated.")
    return state


def auditor_node(state: AgentState) -> AgentState:
    agent = build_auditor_agent()
    result = agent.invoke({"input": state["writer_output"]})
    state["audit_verdict"] = result["output"]
    state["messages"].append(f"[Auditor] Verdict -> {result['output'][:80]}...")
    return state


def hitl_node(state: AgentState) -> AgentState:
    state["messages"].append("[HITL] Waiting for human approval.")
    return state


def deploy_node(state: AgentState) -> AgentState:
    state["messages"].append("[Deploy] Content prepared for CMS and Edge deployment.")
    return state


def route_after_audit(state: AgentState) -> str:
    verdict = json.loads(state.get("audit_verdict", "{}")).get("verdict", "")
    if verdict == "APPROVED":
        return "deploy"
    if verdict == "HITL_REQUIRED":
        return "hitl"
    return "end"


def route_after_hitl(state: AgentState) -> str:
    return "deploy" if state.get("hitl_override") else "end"


def run_optimization_cycle(url: str, target_keyword: str, hitl_override: bool = False) -> dict:
    initial_state: AgentState = {
        "url": url,
        "target_keyword": target_keyword,
        "research_brief": "",
        "writer_output": "",
        "audit_verdict": "",
        "hitl_override": hitl_override,
        "messages": [],
    }

    start_time = time.time()
    state = researcher_node(initial_state)
    state = writer_node(state)
    state = auditor_node(state)

    next_step = route_after_audit(state)
    if next_step == "hitl":
        state = hitl_node(state)
        if route_after_hitl(state) == "deploy":
            state = deploy_node(state)
    elif next_step == "deploy":
        state = deploy_node(state)

    duration = time.time() - start_time
    record_cycle_duration(duration)
    return state
