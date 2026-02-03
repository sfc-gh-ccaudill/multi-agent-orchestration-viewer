-- ============================================================================
-- 03_setup_udfs.sql
-- Creates UDFs for healthcare data analysis including AI-powered functions
-- ============================================================================

USE ROLE CORTEX_USER_ROLE;
USE DATABASE PATIENTS_DB;
USE SCHEMA PUBLIC;

-- ============================================================================
-- 1. PREDICT_READMISSION_RISK (AI-Powered)
-- Analyzes patient history to predict readmission likelihood using AI
-- ============================================================================

CREATE OR REPLACE FUNCTION PREDICT_READMISSION_RISK(
    patient_id VARCHAR,
    primary_condition VARCHAR,
    age_group VARCHAR,
    risk_score VARCHAR,
    appointment_count INT,
    no_show_count INT,
    prior_readmissions INT
)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
    SELECT PARSE_JSON(
        REGEXP_REPLACE(
            SNOWFLAKE.CORTEX.COMPLETE(
                'llama3.1-70b',
                CONCAT(
                    'You are a healthcare analytics AI. Analyze this patient profile and predict their 30-day hospital readmission risk. ',
                    'Return ONLY a JSON object with these fields: risk_level (High/Medium/Low), probability (0-100), key_factors (array of strings), recommendation (string). ',
                    'Patient Profile: ',
                    'ID: ', patient_id, ', ',
                    'Primary Condition: ', primary_condition, ', ',
                    'Age Group: ', age_group, ', ',
                    'Current Risk Score: ', risk_score, ', ',
                    'Total Appointments: ', appointment_count::VARCHAR, ', ',
                    'No-Show Count: ', no_show_count::VARCHAR, ', ',
                    'Prior Readmissions: ', prior_readmissions::VARCHAR,
                    '. Respond with JSON only, no explanation, no markdown formatting.'
                )
            ),
            '^```[a-z]*\\n?|\\n?```$', ''
        )
    )
$$;

COMMENT ON FUNCTION PREDICT_READMISSION_RISK(VARCHAR, VARCHAR, VARCHAR, VARCHAR, INT, INT, INT) IS 
'AI-powered function that analyzes patient history to predict 30-day readmission risk';

-- ============================================================================
-- 2. GENERATE_PATIENT_SUMMARY (AI-Powered)
-- Generates a natural language summary of a patient's healthcare journey
-- ============================================================================

CREATE OR REPLACE FUNCTION GENERATE_PATIENT_SUMMARY(
    patient_id_input VARCHAR
)
RETURNS VARCHAR
LANGUAGE SQL
AS
$$
    SELECT SNOWFLAKE.CORTEX.COMPLETE(
        'llama3.1-70b',
        CONCAT(
            'Generate a concise 2-3 sentence clinical summary for this patient. ',
            'Patient Data: ',
            (SELECT CONCAT(
                'ID: ', p.PATIENT_ID, ', ',
                'Age: ', p.AGE_GROUP, ', ',
                'Gender: ', p.GENDER, ', ',
                'Condition: ', p.PRIMARY_CONDITION, ', ',
                'Insurance: ', p.INSURANCE_TYPE, ', ',
                'Risk: ', p.RISK_SCORE, ', ',
                'Appointments: ', (SELECT COUNT(*) FROM APPOINTMENTS a WHERE a.PATIENT_ID = p.PATIENT_ID)::VARCHAR, ', ',
                'No-Shows: ', (SELECT COUNT(*) FROM APPOINTMENTS a WHERE a.PATIENT_ID = p.PATIENT_ID AND a.NO_SHOW = TRUE)::VARCHAR, ', ',
                'Readmissions: ', (SELECT COUNT(*) FROM READMISSIONS r WHERE r.PATIENT_ID = p.PATIENT_ID)::VARCHAR
            )
            FROM PATIENTS p 
            WHERE p.PATIENT_ID = patient_id_input
            LIMIT 1)
        )
    )
$$;

COMMENT ON FUNCTION GENERATE_PATIENT_SUMMARY(VARCHAR) IS 
'AI-powered function that generates a natural language summary of a patient healthcare journey';

