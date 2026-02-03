"""CLI entry point for the multi-agent system.

This module provides a simple CLI interface to run queries through the
multi-agent system. For programmatic use, import from the package directly.

Usage:
    python -m agent_view.src "What industries have the highest CLV?"
    
Or as a module:
    from agent_view.src import get_app, run_query
    result = run_query("What are the top complaints?")
"""

from typing import Dict, Any
from langchain_core.messages import HumanMessage

from .graph import get_app, reset_timing
from .connection import get_session_info


def run_query(query: str, verbose: bool = True) -> Dict[str, Any]:
    """Execute a query through the multi-agent system.
    
    Args:
        query: Natural language query to process
        verbose: Whether to print progress messages
    
    Returns:
        Dict containing:
            - response: Final response text
            - execution_trace: List of execution events for visualization
            - agent_outputs: Dict of individual agent outputs
    """
    app = get_app()
    
    reset_timing()
    
    if verbose:
        info = get_session_info()
        print(f"🔗 Connected to Snowflake")
        print(f"   Database: {info.get('database')}")
        print(f"   Warehouse: {info.get('warehouse')}")
        print()
    
    result = app.invoke({"messages": [HumanMessage(content=query)]})
    
    messages = result.get("messages", [])
    final_response = ""
    for msg in reversed(messages):
        if hasattr(msg, 'name') and msg.name == "supervisor":
            final_response = msg.content
            break
    
    return {
        "response": final_response,
        "execution_trace": result.get("execution_trace", []),
        "agent_outputs": result.get("agent_outputs", {}),
        "plan": result.get("plan", {})
    }


def get_response_text(query: str) -> str:
    """Simple interface to get just the response text.
    
    Args:
        query: Natural language query
    
    Returns:
        Response text from the multi-agent system
    """
    result = run_query(query, verbose=False)
    return result["response"]


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        result = run_query(query)
        print("\n" + "="*60)
        print("FINAL RESPONSE")
        print("="*60)
        print(result["response"])
    else:
        print("Usage: python -m agent_view.src 'Your query here'")
        print("\nExample queries:")
        print("  - What industries have the highest customer lifetime value?")
        print("  - Search for customers complaining about API issues")
        print("  - Analyze churn risk for enterprise customers")
