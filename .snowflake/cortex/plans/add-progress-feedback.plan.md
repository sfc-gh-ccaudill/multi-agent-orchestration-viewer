# Plan: Add Progress Feedback to Multi-Agent System

## Overview

Add real-time progress feedback to the Streamlit app so users can see exactly what's happening during query execution. This will use Streamlit's `st.status` component to show live updates as the system progresses through planning, agent execution, and synthesis phases.

## Current Flow

```mermaid
sequenceDiagram
    participant User
    participant Streamlit
    participant Supervisor
    participant Agents
    participant Snowflake

    User->>Streamlit: Submit query
    Streamlit->>Supervisor: run_query()
    Note over Streamlit: Shows only spinner
    Supervisor->>Snowflake: Planning LLM call
    Snowflake-->>Supervisor: Plan JSON
    Supervisor->>Agents: Execute step 1
    Agents->>Snowflake: Cortex Agent API
    Snowflake-->>Agents: Results
    Agents->>Supervisor: Return results
    Supervisor->>Snowflake: Synthesis LLM call
    Snowflake-->>Supervisor: Final response
    Supervisor-->>Streamlit: Complete result
    Streamlit-->>User: Show response
```

## Implementation

### Task 1: Add streaming status updates to supervisor

Modify [src/agents/supervisor.py](src/agents/supervisor.py) to emit detailed progress events:

- Emit "Planning started" with query preview
- Emit "Planning complete" with step count
- Emit "Routing to {agent}" for each step
- Emit "Synthesis started" 
- Emit "Synthesis complete"

```python
# Example log messages to add:
_log("🧠 Planning: Analyzing query...")
_log(f"🧠 Planning: Created {len(steps)} step plan")
_log(f"📤 Routing: Step {step_num}/{total} → {agent_name}")
_log("🔄 Synthesis: Combining agent results...")
```

### Task 2: Add streaming status updates to workers

Modify [src/agents/workers.py](src/agents/workers.py) to emit progress during agent execution:

- Emit when agent starts processing
- Emit when calling Cortex Agent API
- Emit progress during streaming (chunk count)
- Emit when complete with timing

```python
# Example log messages to add:
_log(f"🔧 {agent_name}: Calling {tool_name}...")
_log(f"🔧 {agent_name}: Processing response...")
_log(f"✓ {agent_name}: Complete in {elapsed:.1f}s")
```

### Task 3: Create live progress display in Streamlit

Modify [streamlit_app.py](streamlit_app.py) to replace the simple spinner with a `st.status` component that shows live updates:

```python
with st.status("Processing query...", expanded=True) as status:
    # Logs will stream into this container
    log_container = st.empty()
    
    result = run_query(prompt, verbose=True)
    
    status.update(label="Complete!", state="complete")
```

Key changes:
- Replace `st.spinner()` with `st.status()`
- Update `log_callback` to write to a Streamlit container
- Show accumulated logs in real-time

### Task 4: Add timing information to progress events

Add elapsed time tracking to provide users with timing context:

- Track start time when query begins
- Include elapsed time in log messages
- Show total execution time when complete

```python
import time
_start_time = None

def _log_with_time(message: str):
    global _start_time
    if _start_time is None:
        _start_time = time.time()
    elapsed = time.time() - _start_time
    _log(f"[{elapsed:5.1f}s] {message}")
```

## Files to Modify

| File | Changes |
|------|---------|
| [src/agents/supervisor.py](src/agents/supervisor.py) | Add detailed progress logs with timing |
| [src/agents/workers.py](src/agents/workers.py) | Add agent execution progress logs |
| [streamlit_app.py](streamlit_app.py) | Replace spinner with st.status, update log display |

## Expected Result

Users will see a live progress display like:

```
Processing query...
[  0.0s] 🧠 Planning: Analyzing query...
[  2.3s] 🧠 Planning: Created 2 step plan
[  2.3s] 📤 Routing: Step 1/2 → RESEARCH_AGENT
[  2.3s] 🔧 Research Agent: Calling STRATEGIC_MARKET_ANALYST...
[ 15.2s] ✓ Research Agent: Complete (2,341 chars)
[ 15.2s] 📤 Routing: Step 2/2 → DATA_ANALYST_AGENT
[ 15.2s] 🔧 Data Analyst: Calling BUSINESS_INTELLIGENCE_ANALYST...
[ 28.1s] ✓ Data Analyst: Complete (1,892 chars)
[ 28.1s] 🔄 Synthesis: Combining agent results...
[ 32.4s] ✅ Complete!
```

This gives users clear visibility into what's happening and approximately how long each step takes.