-- ============================================================================
-- 3. ANALYZE_FEEDBACK_SENTIMENT (AI-Powered)
-- Analyzes patient feedback text using Cortex SENTIMENT function
-- ============================================================================

CREATE OR REPLACE FUNCTION ANALYZE_FEEDBACK_SENTIMENT(feedback_text VARCHAR)
RETURNS OBJECT
LANGUAGE SQL
AS
$$
    SELECT OBJECT_CONSTRUCT(
        'sentiment_score', SNOWFLAKE.CORTEX.SENTIMENT(feedback_text),
        'category', CASE 
            WHEN SNOWFLAKE.CORTEX.SENTIMENT(feedback_text) >= 0.3 THEN 'Positive'
            WHEN SNOWFLAKE.CORTEX.SENTIMENT(feedback_text) <= -0.3 THEN 'Negative'
            ELSE 'Neutral'
        END,
        'feedback_length', LENGTH(feedback_text)
    )
$$;

COMMENT ON FUNCTION ANALYZE_FEEDBACK_SENTIMENT(VARCHAR) IS 
'Analyzes patient feedback text and returns sentiment score with category classification';

-- ============================================================================
-- 4. CALCULATE_DEPARTMENT_METRICS (Pure SQL)
-- Calculates key performance metrics for a department
-- ============================================================================

CREATE OR REPLACE FUNCTION CALCULATE_DEPARTMENT_METRICS(dept VARCHAR)
RETURNS OBJECT
LANGUAGE SQL
AS
$$
    SELECT OBJECT_CONSTRUCT(
        'department', dept,
        'total_appointments', (
            SELECT COUNT(*) 
            FROM APPOINTMENTS 
            WHERE DEPARTMENT = dept
        ),
        'avg_wait_time_minutes', (
            SELECT ROUND(AVG(WAIT_TIME_MINUTES), 1) 
            FROM APPOINTMENTS 
            WHERE DEPARTMENT = dept
        ),
        'no_show_rate', (
            SELECT ROUND(
                SUM(CASE WHEN NO_SHOW = TRUE THEN 1 ELSE 0 END)::FLOAT / 
                NULLIF(COUNT(*), 0) * 100, 1
            )
            FROM APPOINTMENTS 
            WHERE DEPARTMENT = dept
        ),
        'avg_satisfaction', (
            SELECT ROUND(AVG(RATING), 2) 
            FROM SATISFACTION_SURVEYS 
            WHERE DEPARTMENT = dept
        ),
        'total_readmissions', (
            SELECT COUNT(*) 
            FROM READMISSIONS 
            WHERE DEPARTMENT = dept
        ),
        'preventable_readmission_rate', (
            SELECT ROUND(
                SUM(CASE WHEN PREVENTABLE = 'Yes' THEN 1 ELSE 0 END)::FLOAT / 
                NULLIF(COUNT(*), 0) * 100, 1
            )
            FROM READMISSIONS 
            WHERE DEPARTMENT = dept
        )
    )
$$;

COMMENT ON FUNCTION CALCULATE_DEPARTMENT_METRICS(VARCHAR) IS 
'Calculates comprehensive performance metrics for a specified department';

-- ============================================================================
-- 5. STRATIFY_PATIENT_RISK (Pure SQL)
-- Calculates a composite risk score based on multiple clinical factors
-- ============================================================================

