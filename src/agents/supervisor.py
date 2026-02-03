"""Supervisor node for planning, routing, and synthesis."""

import json
import time
from typing import Literal, Optional, Callable
from langgraph.types import Command
from langchain_core.messages import AIMessage

from ..state import State, create_trace_event
from ..config import AGENT_NAMES
from ..prompts import planning_prompt_template, synthesis_prompt_template
from ..helpers import (
    get_latest_human_message,
    has_plan,
    get_current_step,
    is_plan_complete,
    get_all_agent_outputs,
    format_agent_outputs_for_synthesis,
    parse_plan_json,
    create_fallback_plan
)
from ..connection import get_supervisor_model

_log_callback: Optional[Callable] = None
_start_time: Optional[float] = None


def set_log_callback(callback: Callable):
    """Set callback for logging (useful for Streamlit integration)."""
    global _log_callback
    _log_callback = callback


def reset_timing():
    """Reset the timing for a new query."""
    global _start_time
    _start_time = time.time()


def _log(message: str):
    """Log a message with elapsed time using callback if set, otherwise print."""
    global _start_time
    if _start_time is None:
        _start_time = time.time()
    elapsed = time.time() - _start_time
    timed_message = f"[{elapsed:5.1f}s] {message}"
    if _log_callback:
        _log_callback(timed_message)
    else:
        print(timed_message)


def supervisor_node(state: State) -> Command[Literal["CONTENT_AGENT", "DATA_ANALYST_AGENT", "RESEARCH_AGENT", "RECOMMENDATION_AGENT", "__end__"]]:
    """Supervisor node with planning, routing, and synthesis.
    
    Modes:
    1. PLANNING - Creates execution plan (runs once)
    2. ROUTING - Routes to next agent based on plan
    3. SYNTHESIS - Combines results when plan is complete
    
    Args:
        state: Current workflow state
    
    Returns:
        Command with state updates and next node to execute
    """
    messages = state.get("messages", [])
    plan = state.get("plan")
    execution_trace = list(state.get("execution_trace", []))
    
    supervisor_model = get_supervisor_model()
    
    if not has_plan(state):
        latest_message = get_latest_human_message(messages)
        
        if not latest_message:
            return Command(
                update={
                    "plan": {"steps": [], "plan_summary": "No query"},
                    "planning_complete": True
                },
                goto="__end__"
            )
        
        execution_trace.append(create_trace_event(
            event_type="planning",
            status="started",
            details={"query": latest_message[:200]}
        ))
        
        _log("🧠 Planning: Analyzing query...")
        
        try:
            planning_chain = planning_prompt_template | supervisor_model
            response = planning_chain.invoke({"input": latest_message})
            content = response.content if hasattr(response, 'content') else str(response)
            
            plan = parse_plan_json(content)
            total_steps = plan.get('total_steps', len(plan.get('steps', [])))
            
            _log(f"🧠 Planning: Created {total_steps} step plan")
            _log(f"   Plan: {plan.get('plan_summary', 'N/A')[:80]}...")
            
            execution_trace.append(create_trace_event(
                event_type="planning",
                status="completed",
                details={"plan": plan}
            ))
            
            first_step = plan.get("steps", [{}])[0] if plan.get("steps") else {}
            first_agent = first_step.get("agent", "CONTENT_AGENT")
            
            return Command(
                update={
                    "plan": plan,
                    "current_step": 0,
                    "planning_complete": True,
                    "agent_outputs": {},
                    "execution_errors": [],
                    "execution_trace": execution_trace
                },
                goto=first_agent
            )
            
        except Exception as e:
            _log(f"⚠️ Planning error: {e}")
            execution_trace.append(create_trace_event(
                event_type="planning",
                status="error",
                details={"error": str(e)}
            ))
            
            fallback_plan = create_fallback_plan()
            return Command(
                update={
                    "plan": fallback_plan,
                    "current_step": 0,
                    "planning_complete": True,
                    "agent_outputs": {},
                    "execution_errors": [],
                    "execution_trace": execution_trace
                },
                goto="CONTENT_AGENT"
            )
    
    if not is_plan_complete(state):
        current_step = get_current_step(state)
        if current_step:
            next_agent = current_step.get("agent")
            total_steps = plan.get('total_steps', len(plan.get('steps', []))) if plan else 0
            step_num = state.get('current_step', 0) + 1
            if next_agent and next_agent in AGENT_NAMES:
                _log(f"📤 Routing: Step {step_num}/{total_steps} → {next_agent}")
                return Command(goto=next_agent)
    
    original_question = get_latest_human_message(messages)
    agent_outputs = get_all_agent_outputs(state)
    execution_errors = state.get("execution_errors", [])
    
    _log(f"🔄 Synthesis: Combining results from {len(agent_outputs)} agent(s)...")
    
    execution_trace.append(create_trace_event(
        event_type="synthesis",
        status="started",
        details={"agent_count": len(agent_outputs)}
    ))
    
    try:
        formatted_outputs = format_agent_outputs_for_synthesis(agent_outputs, plan)
        
        if execution_errors:
            formatted_outputs += f"\n\n**Execution Notes:**\n- {len(execution_errors)} non-critical error(s) occurred\n"
        
        synthesis_chain = synthesis_prompt_template | supervisor_model
        response = synthesis_chain.invoke({
            "question": original_question,
            "plan_summary": plan.get("plan_summary", ""),
            "step_dependencies": "Data flows according to plan",
            "combination_strategy": plan.get("combination_strategy", ""),
            "expected_final_output": plan.get("expected_final_output", "Comprehensive analysis"),
            "agent_outputs": formatted_outputs
        })
        
        content = response.content if hasattr(response, 'content') else str(response)
        _log(f"✅ Complete!")
        
        execution_trace.append(create_trace_event(
            event_type="synthesis",
            status="completed"
        ))
        
        return Command(
            update={
                "messages": [AIMessage(content=content, name="supervisor")],
                "execution_trace": execution_trace
            },
            goto="__end__"
        )
        
    except Exception as e:
        _log(f"⚠️ Synthesis error: {e}")
        execution_trace.append(create_trace_event(
            event_type="synthesis",
            status="error",
            details={"error": str(e)}
        ))
        
        raw_outputs = "\n\n".join([f"**{k}**:\n{v[:2000]}" for k, v in agent_outputs.items()])
        return Command(
            update={
                "messages": [AIMessage(content=f"Analysis completed:\n\n{raw_outputs}", name="supervisor")],
                "execution_trace": execution_trace
            },
            goto="__end__"
        )
