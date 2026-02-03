"""Helper functions for message parsing, plan management, and agent output formatting."""

import json
from typing import Dict, List, Optional, Any
from langchain_core.messages import HumanMessage, BaseMessage

from .config import AGENT_NAMES


def get_latest_human_message(messages: List[BaseMessage]) -> str:
    """Extract the latest human message content from the message list.
    
    Args:
        messages: List of LangChain messages
    
    Returns:
        The text content of the most recent human message
    """
    if not messages:
        return ""
    
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            content = msg.content
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        return item.get("text", "")
                    elif isinstance(item, str):
                        return item
            return str(content)
        if isinstance(msg, dict):
            if msg.get("type") == "human" or msg.get("role") == "user":
                content = msg.get("content", "")
                if isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            return item.get("text", "")
                return str(content)
    return ""


def has_plan(state: Dict) -> bool:
    """Check if an execution plan has been created.
    
    Args:
        state: Current workflow state
    
    Returns:
        True if plan exists and planning is complete
    """
    return state.get("plan") is not None and state.get("planning_complete", False)


def get_current_step(state: Dict) -> Optional[Dict]:
    """Get the current step from the execution plan.
    
    Args:
        state: Current workflow state
    
    Returns:
        The current step dict, or None if no more steps
    """
    plan = state.get("plan")
    current_step_idx = state.get("current_step", 0)
    
    if plan and "steps" in plan:
        steps = plan["steps"]
        if current_step_idx < len(steps):
            return steps[current_step_idx]
    return None


def is_plan_complete(state: Dict) -> bool:
    """Check if all steps in the plan have been executed.
    
    Args:
        state: Current workflow state
    
    Returns:
        True if all steps have been executed
    """
    plan = state.get("plan")
    current_step_idx = state.get("current_step", 0)
    
    if plan and "steps" in plan:
        return current_step_idx >= len(plan["steps"])
    return True


def get_all_agent_outputs(state: Dict) -> Dict[str, str]:
    """Get all agent outputs from state.
    
    Uses dedicated agent_outputs field for efficiency,
    falls back to message parsing if not populated.
    
    Args:
        state: Current workflow state
    
    Returns:
        Dict mapping agent names to their outputs
    """
    if state.get("agent_outputs"):
        return state.get("agent_outputs", {})
    
    outputs = {}
    messages = state.get("messages", [])
    for msg in messages:
        if hasattr(msg, 'name') and msg.name in AGENT_NAMES:
            content = msg.content if hasattr(msg, 'content') else str(msg)
            outputs[msg.name] = content
    return outputs


def get_context_for_step(state: Dict, step: Dict) -> str:
    """Get context from previous agent output for the current step.
    
    Args:
        state: Current workflow state
        step: The current step being executed
    
    Returns:
        Formatted context string from previous steps
    """
    uses_data_from = step.get("uses_data_from", [])
    if not uses_data_from:
        return ""
    
    agent_outputs = state.get("agent_outputs", {})
    plan = state.get("plan", {})
    steps = plan.get("steps", [])
    
    context_parts = []
    for step_num in uses_data_from:
        for s in steps:
            if s.get("step_number") == step_num:
                agent_name = s.get("agent")
                if agent_name in agent_outputs:
                    output = agent_outputs[agent_name]
                    if len(output) > 2000:
                        output = output[:2000] + "..."
                    context_parts.append(f"From {agent_name}: {output}")
                break
    
    return "\n".join(context_parts)


def format_agent_outputs_for_synthesis(outputs: Dict[str, str], plan: Dict) -> str:
    """Format agent outputs for synthesis - efficient and clean.
    
    Args:
        outputs: Dict mapping agent names to their outputs
        plan: The execution plan
    
    Returns:
        Formatted string for synthesis prompt
    """
    formatted = []
    for step in plan.get("steps", []):
        agent_name = step.get("agent")
        if agent_name in outputs:
            output = outputs[agent_name]
            if len(output) > 5000:
                output = output[:5000] + "\n... [truncated for brevity]"
            
            formatted.append(f"""
**{agent_name}** (Step {step.get('step_number')}/{plan.get('total_steps', len(plan.get('steps', [])))})
Purpose: {step.get('purpose', 'N/A')}
Query: {step.get('consolidated_query', 'N/A')[:100]}...

Results:
{output}
""")
    
    if not formatted:
        return "No agent outputs available."
    
    return "\n".join(formatted)


def build_query_with_context(original_query: str, state: Dict) -> str:
    """Build query with context from previous agent outputs.
    
    Args:
        original_query: The original user query
        state: Current workflow state
    
    Returns:
        Enhanced query with context if available
    """
    current_step = get_current_step(state)
    if not current_step:
        return original_query
    
    context = get_context_for_step(state, current_step)
    if context:
        return f"{original_query}\n\nContext from previous analysis:\n{context}"
    return original_query


