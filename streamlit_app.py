"""Streamlit app with chat interface and LangGraph execution visualization."""

import streamlit as st
import time
from typing import List, Dict, Any

st.set_page_config(
    page_title="Multi-Agent Chat",
    page_icon="🤖",
    layout="wide"
)

from src import (
    run_query,
    set_log_callback,
    AGENT_CONFIG,
    AGENT_NAMES,
    get_session_info,
    is_running_in_sis
)


def build_execution_dag(execution_trace: List[Dict], plan: Dict) -> tuple:
    """Build a Graphviz DOT representation of the execution flow.
    
    Returns:
        Tuple of (DOT string, node_details dict)
    """
    dot_lines = [
        "digraph ExecutionFlow {",
        "  rankdir=TB;",
        "  bgcolor=transparent;",
        "  node [fontname=\"Helvetica\", fontsize=11];",
        "  edge [fontname=\"Helvetica\", fontsize=9];",
        "",
        "  // Node styles",
        '  node [shape=box, style="rounded,filled"];',
        "",
    ]
    
    nodes_added = set()
    edges = []
    node_details = {}
    node_list = []
    
    dot_lines.append('  // User query node')
    dot_lines.append('  user_query [label="User Query", fillcolor="#E3F2FD", color="#1976D2"];')
    nodes_added.add("user_query")
    node_list.append(("user_query", "User Query"))
    node_details["user_query"] = {
        "type": "query",
        "title": "User Query",
        "description": "The original question from the user"
    }
    
    planning_event = next((e for e in execution_trace if e.get("event_type") == "planning" and e.get("status") == "completed"), None)
    
    if planning_event:
        dot_lines.append('')
        dot_lines.append('  // Planning node')
        dot_lines.append('  planning [label="Supervisor\\n(Planning)", fillcolor="#FFF3E0", color="#F57C00"];')
        nodes_added.add("planning")
        edges.append(("user_query", "planning"))
        node_list.append(("planning", "Supervisor (Planning)"))
        node_details["planning"] = {
            "type": "planning",
            "title": "Supervisor Planning",
            "description": "Analyzes the query and creates an execution plan",
            "plan_summary": plan.get("plan_summary", "N/A"),
            "total_steps": plan.get("total_steps", 0),
            "steps": plan.get("steps", []),
            "details": planning_event.get("details", {})
        }
    
    tool_events = [e for e in execution_trace if e.get("event_type") == "tool_use"]
    result_events = {e.get("agent"): e for e in execution_trace if e.get("event_type") == "tool_result"}
    
    prev_node = "planning" if planning_event else "user_query"
    
    for i, event in enumerate(tool_events):
        agent = event.get("agent", "Unknown")
        tool = event.get("tool", "")
        resource = event.get("resource", "")
        
        result_event = result_events.get(agent, {})
        status = result_event.get("status", "unknown")
        result_details = result_event.get("details", {})
        
        agent_node_id = f"agent_{i}"
        
        if status == "completed":
            fill_color = "#E8F5E9"
            border_color = "#4CAF50"
        elif status == "completed_with_errors":
            fill_color = "#FFF3E0"
            border_color = "#FF9800"
        elif status == "error":
            fill_color = "#FFEBEE"
            border_color = "#F44336"
        else:
            fill_color = "#FFF8E1"
            border_color = "#FFC107"
        
        agent_label = agent.replace("_AGENT", "").replace("_", " ").title()
        label_lines = [agent_label]
        if tool:
            tool_display = tool.replace("_", " ").title()
            label_lines.append(f"Tool: {tool_display}")
        
        label = "\\n".join(label_lines)
        
        dot_lines.append(f'  {agent_node_id} [label="{label}", fillcolor="{fill_color}", color="{border_color}"];')
        nodes_added.add(agent_node_id)
        edges.append((prev_node, agent_node_id))
        
        display_label = f"{agent_label}"
        if tool:
            display_label += f" → {tool.replace('_', ' ').title()}"
        node_list.append((agent_node_id, display_label))
        
        node_details[agent_node_id] = {
            "type": "agent",
            "title": agent.replace("_", " ").title(),
            "agent_name": agent,
            "tool": tool,
            "resource": resource,
            "status": status,
            "tool_details": event.get("details", {}),
            "result_details": result_details,
            "timestamp": event.get("timestamp")
        }
        
        tables_accessed = result_details.get("tables", [])
        if tables_accessed:
            for j, table in enumerate(tables_accessed[:3]):
                table_node_id = f"table_{i}_{j}"
                table_short = table.split(".")[-1] if "." in table else table
                table_label = table_short.replace("_", " ")
                dot_lines.append(f'  {table_node_id} [label="{table_label}", shape=cylinder, fillcolor="#E1F5FE", color="#0288D1"];')
                nodes_added.add(table_node_id)
                edges.append((agent_node_id, table_node_id))
                
                node_list.append((table_node_id, f"🗄️ {table_short}"))
                node_details[table_node_id] = {
                    "type": "table",
                    "title": table,
                    "table_name": table,
                    "accessed_by": agent,
                    "tool_used": tool,
                    "sql_queries": result_details.get("sql", [])
                }
        elif resource:
            resource_node_id = f"resource_{i}"
            resource_label = resource.replace("_", " ")
            dot_lines.append(f'  {resource_node_id} [label="{resource_label}", shape=cylinder, fillcolor="#F3E5F5", color="#9C27B0"];')
            nodes_added.add(resource_node_id)
            edges.append((agent_node_id, resource_node_id))
            
            node_list.append((resource_node_id, f"📊 {resource_label}"))
            node_details[resource_node_id] = {
                "type": "resource",
                "title": resource.replace("_", " ").title(),
                "resource_name": resource,
                "accessed_by": agent,
                "tool_used": tool
            }
        
        prev_node = agent_node_id
    
    synthesis_event = next((e for e in execution_trace if e.get("event_type") == "synthesis" and e.get("status") == "completed"), None)
    
    if synthesis_event:
        dot_lines.append('')
        dot_lines.append('  // Synthesis node')
        dot_lines.append('  synthesis [label="Supervisor\\n(Synthesis)", fillcolor="#E8F5E9", color="#4CAF50"];')
        nodes_added.add("synthesis")
        edges.append((prev_node, "synthesis"))
        
        node_list.append(("synthesis", "Supervisor (Synthesis)"))
        node_details["synthesis"] = {
            "type": "synthesis",
            "title": "Supervisor Synthesis",
            "description": "Combines agent outputs into final response",
            "details": synthesis_event.get("details", {})
        }
        
        dot_lines.append('  response [label="Response", fillcolor="#E3F2FD", color="#1976D2"];')
        nodes_added.add("response")
        edges.append(("synthesis", "response"))
        
        node_list.append(("response", "Final Response"))
        node_details["response"] = {
            "type": "response",
            "title": "Final Response",
            "description": "The synthesized answer returned to the user"
        }
    
    dot_lines.append('')
    dot_lines.append('  // Edges')
    for from_node, to_node in edges:
        dot_lines.append(f'  {from_node} -> {to_node};')
    
    dot_lines.append("}")
    
    return "\n".join(dot_lines), node_details, node_list


