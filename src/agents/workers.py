"""Worker agent nodes for Content, DataAnalyst, and Research agents."""

import time
from typing import Literal, Optional, Callable
from langgraph.types import Command
from langchain_core.messages import AIMessage

from ..state import State, create_trace_event
from ..helpers import (
    get_latest_human_message,
    get_current_step,
    build_query_with_context,
    parse_agent_stream_response
)
from ..connection import get_agent

_log_callback: Optional[Callable] = None
_start_time: Optional[float] = None


def set_log_callback(callback: Callable):
    """Set callback for logging (useful for Streamlit integration)."""
    global _log_callback
    _log_callback = callback


def set_start_time(start: float):
    """Set the start time for timing calculations."""
    global _start_time
    _start_time = start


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


def _create_agent_node(agent_name: str, emoji: str):
    """Factory function to create agent node functions.
    
    Args:
        agent_name: Name of the agent (e.g., "CONTENT_AGENT")
        emoji: Emoji for logging
    
    Returns:
        Agent node function
    """
    def agent_node(state: State) -> Command[Literal["supervisor"]]:
        """Agent node that processes queries and routes back to supervisor."""
        messages = state["messages"]
        query = get_latest_human_message(messages)
        current_step_idx = state.get("current_step", 0)
        agent_outputs = state.get("agent_outputs", {}).copy()
        execution_errors = state.get("execution_errors", []).copy()
        execution_trace = list(state.get("execution_trace", []))
        
        enhanced_query = build_query_with_context(query, state)
        
        current_step = get_current_step(state)
        tool_name = current_step.get("tool") if current_step else None
        resource_name = current_step.get("data_source") if current_step else None
        
        execution_trace.append(create_trace_event(
            event_type="tool_use",
            agent=agent_name,
            tool=tool_name,
            resource=resource_name,
            status="started"
        ))
        
        agent_display = agent_name.replace('_AGENT', '').replace('_', ' ').title()
        tool_display = tool_name.replace('_', ' ').title() if tool_name else 'Unknown'
        
        _log(f"{emoji} {agent_display}: Calling {tool_display}...")
        
        start_time = time.time()
        
        try:
            agent = get_agent(agent_name)
            
            if agent_name == "CONTENT_AGENT":
                _log(f"   Querying Cortex Search...")
                result = agent.invoke(enhanced_query)
                response_content = result.get("output", "")
                tool_metadata = {"tool_type": "cortex_search"}
            else:
                _log(f"   Querying Cortex Analyst...")
                chunks = []
                for chunk in agent.stream(enhanced_query):
                    if hasattr(chunk, 'dict'):
                        chunks.append(chunk.dict())
                    elif hasattr(chunk, 'model_dump'):
                        chunks.append(chunk.model_dump())
                    elif isinstance(chunk, dict):
                        chunks.append(chunk)
                    else:
                        chunks.append(str(chunk))
                
                _log(f"   Received {len(chunks)} stream chunks")
                
                import json
                chunks_for_parsing = []
                for c in chunks:
                    if isinstance(c, dict):
                        chunks_for_parsing.append(json.dumps(c))
                    else:
                        chunks_for_parsing.append(str(c))
                
                response_content, stream_errors, tool_metadata = parse_agent_stream_response(chunks_for_parsing)
                tool_metadata["tool_type"] = "cortex_analyst"
                
                if tool_metadata.get("sql"):
                    _log(f"   SQL executed: {len(tool_metadata['sql'])} query(ies)")
                    for i, sql in enumerate(tool_metadata["sql"][:2]):
                        sql_preview = sql.replace('\n', ' ')[:80]
                        _log(f"      [{i+1}] {sql_preview}...")
                
                if tool_metadata.get("tables"):
                    _log(f"   Tables accessed: {', '.join(list(tool_metadata['tables'])[:3])}")
                
                if tool_metadata.get("status_messages"):
                    for msg in tool_metadata["status_messages"]:
                        _log(f"   → {msg}")
                
                if stream_errors:
                    unique_errors = list(set(stream_errors))
                    if unique_errors:
                        _log(f"   ⚠️ {len(unique_errors)} error(s) during streaming:")
                        for err in unique_errors[:5]:
                            _log(f"      • {err[:100]}")
                        execution_errors.extend([f"{agent_name}: {e}" for e in unique_errors[:5]])
                        tool_metadata["errors"] = unique_errors
            
            has_errors = bool(tool_metadata.get("errors")) or not response_content
            
            if not response_content:
                _log(f"   ⚠️ No response content received from agent")
                response_content = "No response received from agent."
                execution_errors.append(f"{agent_name}: No response content")
            
            elapsed = time.time() - start_time
            status_msg = "with warnings" if has_errors else ""
            _log(f"✓ {agent_display}: Complete {status_msg}({len(response_content):,} chars, {elapsed:.1f}s)")
            
            agent_outputs[agent_name] = response_content
            
            execution_trace.append(create_trace_event(
                event_type="tool_result",
                agent=agent_name,
                tool=tool_name,
                resource=resource_name,
                status="completed_with_errors" if has_errors else "completed",
                details={
                    "output_length": len(response_content),
                    "elapsed_seconds": round(elapsed, 2),
                    "sql": tool_metadata.get("sql", []),
                    "query_ids": tool_metadata.get("query_ids", []),
                    "tables": tool_metadata.get("tables", []),
                    "databases": tool_metadata.get("databases", []),
                    "tool_type": tool_metadata.get("tool_type", "unknown"),
                    "errors": tool_metadata.get("errors", [])
                }
            ))
            
            return Command(
                update={
                    "messages": [AIMessage(content=response_content, name=agent_name)],
                    "current_step": current_step_idx + 1,
                    "agent_outputs": agent_outputs,
                    "execution_trace": execution_trace
                },
                goto="supervisor"
            )
            
        except Exception as e:
            error_msg = f"{agent_name} error: {str(e)}"
            _log(f"   ✗ {error_msg}")
            execution_errors.append(error_msg)
            
            execution_trace.append(create_trace_event(
                event_type="tool_result",
                agent=agent_name,
                tool=tool_name,
                resource=resource_name,
                status="error",
                details={"error": str(e)}
            ))
            
            return Command(
                update={
                    "messages": [AIMessage(content=f"Error occurred: {str(e)}", name=agent_name)],
                    "current_step": current_step_idx + 1,
                    "agent_outputs": agent_outputs,
                    "execution_errors": execution_errors,
                    "execution_trace": execution_trace
                },
                goto="supervisor"
            )
    
    return agent_node


content_agent_node = _create_agent_node("CONTENT_AGENT", "🔍")
data_analyst_agent_node = _create_agent_node("DATA_ANALYST_AGENT", "📊")
research_agent_node = _create_agent_node("RESEARCH_AGENT", "🔬")
recommendation_agent_node = _create_agent_node("RECOMMENDATION_AGENT", "💡")