def parse_agent_stream_response(chunks: List[str]) -> tuple:
    """Parse streaming response from Cortex Agent.
    
    Extracts text content, SQL queries, and metadata from stream.
    
    Args:
        chunks: List of response chunks from streaming
    
    Returns:
        Tuple of (content, errors, metadata) where metadata contains:
            - sql: List of SQL queries executed
            - query_ids: List of Snowflake query IDs
            - tool_calls: List of tool invocations
            - status_messages: Progress updates from agent
    """
    response_parts = []
    errors = []
    metadata = {
        "sql": [],
        "query_ids": [],
        "tool_calls": [],
        "databases": set(),
        "tables": set(),
        "status_messages": []
    }
    
    status_keywords = [
        "planning", "choosing", "forming", "reviewing", "done", 
        "searching", "analyzing", "processing", "querying",
        "data sources", "next steps", "the answer", "the results",
        "interpreting", "running", "streaming", "rethinking",
        "getting", "context", "additional", "question",
        "sql from", "analyst", "agent", "generating sql",
        "executing sql", "query id", "postprocessing"
    ]
    
    def is_status_message(msg: str) -> bool:
        """Check if a message is a status update rather than an error."""
        msg_lower = msg.lower()
        return any(keyword in msg_lower for keyword in status_keywords)
    
    def extract_from_nested(obj: Any, depth: int = 0) -> None:
        """Recursively extract SQL and tables from nested structures."""
        if depth > 10:
            return
        if isinstance(obj, dict):
            if "sql" in obj and obj["sql"]:
                sql = obj["sql"]
                if sql not in metadata["sql"]:
                    metadata["sql"].append(sql)
                    _extract_tables_from_sql(sql, metadata)
            if "query_id" in obj and obj["query_id"]:
                if obj["query_id"] not in metadata["query_ids"]:
                    metadata["query_ids"].append(obj["query_id"])
            if "statement" in obj and obj["statement"]:
                sql = obj["statement"]
                if sql not in metadata["sql"]:
                    metadata["sql"].append(sql)
                    _extract_tables_from_sql(sql, metadata)
            for key, val in obj.items():
                extract_from_nested(val, depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                extract_from_nested(item, depth + 1)
    
    for chunk in chunks:
        try:
            chunk_str = str(chunk) if not isinstance(chunk, str) else chunk
            chunk_data = None
            
            if chunk_str.strip().startswith('{'):
                try:
                    chunk_data = json.loads(chunk_str)
                except json.JSONDecodeError:
                    pass
            
            if chunk_data is None:
                if chunk_str and not chunk_str.startswith("{"):
                    response_parts.append(chunk_str)
                continue
                
            if isinstance(chunk_data, dict):
                extract_from_nested(chunk_data)
                
                chunk_type = chunk_data.get("type", "")
                
                if chunk_type == "text":
                    response_parts.append(chunk_data.get("text", ""))
                    
                elif chunk_type == "tool_use":
                    tool_call = {
                        "tool_use_id": chunk_data.get("tool_use_id"),
                        "name": chunk_data.get("name"),
                        "input": chunk_data.get("input", {})
                    }
                    metadata["tool_calls"].append(tool_call)
                    
                elif chunk_type == "tool_result":
                    content = chunk_data.get("content", {})
                    extract_from_nested(content)
                            
                elif "content_index" in chunk_data and "text" in chunk_data:
                    response_parts.append(chunk_data.get("text", ""))
                    
                elif "content" in chunk_data:
                    content = chunk_data.get("content", "")
                    if isinstance(content, str):
                        response_parts.append(content)
                    elif isinstance(content, dict):
                        extract_from_nested(content)
                        if "text" in content:
                            response_parts.append(content["text"])
                    elif isinstance(content, list):
                        for item in content:
                            if isinstance(item, dict):
                                extract_from_nested(item)
                                if item.get("type") == "text":
                                    response_parts.append(item.get("text", ""))
                            elif isinstance(item, str):
                                response_parts.append(item)
                            
                elif "message" in chunk_data:
                    msg = chunk_data.get("message", "")
                    if is_status_message(msg):
                        metadata["status_messages"].append(msg)
                    elif msg and msg.lower() not in ["done", ""]:
                        errors.append(msg)
                    
                elif chunk_data.get("error"):
                    errors.append(str(chunk_data.get("error")))
                    
                elif chunk_data.get("status") == "error":
                    error_detail = chunk_data.get("detail") or chunk_data.get("message") or "Unknown error"
                    errors.append(str(error_detail))
                    
                else:
                    text_content = str(chunk_data)
                    if text_content and not text_content.startswith("{"):
                        response_parts.append(text_content)
                        
        except (json.JSONDecodeError, TypeError) as e:
            if chunk and not str(chunk).startswith("{"):
                response_parts.append(str(chunk))
    
    metadata["databases"] = list(metadata["databases"])
    metadata["tables"] = list(metadata["tables"])
    
    return "".join(response_parts), errors, metadata


def _extract_tables_from_sql(sql: str, metadata: dict):
    """Extract database and table references from SQL.
    
    Args:
        sql: SQL query string
        metadata: Metadata dict to update with findings
    """
    import re
    
    patterns = [
        r'FROM\s+([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)',
        r'JOIN\s+([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)',
        r'FROM\s+([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)',
        r'JOIN\s+([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)',
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, sql, re.IGNORECASE)
        for match in matches:
            if len(match) == 3:
                metadata["databases"].add(match[0])
                metadata["tables"].add(f"{match[0]}.{match[1]}.{match[2]}")
            elif len(match) == 2:
                metadata["tables"].add(f"{match[0]}.{match[1]}")


def parse_plan_json(content: str) -> Dict:
    """Parse JSON plan from supervisor response.
    
    Args:
        content: Raw response content from supervisor
    
    Returns:
        Parsed plan dict
    
    Raises:
        ValueError: If no valid JSON found
    """
    if "{" in content and "}" in content:
        start = content.find("{")
        end = content.rfind("}") + 1
        return json.loads(content[start:end])
    raise ValueError("No valid JSON found in response")


def create_fallback_plan(agent: str = "CONTENT_AGENT") -> Dict:
    """Create a fallback plan when planning fails.
    
    Args:
        agent: Default agent to route to
    
    Returns:
        Fallback plan dict
    """
    return {
        "plan_summary": "Direct query routing (planning failed)",
        "total_steps": 1,
        "steps": [{
            "step_number": 1,
            "agent": agent,
            "purpose": "Handle query",
            "next_agent": None
        }],
        "combination_strategy": "Present agent response directly"
    }