def build_static_graph() -> str:
    """Build static graph showing all possible agent paths."""
    return """
digraph MultiAgentSystem {
  rankdir=TB;
  bgcolor=transparent;
  node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled"];
  edge [fontname="Helvetica", fontsize=9];
  
  start [label="START", fillcolor="#E3F2FD", color="#1976D2"];
  supervisor [label="Supervisor\\n(Planning & Synthesis)", fillcolor="#FFF3E0", color="#F57C00"];
  content [label="Content Agent\\n• Patient Feedback Search\\n• Sentiment Analysis", fillcolor="#E8F5E9", color="#4CAF50"];
  data [label="Data Analyst Agent\\n• Patient Behavior\\n• Risk Stratification", fillcolor="#E8F5E9", color="#4CAF50"];
  research [label="Research Agent\\n• Department Performance\\n• Quality Metrics", fillcolor="#E8F5E9", color="#4CAF50"];
  recommendation [label="Recommendation Agent\\n• Care Recommendations\\n• Readmission Prevention", fillcolor="#E8F5E9", color="#4CAF50"];
  end_node [label="END", fillcolor="#E3F2FD", color="#1976D2"];
  
  start -> supervisor;
  supervisor -> content [style=dashed, label="route"];
  supervisor -> data [style=dashed, label="route"];
  supervisor -> research [style=dashed, label="route"];
  supervisor -> recommendation [style=dashed, label="route"];
  content -> supervisor [label="return"];
  data -> supervisor [label="return"];
  research -> supervisor [label="return"];
  recommendation -> supervisor [label="return"];
  supervisor -> end_node [label="complete"];
}
"""


