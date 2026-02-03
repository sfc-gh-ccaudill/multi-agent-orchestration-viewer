"""LangGraph workflow builder for the multi-agent system."""

from typing import Optional, Callable
from langgraph.graph import StateGraph, START

from .state import State
from .agents import (
    supervisor_node,
    content_agent_node,
    data_analyst_agent_node,
    research_agent_node,
    recommendation_agent_node,
    reset_timing
)

_app = None
_log_callback: Optional[Callable] = None


def set_log_callback(callback: Callable):
    """Set logging callback for all nodes.
    
    Args:
        callback: Function to call with log messages
    """
    global _log_callback
    _log_callback = callback
    
    from .agents import supervisor, workers
    supervisor.set_log_callback(callback)
    workers.set_log_callback(callback)


def build_graph():
    """Build and compile the LangGraph workflow.
    
    Returns:
        Compiled StateGraph ready for execution
    """
    workflow = StateGraph(State)
    
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("CONTENT_AGENT", content_agent_node)
    workflow.add_node("DATA_ANALYST_AGENT", data_analyst_agent_node)
    workflow.add_node("RESEARCH_AGENT", research_agent_node)
    workflow.add_node("RECOMMENDATION_AGENT", recommendation_agent_node)
    
    workflow.add_edge(START, "supervisor")
    
    return workflow.compile()


def get_app():
    """Get the compiled workflow (singleton pattern).
    
    Lazily initializes the workflow on first call.
    
    Returns:
        Compiled StateGraph
    """
    global _app
    if _app is None:
        _app = build_graph()
    return _app


def reset_app():
    """Reset the cached app instance. Useful for testing."""
    global _app
    _app = None


def get_graph_structure():
    """Get the graph structure for visualization.
    
    Note: This shows the logical flow. The supervisor orchestrates all routing -
    agents return results to supervisor, which then routes to the next agent.
    
    Returns:
        Dict describing nodes and edges
    """
    return {
        "nodes": [
            {"id": "supervisor", "type": "supervisor", "label": "Supervisor"},
            {"id": "CONTENT_AGENT", "type": "agent", "label": "Content Agent"},
            {"id": "DATA_ANALYST_AGENT", "type": "agent", "label": "Data Analyst Agent"},
            {"id": "RESEARCH_AGENT", "type": "agent", "label": "Research Agent"},
            {"id": "RECOMMENDATION_AGENT", "type": "agent", "label": "Recommendation Agent"},
        ],
        "edges": [
            {"from": "START", "to": "supervisor"},
            {"from": "supervisor", "to": "CONTENT_AGENT", "conditional": True},
            {"from": "supervisor", "to": "DATA_ANALYST_AGENT", "conditional": True},
            {"from": "supervisor", "to": "RESEARCH_AGENT", "conditional": True},
            {"from": "supervisor", "to": "RECOMMENDATION_AGENT", "conditional": True},
            {"from": "supervisor", "to": "END", "conditional": True},
            {"from": "CONTENT_AGENT", "to": "supervisor"},
            {"from": "DATA_ANALYST_AGENT", "to": "supervisor"},
            {"from": "RESEARCH_AGENT", "to": "supervisor"},
            {"from": "RECOMMENDATION_AGENT", "to": "supervisor"},
        ]
    }
