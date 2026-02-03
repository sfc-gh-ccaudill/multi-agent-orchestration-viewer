# Plan: Healthcare SQL Setup Scripts

## Overview

Create three SQL scripts in [src/sql/](src/sql/) to set up the `PATIENTS_DB` database with healthcare data for the multi-agent demo.

## Data Model

```mermaid
erDiagram
    PATIENTS ||--o{ APPOINTMENTS : has
    PATIENTS ||--o{ SATISFACTION_SURVEYS : submits
    PATIENTS ||--o{ READMISSIONS : experiences
    APPOINTMENTS ||--o| SATISFACTION_SURVEYS : generates
    
    PATIENTS {
        string patient_id PK
        string age_group
        string gender
        string insurance_type
        string primary_condition
        date enrollment_date
        string zip_code
        string risk_score
    }
    
    APPOINTMENTS {
        string appointment_id PK
        string patient_id FK
        string department
        string provider_id
        date scheduled_date
        string appointment_type
        int wait_time_minutes
        int duration_minutes
        boolean no_show
        string status
    }
    
    SATISFACTION_SURVEYS {
        string survey_id PK
        string patient_id FK
        string appointment_id FK
        string department
        int rating
        string feedback_text
        date survey_date
    }
    
    READMISSIONS {
        string readmission_id PK
        string patient_id FK
        date original_discharge_date
        date readmission_date
        int days_since_discharge
        string readmission_reason
        string department
        string severity
        string preventable
    }
```

---

## Script 1: [01_setup_database.sql](src/sql/01_setup_database.sql)

Creates `PATIENTS_DB` database, tables, and loads data from CSV files.

### Structure

```sql
-- Create database and schema
CREATE DATABASE IF NOT EXISTS PATIENTS_DB;
USE DATABASE PATIENTS_DB;
CREATE SCHEMA IF NOT EXISTS PUBLIC;

-- Create file format for CSV loading
CREATE OR REPLACE FILE FORMAT csv_format
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1;

-- Create stage for CSV files (user uploads files here)
CREATE OR REPLACE STAGE patient_data_stage
    FILE_FORMAT = csv_format;

-- PATIENTS table
CREATE OR REPLACE TABLE PATIENTS (
    patient_id VARCHAR(20) PRIMARY KEY,
    age_group VARCHAR(10),
    gender VARCHAR(5),
    insurance_type VARCHAR(20),
    primary_condition VARCHAR(50),
    enrollment_date DATE,
    zip_code VARCHAR(10),
    risk_score VARCHAR(10)
);

-- APPOINTMENTS table
CREATE OR REPLACE TABLE APPOINTMENTS (
    appointment_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20) REFERENCES PATIENTS(patient_id),
    department VARCHAR(50),
    provider_id VARCHAR(20),
    scheduled_date DATE,
    appointment_type VARCHAR(30),
    wait_time_minutes INTEGER,
    duration_minutes INTEGER,
    no_show BOOLEAN,
    status VARCHAR(20)
);

-- SATISFACTION_SURVEYS table
CREATE OR REPLACE TABLE SATISFACTION_SURVEYS (
    survey_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20) REFERENCES PATIENTS(patient_id),
    appointment_id VARCHAR(20) REFERENCES APPOINTMENTS(appointment_id),
    department VARCHAR(50),
    rating INTEGER,
    feedback_text VARCHAR(2000),
    survey_date DATE
);

-- READMISSIONS table
CREATE OR REPLACE TABLE READMISSIONS (
    readmission_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20) REFERENCES PATIENTS(patient_id),
    original_discharge_date DATE,
    readmission_date DATE,
    days_since_discharge INTEGER,
    readmission_reason VARCHAR(100),
    department VARCHAR(50),
    severity VARCHAR(20),
    preventable VARCHAR(10)
);

-- COPY commands (user runs after uploading CSVs to stage)
-- PUT file:///path/to/patients.csv @patient_data_stage;
COPY INTO PATIENTS FROM @patient_data_stage/patients.csv;
COPY INTO APPOINTMENTS FROM @patient_data_stage/appointments.csv;
COPY INTO SATISFACTION_SURVEYS FROM @patient_data_stage/satisfaction_surveys.csv;
COPY INTO READMISSIONS FROM @patient_data_stage/readmissions.csv;
```

