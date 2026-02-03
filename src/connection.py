"""Snowflake connection management with dual-mode support (local and SiS)."""

import os
from typing import Optional, Dict, Any
from snowflake.snowpark import Session

import langchain.tools
from langchain_core.tools import Tool
langchain.tools.Tool = Tool

from .config import (
    AGENT_DATABASE,
    AGENT_SCHEMA,
    AGENT_WAREHOUSE,
    AGENT_NAMES,
    AGENT_CONFIG,
    SUPERVISOR_MODEL_CONFIG
)

_session: Optional[Session] = None
_supervisor_model = None
_agents: Dict[str, Any] = {}


def is_running_in_sis() -> bool:
    """Detect if running in Streamlit in Snowflake environment."""
    try:
        from snowflake.snowpark.context import get_active_session
        get_active_session()
        return True
    except:
        return False


def get_session() -> Session:
    """Get or create Snowflake session (singleton pattern).
    
    Supports both local development (via .env) and Streamlit in Snowflake.
    
    Returns:
        Snowflake Session object
    """
    global _session
    
    if _session is not None:
        return _session
    
    if is_running_in_sis():
        from snowflake.snowpark.context import get_active_session
        _session = get_active_session()
    else:
        from dotenv import load_dotenv
        load_dotenv()
        
        connection_name = os.getenv('SNOWFLAKE_CONNECTION_NAME', 'default')
        _session = Session.builder.config("connection_name", connection_name).create()
        
        warehouse = os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH')
        _session.sql(f"USE WAREHOUSE {warehouse}").collect()
    
    return _session


def get_session_info() -> Dict[str, str]:
    """Get current session information."""
    session = get_session()
    return {
        "database": session.get_current_database().strip('"') if session.get_current_database() else None,
        "schema": session.get_current_schema().strip('"') if session.get_current_schema() else None,
        "warehouse": session.get_current_warehouse().strip('"') if session.get_current_warehouse() else None,
        "role": session.get_current_role().strip('"') if session.get_current_role() else None,
    }


def get_supervisor_model():
    """Get or create the supervisor ChatSnowflake model (singleton pattern)."""
    global _supervisor_model
    
    if _supervisor_model is not None:
        return _supervisor_model
    
    from langchain_snowflake import ChatSnowflake
    
    session = get_session()
    _supervisor_model = ChatSnowflake(
        session=session,
        model=SUPERVISOR_MODEL_CONFIG["model"],
        temperature=SUPERVISOR_MODEL_CONFIG["temperature"],
        max_tokens=SUPERVISOR_MODEL_CONFIG["max_tokens"]
    )
    
    return _supervisor_model


def get_agent(agent_name: str):
    """Get or create a Snowflake Cortex Agent by name.
    
    Args:
        agent_name: One of CONTENT_AGENT, DATA_ANALYST_AGENT, RESEARCH_AGENT
    
    Returns:
        SnowflakeCortexAgent instance
    """
    global _agents
    
    if agent_name in _agents:
        return _agents[agent_name]
    
    if agent_name not in AGENT_NAMES:
        raise ValueError(f"Unknown agent: {agent_name}. Must be one of {AGENT_NAMES}")
    
    from langchain_snowflake import SnowflakeCortexAgent
    
    session = get_session()
    config = AGENT_CONFIG[agent_name]
    
    agent = SnowflakeCortexAgent(
        session=session,
        name=agent_name,
        database=AGENT_DATABASE,
        schema=AGENT_SCHEMA,
        warehouse=AGENT_WAREHOUSE,
        description=config["description"]
    )
    
    _agents[agent_name] = agent
    return agent


def get_all_agents() -> Dict[str, Any]:
    """Get all agents (initializes them if needed)."""
    for name in AGENT_NAMES:
        get_agent(name)
    return _agents


def reset_connections():
    """Reset all cached connections and agents. Useful for testing."""
    global _session, _supervisor_model, _agents
    _session = None
    _supervisor_model = None
    _agents = {}