def render_node_details(node_id: str, details: Dict, agent_outputs: Dict):
    """Render detailed information for a selected node."""
    if not details:
        return
    
    node_type = details.get("type", "unknown")
    
    st.markdown(f"#### {details.get('title', 'Node Details')}")
    
    if node_type == "planning":
        st.markdown(f"**Plan Summary:** {details.get('plan_summary', 'N/A')}")
        st.markdown(f"**Total Steps:** {details.get('total_steps', 0)}")
        
        steps = details.get("steps", [])
        if steps:
            st.markdown("**Execution Steps:**")
            for step in steps:
                st.markdown(f"- Step {step.get('step_number')}: **{step.get('agent')}** → `{step.get('tool', 'N/A')}`")
    
    elif node_type == "agent":
        status = details.get("status", "unknown")
        if status == "completed":
            status_icon = "✅"
            status_color = "green"
        elif status == "completed_with_errors":
            status_icon = "⚠️"
            status_color = "orange"
        elif status == "error":
            status_icon = "❌"
            status_color = "red"
        else:
            status_icon = "⏳"
            status_color = "gray"
        
        result_details = details.get("result_details", {})
        elapsed = result_details.get("elapsed_seconds", 0)
        
        st.markdown(f"{status_icon} **{status.upper()}** in {elapsed}s")
        
        st.markdown("---")
        st.markdown("##### Actions Performed")
        
        tool = details.get("tool", "N/A")
        tool_type = result_details.get("tool_type", "unknown")
        
        if tool_type == "cortex_search":
            st.markdown(f"🔍 **Semantic Search** using `{tool}`")
            if details.get("resource"):
                st.markdown(f"   - Search Index: `{details.get('resource')}`")
        elif tool_type == "cortex_analyst":
            st.markdown(f"📊 **Text-to-SQL Analysis** using `{tool}`")
        else:
            st.markdown(f"⚙️ **Tool Execution:** `{tool}`")
        
        tables = result_details.get("tables", [])
        if tables:
            st.markdown("---")
            st.markdown("##### 🗄️ Database Tables Accessed")
            for table in tables:
                st.code(table, language=None)
        
        databases = result_details.get("databases", [])
        if databases:
            st.markdown(f"**Databases:** {', '.join(databases)}")
        
        sql_queries = result_details.get("sql", [])
        if sql_queries:
            st.markdown("---")
            st.markdown(f"##### 📝 SQL Queries Executed ({len(sql_queries)})")
            for i, sql in enumerate(sql_queries):
                with st.expander(f"Query {i+1}", expanded=(i == 0)):
                    st.code(sql, language="sql")
                    if result_details.get("query_ids") and i < len(result_details["query_ids"]):
                        st.caption(f"Query ID: `{result_details['query_ids'][i]}`")
        
        errors = result_details.get("errors", [])
        if errors:
            st.markdown("---")
            st.markdown("##### ⚠️ Errors")
            for err in errors:
                st.error(err)
        
        agent_name = details.get("agent_name", "")
        if agent_name and agent_name in agent_outputs:
            st.markdown("---")
            with st.expander("📄 Agent Response", expanded=False):
                output = agent_outputs[agent_name]
                st.markdown(output[:3000] + "..." if len(output) > 3000 else output)
    
    elif node_type == "table":
        st.markdown(f"**Full Table Name:** `{details.get('table_name', 'N/A')}`")
        st.markdown(f"**Accessed By:** `{details.get('accessed_by', 'N/A')}`")
        st.markdown(f"**Tool Used:** `{details.get('tool_used', 'N/A')}`")
        
        sql_queries = details.get("sql_queries", [])
        if sql_queries:
            st.markdown("---")
            st.markdown("##### SQL Queries on this Table")
            for i, sql in enumerate(sql_queries):
                with st.expander(f"Query {i+1}", expanded=(i == 0)):
                    st.code(sql, language="sql")
    
    elif node_type == "resource":
        st.markdown(f"**Resource Name:** `{details.get('resource_name', 'N/A')}`")
        st.markdown(f"**Accessed By:** `{details.get('accessed_by', 'N/A')}`")
        st.markdown(f"**Tool Used:** `{details.get('tool_used', 'N/A')}`")
        st.info("This represents a Snowflake data resource (Cortex Search index or Semantic Model) accessed during query execution.")
    
    elif node_type == "synthesis":
        st.markdown(details.get("description", ""))
        synth_details = details.get("details", {})
        if synth_details:
            with st.expander("Synthesis Details", expanded=False):
                st.json(synth_details)
    
    else:
        st.markdown(details.get("description", ""))


