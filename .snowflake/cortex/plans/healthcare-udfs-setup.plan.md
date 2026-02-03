# Plan: Healthcare UDFs Setup Script

## Overview
Create `/Users/ccaudill/src/github/labs/explore/agent_view/src/sql/03_setup_udfs.sql` with 5 UDFs demonstrating SQL analytics and AI-powered analysis on the healthcare dataset.

## UDFs to Create

### 1. PREDICT_READMISSION_RISK (AI-Powered)
Uses `SNOWFLAKE.CORTEX.COMPLETE` to analyze a patient's history and predict readmission likelihood.

```sql
CREATE OR REPLACE FUNCTION PREDICT_READMISSION_RISK(
    patient_id VARCHAR,
    primary_condition VARCHAR,
    age_group VARCHAR,
    risk_score VARCHAR,
    appointment_count INT,
    no_show_count INT,
    prior_readmissions INT
)
RETURNS OBJECT
AS $$
  SELECT SNOWFLAKE.CORTEX.COMPLETE(
    'llama3.1-70b',
    'Analyze this patient profile and predict readmission risk...'
  )
$$;
```

### 2. GENERATE_PATIENT_SUMMARY (AI-Powered)
Uses AI to generate a natural language summary of a patient's healthcare journey.

```sql
CREATE OR REPLACE FUNCTION GENERATE_PATIENT_SUMMARY(
    patient_id VARCHAR
)
RETURNS VARCHAR
-- Aggregates patient data and uses AI_COMPLETE to generate summary
```

### 3. ANALYZE_FEEDBACK_SENTIMENT (AI-Powered)
Uses `SNOWFLAKE.CORTEX.SENTIMENT` to analyze patient feedback text.

```sql
CREATE OR REPLACE FUNCTION ANALYZE_FEEDBACK_SENTIMENT(feedback_text VARCHAR)
RETURNS OBJECT
-- Returns sentiment score and category (positive/negative/neutral)
```

### 4. CALCULATE_DEPARTMENT_METRICS (Pure SQL)
Calculates key performance metrics for a department.

```sql
CREATE OR REPLACE FUNCTION CALCULATE_DEPARTMENT_METRICS(dept VARCHAR)
RETURNS OBJECT
-- Returns avg_wait_time, no_show_rate, avg_satisfaction, appointment_count
```

### 5. STRATIFY_PATIENT_RISK (Pure SQL)
Calculates a composite risk score based on multiple factors.

```sql
CREATE OR REPLACE FUNCTION STRATIFY_PATIENT_RISK(
    age_group VARCHAR,
    primary_condition VARCHAR,
    no_show_rate FLOAT,
    prior_readmissions INT
)
RETURNS OBJECT
-- Returns risk_level, risk_score, contributing_factors
```

## File Location
`/Users/ccaudill/src/github/labs/explore/agent_view/src/sql/03_setup_udfs.sql`

## Dependencies
- PATIENTS_DB.PUBLIC tables must exist (created by 01_setup_database.sql)
- Cortex AI functions require appropriate privileges
