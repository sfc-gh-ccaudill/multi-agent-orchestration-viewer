"""Configuration constants and agent registry for the multi-agent system."""

import os

AGENT_DATABASE = "SNOWFLAKE_INTELLIGENCE"
AGENT_SCHEMA = "AGENTS"
AGENT_WAREHOUSE = os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH')

AGENT_NAMES = ["CONTENT_AGENT", "DATA_ANALYST_AGENT", "RESEARCH_AGENT", "RECOMMENDATION_AGENT"]

AGENT_CONFIG = {
    "CONTENT_AGENT": {
        "description": "Patient feedback, sentiment analysis, and satisfaction intelligence specialist",
        "tools": [
            {"name": "PATIENT_FEEDBACK_SEARCH", "type": "cortex_search"},
            {"name": "FEEDBACK_SENTIMENT_ANALYZER", "type": "generic"}
        ],
        "resources": ["PATIENT_FEEDBACK_SEARCH"]
    },
    "DATA_ANALYST_AGENT": {
        "description": "Patient behavior, operational metrics, and predictive analytics specialist",
        "tools": [
            {"name": "PATIENT_BEHAVIOR_ANALYST", "type": "cortex_analyst"},
            {"name": "PATIENT_RISK_CALCULATOR", "type": "generic"}
        ],
        "resources": ["PATIENT_BEHAVIOR_ANALYST"]
    },
    "RESEARCH_AGENT": {
        "description": "Strategic analysis, department performance, and quality metrics specialist",
        "tools": [
            {"name": "STRATEGIC_HEALTHCARE_ANALYST", "type": "cortex_analyst"},
            {"name": "DEPARTMENT_METRICS_CALCULATOR", "type": "generic"}
        ],
        "resources": ["PATIENT_STRATEGIC_ANALYST"]
    },
    "RECOMMENDATION_AGENT": {
        "description": "Strategic recommendation synthesizer - orchestrated via Python/LangGraph",
        "tools": [
            {"name": "RECOMMENDATION_DATA_ANALYST", "type": "cortex_analyst"},
            {"name": "READMISSION_RISK_PREDICTOR", "type": "generic"}
        ],
        "resources": ["PATIENT_BEHAVIOR_ANALYST"]
    }
}

SUPERVISOR_MODEL_CONFIG = {
    "model": "claude-4-sonnet",
    "temperature": 0.1,
    "max_tokens": 2000
}

DATA_FIELDS = {
    "PATIENTS": ["patient_id", "age_group", "gender", "insurance_type", "primary_condition", "enrollment_date", "zip_code", "risk_score"],
    "APPOINTMENTS": ["appointment_id", "patient_id", "department", "provider_id", "scheduled_date", "appointment_type", "wait_time_minutes", "duration_minutes", "no_show", "status"],
    "SATISFACTION_SURVEYS": ["survey_id", "patient_id", "appointment_id", "department", "rating", "feedback_text", "survey_date"],
    "READMISSIONS": ["readmission_id", "patient_id", "original_discharge_date", "readmission_date", "days_since_discharge", "readmission_reason", "department", "severity", "preventable"]
}
