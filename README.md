# Healthcare Multi-Agent Intelligence System

A Streamlit application demonstrating **multi-agent orchestration** using Snowflake Cortex Agents with LangGraph. The primary purpose is to **visualize complex agent routing** and provide detailed visibility into each execution step.

## Purpose

This repository showcases:
- **Agent-to-Agent Communication**: How multiple specialized agents collaborate on complex healthcare queries
- **Execution Flow Visualization**: Real-time DAG visualization showing query routing, data access, and synthesis
- **Step-by-Step Details**: SQL queries executed, database tables accessed, and agent responses

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      User Query                              │
└─────────────────────────┬───────────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                     Supervisor                               │
│  • Plans execution (selects agents + order)                  │
│  • Routes to agents sequentially                             │
│  • Synthesizes final response                                │
└───────┬─────────┬─────────┬─────────┬───────────────────────┘
        │         │         │         │
        ▼         ▼         ▼         ▼
┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────────────┐
│  Content  │ │   Data    │ │ Research  │ │  Recommendation   │
│   Agent   │ │  Analyst  │ │   Agent   │ │      Agent        │
│           │ │   Agent   │ │           │ │                   │
│ • Search  │ │ • SQL     │ │ • Dept    │ │ • Care Plans      │
│ • Sentim. │ │ • Metrics │ │ • Quality │ │ • Interventions   │
└─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────────┬─────────┘
      │             │             │                 │
      └─────────────┴──────┬──────┴─────────────────┘
                           ▼
                    Return to Supervisor
                           ▼
                    Final Response
```

**Key Point**: The supervisor uses **pre-planned orchestration** - it decides ALL agents to use upfront before any agent runs. Agents return results to the supervisor, which routes to the next planned agent or synthesizes the final response.

## Code Structure

```
agent_view/
├── streamlit_app.py          # Main UI with chat interface and DAG visualization
├── src/
│   ├── __init__.py           # Package exports
│   ├── config.py             # Agent registry and configuration
│   ├── state.py              # LangGraph state definition with execution trace
│   ├── connection.py         # Snowflake connection management (singleton)
│   ├── prompts.py            # Planning and synthesis prompt templates
│   ├── helpers.py            # Message parsing, SQL extraction, plan utilities
│   ├── graph.py              # LangGraph workflow builder
│   ├── main.py               # CLI entry point and run_query function
│   └── agents/
│       ├── __init__.py
│       ├── supervisor.py     # Planning, routing, and synthesis logic
│       └── workers.py        # Agent node implementations
├── src/sql/
│   ├── 01_setup_database.sql     # Database, tables, and CSV data loading
│   ├── 02_setup_cortex.sql       # Cortex Search service and Semantic Views
│   ├── 03_setup_udfs.sql         # UDFs (AI-powered and pure SQL)
│   └── 04_setup_cortex_agents.sql # Cortex Agent definitions
└── data/
    ├── patients.csv              # Patient demographics
    ├── appointments.csv          # Appointment records
    ├── satisfaction_surveys.csv  # Patient feedback
    └── readmissions.csv          # Readmission events
```

### Key Components

| File | Purpose |
|------|---------|
| `supervisor.py` | Three-phase orchestration: (1) Planning - creates execution plan, (2) Routing - dispatches to next agent, (3) Synthesis - combines results |
| `workers.py` | Factory pattern creates agent nodes that call Snowflake Cortex Agents, parse responses, and extract SQL/table metadata |
| `helpers.py` | Parses streaming responses, extracts SQL queries and table names, manages execution context between agents |
| `state.py` | LangGraph state with `execution_trace` for DAG visualization |
| `streamlit_app.py` | Renders chat, builds Graphviz DAG from execution trace, shows step details |

## Available Agents

| Agent | Tools | Data Access | Best For |
|-------|-------|-------------|----------|
| **CONTENT_AGENT** | Cortex Search, Sentiment UDF | PATIENT_FEEDBACK_SEARCH | Semantic search for patient complaints/feedback |
| **DATA_ANALYST_AGENT** | Cortex Analyst, Risk UDF | PATIENT_BEHAVIOR_ANALYST | Wait times, no-shows, appointment patterns, readmission metrics |
| **RESEARCH_AGENT** | Cortex Analyst, Dept Metrics UDF | PATIENT_STRATEGIC_ANALYST | Department performance, satisfaction trends, strategic insights |
| **RECOMMENDATION_AGENT** | Cortex Analyst, Risk Predictor UDF | PATIENT_BEHAVIOR_ANALYST | Care recommendations, intervention priorities, action plans |

## Setup

### Prerequisites
- Python 3.11+
- Snowflake account with Cortex Agents enabled
- Connection configured in `~/.snowflake/config.toml`

### 1. Set Up Snowflake Objects

Run the SQL scripts in order:

```bash
# 1. Create database and load data
snowsql -f src/sql/01_setup_database.sql

# 2. Create Cortex Search and Semantic Views  
snowsql -f src/sql/02_setup_cortex.sql

# 3. Create UDFs
snowsql -f src/sql/03_setup_udfs.sql

# 4. Create Cortex Agents
snowsql -f src/sql/04_setup_cortex_agents.sql
```

**Note**: Before running `01_setup_database.sql`, upload the CSV files from the `data/` folder to the stage:
```sql
PUT file:///path/to/data/patients.csv @patient_data_stage AUTO_COMPRESS=FALSE;
PUT file:///path/to/data/appointments.csv @patient_data_stage AUTO_COMPRESS=FALSE;
PUT file:///path/to/data/satisfaction_surveys.csv @patient_data_stage AUTO_COMPRESS=FALSE;
PUT file:///path/to/data/readmissions.csv @patient_data_stage AUTO_COMPRESS=FALSE;
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

Create a `.env` file or set environment variables:

```bash
export SNOWFLAKE_CONNECTION_NAME=default
export SNOWFLAKE_WAREHOUSE=COMPUTE_WH
```

### 4. Run the Application

```bash
streamlit run streamlit_app.py
```

### CLI Usage

```bash
python -m src "What is the average wait time by department?"
```

## Visualization Features

### Execution Flow DAG
- Shows the actual execution path for each query
- Color-coded nodes: Planning (orange), Agents (green/yellow/red), Data (blue)
- Displays database tables accessed as cylinder nodes

### Step Details Panel
Click any node in the DAG to see:
- **SQL Queries**: Actual SQL executed by Cortex Analyst
- **Tables Accessed**: Database.Schema.Table references
- **Agent Response**: Full output from each agent
- **Timing**: Elapsed time for each step

## Example Queries

**Single Agent**:
- "What is the average wait time by department?"
- "Search for patient feedback mentioning wait times"
- "Which patients are at highest risk for readmission?"

**Multi-Agent (Agent-to-Agent)**:
- "Give me recommendations for reducing readmissions in high-risk patients"
- "Analyze wait time complaints and compare with actual department metrics"
- "What's driving patient dissatisfaction and what should we do about it?"

## How Agent Routing Works

1. **User submits query** → Supervisor receives it
2. **Planning Phase**: Supervisor analyzes query, creates execution plan with ordered agent list
3. **Execution Phase**: Supervisor routes to each agent in sequence
   - Agent executes its tools (Search or Analyst)
   - Agent returns results to Supervisor
   - Supervisor routes to next agent (with context from previous agents)
4. **Synthesis Phase**: Supervisor combines all agent outputs into final response

The plan is **immutable** - once created, the supervisor follows it exactly without re-evaluation.
