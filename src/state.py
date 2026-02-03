"""Workflow state definition for the multi-agent system."""

from langgraph.graph.message import MessagesState
from typing import Dict, List, Optional


class State(MessagesState):
    """Extended state that tracks execution plan and progress.
    
    Designed for efficient single-pass execution:
    - Plan is created ONCE and never modified during execution
    - Agents chain directly to each other without supervisor re-entry
    - Errors are aggregated, not cascaded
    
    Attributes:
        plan: The supervisor's explicit plan (immutable after creation)
        current_step: Current step being executed in the plan
        agent_outputs: Accumulated outputs from all agents (avoids message parsing)
        execution_errors: Aggregated errors (not per-chunk)
        planning_complete: Flag to skip re-planning
        execution_trace: List of execution events for DAG visualization
    """
    plan: Optional[Dict] = None
    current_step: int = 0
    agent_outputs: Dict = {}
    execution_errors: List = []
    planning_complete: bool = False
    execution_trace: List[Dict] = []


def create_trace_event(
    event_type: str,
    agent: str = None,
    tool: str = None,
    resource: str = None,
    status: str = "started",
    details: Dict = None
) -> Dict:
    """Create a trace event for DAG visualization.
    
    Args:
        event_type: Type of event (planning, tool_use, tool_result, synthesis)
        agent: Name of the agent involved
        tool: Name of the tool being used
        resource: Name of the data resource accessed
        status: Event status (started, completed, error)
        details: Additional event details
    
    Returns:
        Dict representing the trace event
    """
    import time
    return {
        "timestamp": time.time(),
        "event_type": event_type,
        "agent": agent,
        "tool": tool,
        "resource": resource,
        "status": status,
        "details": details or {}
    }