---

## Script 2: [02_setup_cortex_search.sql](src/sql/02_setup_cortex_search.sql)

Creates Cortex Search service on `SATISFACTION_SURVEYS.feedback_text` for the Content Agent.

### Structure

Based on existing pattern in [05_setup_cortex_agents.sql](src/sql/05_setup_cortex_agents.sql):
- Search service name: `PATIENT_FEEDBACK_SEARCH`
- Searchable column: `feedback_text`
- ID column: `survey_id`
- Additional columns for context: `patient_id`, `department`, `rating`, `survey_date`

```sql
USE DATABASE PATIENTS_DB;
USE SCHEMA PUBLIC;

CREATE OR REPLACE CORTEX SEARCH SERVICE PATIENT_FEEDBACK_SEARCH
    ON feedback_text
    ATTRIBUTES patient_id, department, rating, survey_date
    WAREHOUSE = COMPUTE_WH
    TARGET_LAG = '1 day'
AS (
    SELECT 
        survey_id,
        patient_id,
        appointment_id,
        department,
        rating,
        feedback_text,
        survey_date
    FROM SATISFACTION_SURVEYS
);
```

---

## Script 3: [03_setup_semantic_views.sql](src/sql/03_setup_semantic_views.sql)

Creates semantic views for Cortex Analyst to enable text-to-SQL queries.

### Structure

Two semantic views (matching existing agent patterns):

1. **PATIENT_BEHAVIOR_ANALYST** - For DATA_ANALYST_AGENT
   - Tables: PATIENTS, APPOINTMENTS, READMISSIONS
   - Focus: Wait times, no-show rates, appointment patterns, readmission analysis

2. **PATIENT_STRATEGIC_ANALYST** - For RESEARCH_AGENT  
   - Tables: PATIENTS, APPOINTMENTS, SATISFACTION_SURVEYS, READMISSIONS
   - Focus: Department performance, patient satisfaction trends, risk stratification

```yaml
# Semantic View YAML structure
name: PATIENT_BEHAVIOR_ANALYST
description: Patient behavior and appointment analytics
tables:
  - name: PATIENTS
    columns: [patient_id, age_group, gender, insurance_type, primary_condition, ...]
  - name: APPOINTMENTS
    columns: [appointment_id, patient_id, department, wait_time_minutes, ...]
  - name: READMISSIONS
    columns: [readmission_id, patient_id, readmission_reason, preventable, ...]
```

---

## Agent Configuration Updates

After creating these scripts, the following resources need to be referenced in the agent configurations:

| Agent | Tool | Resource |
|-------|------|----------|
| CONTENT_AGENT | CUSTOMER_FEEDBACK_SEARCH | `PATIENTS_DB.PUBLIC.PATIENT_FEEDBACK_SEARCH` |
| DATA_ANALYST_AGENT | BUSINESS_INTELLIGENCE_ANALYST | `PATIENTS_DB.PUBLIC.PATIENT_BEHAVIOR_ANALYST` |
| RESEARCH_AGENT | STRATEGIC_MARKET_ANALYST | `PATIENTS_DB.PUBLIC.PATIENT_STRATEGIC_ANALYST` |
| RECOMMENDATION_AGENT | RECOMMENDATION_DATA_ANALYST | `PATIENTS_DB.PUBLIC.PATIENT_BEHAVIOR_ANALYST` |

---

## Files to Create

1. `/Users/ccaudill/src/github/labs/explore/agent_view/src/sql/01_setup_database.sql`
2. `/Users/ccaudill/src/github/labs/explore/agent_view/src/sql/02_setup_cortex_search.sql`
3. `/Users/ccaudill/src/github/labs/explore/agent_view/src/sql/03_setup_semantic_views.sql`