if "messages" not in st.session_state:
    st.session_state.messages = []
if "execution_trace" not in st.session_state:
    st.session_state.execution_trace = []
if "plan" not in st.session_state:
    st.session_state.plan = {}
if "logs" not in st.session_state:
    st.session_state.logs = []
if "agent_outputs" not in st.session_state:
    st.session_state.agent_outputs = {}
if "node_details" not in st.session_state:
    st.session_state.node_details = {}
if "node_list" not in st.session_state:
    st.session_state.node_list = []
if "pending_query" not in st.session_state:
    st.session_state.pending_query = None

live_logs = []

def log_callback(message: str):
    """Capture log messages for display."""
    live_logs.append(message)


set_log_callback(log_callback)


st.title("🏥 Healthcare Multi-Agent Intelligence")

try:
    if not is_running_in_sis():
        info = get_session_info()
        st.caption(f"Connected to Snowflake | DB: {info.get('database')} | WH: {info.get('warehouse')}")
except Exception as e:
    st.warning(f"Connection info unavailable: {e}")

col_chat, col_viz = st.columns([3, 2])

with col_chat:
    st.subheader("Chat")
    
    chat_container = st.container(height=500)
    
    with chat_container:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"], avatar="🧑‍💼" if msg["role"] == "user" else "🤖"):
                st.markdown(msg["content"])
    
    prompt = st.chat_input("Ask about patients, departments, readmissions, or satisfaction...")
    
    query_to_run = prompt or st.session_state.pending_query
    
    if query_to_run:
        st.session_state.pending_query = None
        
        if prompt:
            st.session_state.messages.append({"role": "user", "content": query_to_run})
        st.session_state.logs = []
        live_logs.clear()
        
        with st.status("Processing query...", expanded=True) as status:
            log_placeholder = st.empty()
            
            import threading
            result_holder = {"result": None, "error": None}
            
            def run_in_thread():
                try:
                    result_holder["result"] = run_query(query_to_run, verbose=True)
                except Exception as e:
                    result_holder["error"] = str(e)
            
            thread = threading.Thread(target=run_in_thread)
            thread.start()
            
            while thread.is_alive():
                if live_logs:
                    log_placeholder.code("\n".join(live_logs), language=None)
                time.sleep(0.2)
            
            thread.join()
            
            if live_logs:
                log_placeholder.code("\n".join(live_logs), language=None)
                st.session_state.logs = live_logs.copy()
            
            if result_holder["error"]:
                status.update(label="Error!", state="error")
                response = f"Error: {result_holder['error']}"
                st.session_state.messages.append({"role": "assistant", "content": response})
            else:
                result = result_holder["result"]
                response = result.get("response", "No response generated.")
                st.session_state.execution_trace = result.get("execution_trace", [])
                st.session_state.plan = result.get("plan", {})
                st.session_state.agent_outputs = result.get("agent_outputs", {})
                st.session_state.messages.append({"role": "assistant", "content": response})
                status.update(label="Complete!", state="complete")
        
        st.rerun()
    
    if st.session_state.logs:
        with st.expander("Execution Logs", expanded=False):
            st.code("\n".join(st.session_state.logs), language=None)