CREATE OR REPLACE FUNCTION STRATIFY_PATIENT_RISK(
    age_group VARCHAR,
    primary_condition VARCHAR,
    no_show_rate FLOAT,
    prior_readmissions INT
)
RETURNS OBJECT
LANGUAGE SQL
AS
$$
    SELECT OBJECT_CONSTRUCT(
        'composite_score', 
            -- Age factor (0-25 points)
            CASE age_group
                WHEN '75+' THEN 25
                WHEN '65-74' THEN 20
                WHEN '55-64' THEN 15
                WHEN '45-54' THEN 10
                WHEN '35-44' THEN 5
                ELSE 0
            END +
            -- Condition factor (0-30 points)
            CASE primary_condition
                WHEN 'Heart Disease' THEN 30
                WHEN 'COPD' THEN 25
                WHEN 'Cancer' THEN 25
                WHEN 'Diabetes' THEN 20
                WHEN 'Arthritis' THEN 10
                WHEN 'Hypertension' THEN 15
                WHEN 'Asthma' THEN 10
                WHEN 'Depression' THEN 10
                WHEN 'Anxiety' THEN 5
                ELSE 5
            END +
            -- No-show factor (0-20 points)
            CASE 
                WHEN no_show_rate >= 0.3 THEN 20
                WHEN no_show_rate >= 0.2 THEN 15
                WHEN no_show_rate >= 0.1 THEN 10
                ELSE 0
            END +
            -- Prior readmissions factor (0-25 points)
            LEAST(prior_readmissions * 10, 25),
        'risk_level', CASE
            WHEN (
                CASE age_group WHEN '75+' THEN 25 WHEN '65-74' THEN 20 WHEN '55-64' THEN 15 WHEN '45-54' THEN 10 WHEN '35-44' THEN 5 ELSE 0 END +
                CASE primary_condition WHEN 'Heart Disease' THEN 30 WHEN 'COPD' THEN 25 WHEN 'Cancer' THEN 25 WHEN 'Diabetes' THEN 20 WHEN 'Arthritis' THEN 10 WHEN 'Hypertension' THEN 15 WHEN 'Asthma' THEN 10 WHEN 'Depression' THEN 10 WHEN 'Anxiety' THEN 5 ELSE 5 END +
                CASE WHEN no_show_rate >= 0.3 THEN 20 WHEN no_show_rate >= 0.2 THEN 15 WHEN no_show_rate >= 0.1 THEN 10 ELSE 0 END +
                LEAST(prior_readmissions * 10, 25)
            ) >= 60 THEN 'High'
            WHEN (
                CASE age_group WHEN '75+' THEN 25 WHEN '65-74' THEN 20 WHEN '55-64' THEN 15 WHEN '45-54' THEN 10 WHEN '35-44' THEN 5 ELSE 0 END +
                CASE primary_condition WHEN 'Heart Disease' THEN 30 WHEN 'COPD' THEN 25 WHEN 'Cancer' THEN 25 WHEN 'Diabetes' THEN 20 WHEN 'Arthritis' THEN 10 WHEN 'Hypertension' THEN 15 WHEN 'Asthma' THEN 10 WHEN 'Depression' THEN 10 WHEN 'Anxiety' THEN 5 ELSE 5 END +
                CASE WHEN no_show_rate >= 0.3 THEN 20 WHEN no_show_rate >= 0.2 THEN 15 WHEN no_show_rate >= 0.1 THEN 10 ELSE 0 END +
                LEAST(prior_readmissions * 10, 25)
            ) >= 35 THEN 'Medium'
            ELSE 'Low'
        END,
        'contributing_factors', ARRAY_CONSTRUCT_COMPACT(
            CASE WHEN age_group IN ('65-74', '75+') THEN 'Advanced age' END,
            CASE WHEN primary_condition IN ('Heart Disease', 'COPD', 'Cancer') THEN 'High-risk condition' END,
            CASE WHEN no_show_rate >= 0.2 THEN 'Poor appointment adherence' END,
            CASE WHEN prior_readmissions >= 1 THEN 'History of readmissions' END
        )
    )
$$;

COMMENT ON FUNCTION STRATIFY_PATIENT_RISK(VARCHAR, VARCHAR, FLOAT, INT) IS 
'Calculates composite risk score (0-100) based on age, condition, adherence, and readmission history';

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

SHOW USER FUNCTIONS IN SCHEMA PATIENTS_DB.PUBLIC;

-- Example usage queries (commented out for reference):
-- SELECT PREDICT_READMISSION_RISK('PAT_001', 'Heart Disease', '65-74', 'High', 12, 2, 1);
-- SELECT GENERATE_PATIENT_SUMMARY('PAT_001');
-- SELECT ANALYZE_FEEDBACK_SENTIMENT('The staff was very caring and the wait time was minimal.');
-- SELECT CALCULATE_DEPARTMENT_METRICS('Cardiology');
-- SELECT STRATIFY_PATIENT_RISK('65-74', 'Heart Disease', 0.25, 2);
