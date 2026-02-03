---
name: "agent-to-agent-demo"
created: "2026-01-30T16:47:09.660Z"
status: pending
---

#    Plan: Add Agent-to-Agent Calling for Snowflake Agents Demo

## Overview

Add a new **RECOMMENDATION\_AGENT** and enable **bidirectional peer collaboration** where:

- RECOMMENDATION\_AGENT can call CONTENT\_AGENT, DATA\_ANALYST\_AGENT, and RESEARCH\_AGENT
- The 3 existing worker agents can call RECOMMENDATION\_AGENT for synthesis

## Architecture

```
flowchart TD
    User[User Query] --> Supervisor
    Supervisor --> Content[CONTENT_AGENT]
    Supervisor --> DataAnalyst[DATA_ANALYST_AGENT]
    Supervisor --> Research[RESEARCH_AGENT]
    Supervisor --> Recommendation[RECOMMENDATION_AGENT]
    
    Content -->|GET_RECOMMENDATIONS| Recommendation
    DataAnalyst -->|GET_RECOMMENDATIONS| Recommendation
    Research -->|GET_RECOMMENDATIONS| Recommendation
    
    Recommendation -->|SENTIMENT_SPECIALIST| Content
    Recommendation -->|METRICS_SPECIALIST| DataAnalyst
    Recommendation -->|MARKET_SPECIALIST| Research
    
    Content --> Supervisor
    DataAnalyst --> Supervisor
    Research --> Supervisor
    Recommendation --> Supervisor
```

## Implementation Steps

### 1. Create RECOMMENDATION\_AGENT SQL

Create new file: `src/sql/06_setup_recommendation_agent.sql`

```
CREATE OR REPLACE AGENT RECOMMENDATION_AGENT
  COMMENT = 'Strategic recommendation synthesizer that orchestrates insights from specialist agents'
FROM SPECIFICATION $$
{
    "models": {"orchestration": "claude-4-sonnet"},
    "orchestration": {"budget": {"seconds": 120, "tokens": 64000}},
    "instructions": {
        "system": "Strategic Recommendation Agent that synthesizes insights from multiple specialist agents...",
        "orchestration": "When generating recommendations: 1) Identify needed data 2) Call specialist agents 3) Synthesize responses 4) Prioritize by impact",
        "response": "Provide 3-5 prioritized recommendations with action items, evidence, impact, and timeline"
    },
    "tools": [
        {"tool_spec": {"type": "cortex_agent", "name": "SENTIMENT_SPECIALIST", "description": "Call Content Agent for sentiment/feedback"}},
        {"tool_spec": {"type": "cortex_agent", "name": "METRICS_SPECIALIST", "description": "Call Data Analyst Agent for metrics"}},
        {"tool_spec": {"type": "cortex_agent", "name": "MARKET_SPECIALIST", "description": "Call Research Agent for market intel"}}
    ],
    "tool_resources": {
        "SENTIMENT_SPECIALIST": {"agent": "SNOWFLAKE_INTELLIGENCE.AGENTS.CONTENT_AGENT"},
        "METRICS_SPECIALIST": {"agent": "SNOWFLAKE_INTELLIGENCE.AGENTS.DATA_ANALYST_AGENT"},
        "MARKET_SPECIALIST": {"agent": "SNOWFLAKE_INTELLIGENCE.AGENTS.RESEARCH_AGENT"}
    }
}
$$;
```

### 2. Update Existing Agents with Agent-Calling Tool

Modify `src/sql/05_setup_cortex_agents.sql` to add a `GET_RECOMMENDATIONS` tool to each worker agent:

Add to each agent's `tools` array:

```
{
    "tool_spec": {
        "type": "cortex_agent",
        "name": "GET_RECOMMENDATIONS",
        "description": "Call the Recommendation Agent to synthesize your findings into actionable business recommendations."
    }
}
```

Add to each agent's `tool_resources`:

```
"GET_RECOMMENDATIONS": {
    "agent": "SNOWFLAKE_INTELLIGENCE.AGENTS.RECOMMENDATION_AGENT"
}
```

### 3. Update Python Config

Modify `src/config.py`:

```
AGENT_NAMES = ["CONTENT_AGENT", "DATA_ANALYST_AGENT", "RESEARCH_AGENT", "RECOMMENDATION_AGENT"]

AGENT_CONFIG["RECOMMENDATION_AGENT"] = {
    "description": "Strategic recommendation synthesizer that orchestrates specialist agents",
    "tools": [
        {"name": "SENTIMENT_SPECIALIST", "type": "cortex_agent"},
        {"name": "METRICS_SPECIALIST", "type": "cortex_agent"},
        {"name": "MARKET_SPECIALIST", "type": "cortex_agent"},
    ],
    "resources": ["CONTENT_AGENT", "DATA_ANALYST_AGENT", "RESEARCH_AGENT"]
}
```

### 4. Add Recommendation Agent Node

Modify `src/agents/workers.py` to add:

```
recommendation_agent_node = _create_agent_node("RECOMMENDATION_AGENT", "💡")
```

Update `src/agents/__init__.py` to export the new node.

### 5. Update Graph with New Node

Modify `src/graph.py`:

```
def build_graph():
    workflow = StateGraph(State)
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("CONTENT_AGENT", content_agent_node)
    workflow.add_node("DATA_ANALYST_AGENT", data_analyst_agent_node)
    workflow.add_node("RESEARCH_AGENT", research_agent_node)
    workflow.add_node("RECOMMENDATION_AGENT", recommendation_agent_node)  # NEW
    workflow.add_edge(START, "supervisor")
    return workflow.compile()
```

Update `get_graph_structure()` to include the new node and edges.

### 6. Demo Scenarios

| Query                                                        | Expected Flow                                                                                      |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| "Give me recommendations for reducing churn in healthcare"   | Supervisor -> Recommendation -> (DataAnalyst + Content + Research) -> Recommendation -> Supervisor |
| "Analyze CUST\_008568 and provide retention recommendations" | Supervisor -> DataAnalyst -> Recommendation -> Supervisor                                          |
| "What should we do about API complaints?"                    | Supervisor -> Content -> Recommendation -> (DataAnalyst) -> Recommendation -> Supervisor           |

## Files Modified

| File                                        | Change                                     |
| ------------------------------------------- | ------------------------------------------ |
| `src/sql/06_setup_recommendation_agent.sql` | NEW - Create RECOMMENDATION\_AGENT         |
| `src/sql/05_setup_cortex_agents.sql`        | Add GET\_RECOMMENDATIONS tool to 3 agents  |
| `src/config.py`                             | Add RECOMMENDATION\_AGENT to config        |
| `src/agents/workers.py`                     | Add recommendation\_agent\_node            |
| `src/agents/__init__.py`                    | Export new node                            |
| `src/graph.py`                              | Register new node and update visualization |