with col_viz:
    st.subheader("Execution Flow")
    
    if st.session_state.execution_trace:
        dag_dot, node_details, node_list = build_execution_dag(
            st.session_state.execution_trace,
            st.session_state.plan
        )
        st.session_state.node_details = node_details
        st.session_state.node_list = node_list
        
        st.graphviz_chart(dag_dot)
        
        st.divider()
        st.subheader("Step Details")
        
        if node_list:
            options = {node_id: label for node_id, label in node_list}
            selected_node = st.selectbox(
                "Select a step to view details:",
                options.keys(),
                format_func=lambda x: options[x],
                index=None,
                placeholder="Choose a step..."
            )
            
            if selected_node and selected_node in node_details:
                render_node_details(
                    selected_node,
                    node_details[selected_node],
                    st.session_state.agent_outputs
                )
    else:
        st.graphviz_chart(build_static_graph())
        st.caption("Ask a question to see the execution flow")

with st.sidebar:
    st.header("Available Agents")
    
    for agent_name in AGENT_NAMES:
        config = AGENT_CONFIG.get(agent_name, {})
        with st.expander(agent_name.replace("_", " ").title(), expanded=False):
            st.markdown(f"**{config.get('description', 'N/A')}**")
            st.markdown("**Tools:**")
            for tool in config.get("tools", []):
                tool_type = tool.get("type", "unknown")
                icon = "🔍" if tool_type == "cortex_search" else "📊" if tool_type == "cortex_analyst" else "⚙️"
                st.markdown(f"- {icon} {tool.get('name', 'Unknown')}")
    
    st.divider()
    
    st.header("Example Queries")
    
    st.caption("**Content Agent (Feedback & Sentiment)**")
    content_examples = [
        "Search for patient feedback mentioning wait times",
        "What are patients saying about the Cardiology department?",
        "Analyze sentiment trends in patient satisfaction surveys",
    ]
    for ex in content_examples:
        if st.button(ex, key=f"content_{ex[:20]}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.session_state.pending_query = ex
            st.rerun()
    
    st.caption("**Data Analyst Agent (Metrics & Risk)**")
    data_examples = [
        "What is the average wait time by department?",
        "Which patients are at highest risk for readmission?",
        "Analyze no-show rates across all departments",
    ]
    for ex in data_examples:
        if st.button(ex, key=f"data_{ex[:20]}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.session_state.pending_query = ex
            st.rerun()
    
    st.caption("**Research Agent (Strategic Analysis)**")
    research_examples = [
        "Compare department performance across Cardiology and Oncology",
        "Which departments have the highest patient satisfaction?",
        "Analyze the relationship between wait times and satisfaction",
    ]
    for ex in research_examples:
        if st.button(ex, key=f"research_{ex[:20]}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.session_state.pending_query = ex
            st.rerun()
    
    st.caption("**Recommendation Agent**")
    rec_examples = [
        "What interventions should we prioritize to reduce readmissions?",
        "Give me recommendations for improving Cardiology department",
    ]
    for ex in rec_examples:
        if st.button(ex, key=f"rec_{ex[:20]}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.session_state.pending_query = ex
            st.rerun()
    
    st.caption("**Multi-Agent Analysis**")
    multi_examples = [
        "Comprehensive analysis of high-risk patients with care recommendations",
        "What's driving patient dissatisfaction and what should we do about it?",
        "Full department assessment for Cardiology with improvement plan",
    ]
    for ex in multi_examples:
        if st.button(ex, key=f"multi_{ex[:20]}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.session_state.pending_query = ex
            st.rerun()
    
    st.divider()
    
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.execution_trace = []
        st.session_state.plan = {}
        st.session_state.logs = []
        st.session_state.agent_outputs = {}
        st.session_state.node_details = {}
        st.session_state.node_list = []
        st.rerun()
