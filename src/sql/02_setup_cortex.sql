-- ============================================================================
-- 02_setup_cortex_search.sql
-- Creates Cortex Search service for semantic search on patient feedback
-- Used by CONTENT_AGENT to search satisfaction survey feedback text
-- ============================================================================
USE ROLE cortex_user_role;
USE DATABASE PATIENTS_DB;
USE SCHEMA PUBLIC;

-- ============================================================================
-- PATIENT_FEEDBACK_SEARCH
-- Cortex Search service for semantic search across patient survey feedback
-- Enables natural language queries like:
--   - "Find complaints about wait times"
--   - "Search for patients frustrated with cardiology"
--   - "What are patients saying about rushed appointments?"
-- ============================================================================

CREATE OR REPLACE CORTEX SEARCH SERVICE PATIENT_FEEDBACK_SEARCH
    ON feedback_text
    ATTRIBUTES patient_id, appointment_id, department, rating, survey_date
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
    WHERE feedback_text IS NOT NULL
);

-- ============================================================================
-- VERIFY SEARCH SERVICE
-- ============================================================================

SHOW CORTEX SEARCH SERVICES IN SCHEMA PATIENTS_DB.PUBLIC;


-- ============================================================================
-- SETUP SEMANTIC VIEWS
-- Creates semantic views for Cortex Analyst text-to-SQL capabilities
-- Used by DATA_ANALYST_AGENT, RESEARCH_AGENT, and RECOMMENDATION_AGENT
-- ============================================================================

-- ============================================================================
-- PATIENT_BEHAVIOR_ANALYST
-- Semantic view for patient behavior, appointments, and operational metrics
-- Used by: DATA_ANALYST_AGENT, RECOMMENDATION_AGENT
-- Focus: Wait times, no-shows, readmissions, department performance
-- ============================================================================

CREATE OR REPLACE SEMANTIC VIEW PATIENT_BEHAVIOR_ANALYST
  TABLES (
    PATIENTS AS PATIENTS_DB.PUBLIC.PATIENTS
      PRIMARY KEY (PATIENT_ID)
      COMMENT = 'Patient demographics, insurance, and risk information',
    APPOINTMENTS AS PATIENTS_DB.PUBLIC.APPOINTMENTS
      PRIMARY KEY (APPOINTMENT_ID)
      COMMENT = 'Appointment records with scheduling and wait time metrics',
    READMISSIONS AS PATIENTS_DB.PUBLIC.READMISSIONS
      PRIMARY KEY (READMISSION_ID)
      COMMENT = 'Hospital readmission events for quality analysis'
  )
  RELATIONSHIPS (
    PATIENT_TO_APPOINTMENTS AS APPOINTMENTS (PATIENT_ID) REFERENCES PATIENTS (PATIENT_ID),
    PATIENT_TO_READMISSIONS AS READMISSIONS (PATIENT_ID) REFERENCES PATIENTS (PATIENT_ID)
  )
  FACTS (
    APPOINTMENTS.WAIT_TIME_MINUTES AS APPOINTMENTS.WAIT_TIME_MINUTES
      WITH SYNONYMS = ('wait time', 'waiting time')
      COMMENT = 'Patient wait time in minutes from scheduled time',
    APPOINTMENTS.DURATION_MINUTES AS APPOINTMENTS.DURATION_MINUTES
      WITH SYNONYMS = ('appointment length', 'visit duration')
      COMMENT = 'Actual appointment duration in minutes',
    READMISSIONS.DAYS_SINCE_DISCHARGE AS READMISSIONS.DAYS_SINCE_DISCHARGE
      COMMENT = 'Number of days between discharge and readmission'
  )
  DIMENSIONS (
    PATIENTS.PATIENT_ID AS PATIENTS.PATIENT_ID
      WITH SYNONYMS = ('patient identifier', 'patient number')
      COMMENT = 'Unique patient identifier (e.g., PAT_001)',
    PATIENTS.AGE_GROUP AS PATIENTS.AGE_GROUP
      WITH SYNONYMS = ('age range', 'age bracket')
      COMMENT = 'Patient age range (18-24, 25-34, 35-44, 45-54, 55-64, 65-74, 75+)',
    PATIENTS.GENDER AS PATIENTS.GENDER
      COMMENT = 'Patient gender (M or F)',
    PATIENTS.INSURANCE_TYPE AS PATIENTS.INSURANCE_TYPE
      WITH SYNONYMS = ('insurance', 'payer', 'coverage')
      COMMENT = 'Type of insurance (Commercial, Medicare, Medicaid)',
    PATIENTS.PRIMARY_CONDITION AS PATIENTS.PRIMARY_CONDITION
      WITH SYNONYMS = ('condition', 'diagnosis', 'disease')
      COMMENT = 'Primary health condition (Diabetes, Heart Disease, COPD, Cancer, etc.)',
    PATIENTS.ENROLLMENT_DATE AS PATIENTS.ENROLLMENT_DATE
      WITH SYNONYMS = ('signup date', 'registration date')
      COMMENT = 'Date patient enrolled in the healthcare system',
    PATIENTS.ZIP_CODE AS PATIENTS.ZIP_CODE
      COMMENT = 'Patient zip code for geographic analysis',
    PATIENTS.RISK_SCORE AS PATIENTS.RISK_SCORE
      WITH SYNONYMS = ('risk level', 'risk category')
      COMMENT = 'Patient risk level (Low, Medium, High)',
    APPOINTMENTS.APPOINTMENT_ID AS APPOINTMENTS.APPOINTMENT_ID
      COMMENT = 'Unique appointment identifier (e.g., APT_0001)',
    APPOINTMENTS.PATIENT_ID AS APPOINTMENTS.PATIENT_ID
      COMMENT = 'Reference to patient',
    APPOINTMENTS.DEPARTMENT AS APPOINTMENTS.DEPARTMENT
      WITH SYNONYMS = ('dept', 'specialty', 'clinic')
      COMMENT = 'Medical department (Cardiology, Pulmonology, Oncology, Psychiatry, etc.)',
    APPOINTMENTS.PROVIDER_ID AS APPOINTMENTS.PROVIDER_ID
      WITH SYNONYMS = ('doctor', 'physician')
      COMMENT = 'Healthcare provider identifier (e.g., DR_101)',
    APPOINTMENTS.SCHEDULED_DATE AS APPOINTMENTS.SCHEDULED_DATE
      WITH SYNONYMS = ('appointment date', 'visit date')
      COMMENT = 'Date of the scheduled appointment',
    APPOINTMENTS.APPOINTMENT_TYPE AS APPOINTMENTS.APPOINTMENT_TYPE
      WITH SYNONYMS = ('visit type', 'appointment category')
      COMMENT = 'Type of appointment (Follow-up, New Patient, Treatment, Emergency, etc.)',
    APPOINTMENTS.NO_SHOW AS APPOINTMENTS.NO_SHOW
      WITH SYNONYMS = ('missed appointment', 'did not show')
      COMMENT = 'Whether patient missed appointment (true/false)',
    APPOINTMENTS.STATUS AS APPOINTMENTS.STATUS
      COMMENT = 'Appointment outcome (Completed, No Show, Cancelled)',
    READMISSIONS.READMISSION_ID AS READMISSIONS.READMISSION_ID
      COMMENT = 'Unique readmission identifier (e.g., READ_001)',
    READMISSIONS.PATIENT_ID AS READMISSIONS.PATIENT_ID
      COMMENT = 'Reference to patient',
    READMISSIONS.ORIGINAL_DISCHARGE_DATE AS READMISSIONS.ORIGINAL_DISCHARGE_DATE
      COMMENT = 'Date of original hospital discharge',
    READMISSIONS.READMISSION_DATE AS READMISSIONS.READMISSION_DATE
      COMMENT = 'Date patient was readmitted',
    READMISSIONS.READMISSION_REASON AS READMISSIONS.READMISSION_REASON
      WITH SYNONYMS = ('reason for readmission', 'cause')
      COMMENT = 'Reason for readmission (Heart Failure Exacerbation, COPD Exacerbation, etc.)',
    READMISSIONS.DEPARTMENT AS READMISSIONS.DEPARTMENT
      COMMENT = 'Department handling the readmission',
    READMISSIONS.SEVERITY AS READMISSIONS.SEVERITY
      COMMENT = 'Severity level (Moderate, Severe)',
    READMISSIONS.PREVENTABLE AS READMISSIONS.PREVENTABLE
      WITH SYNONYMS = ('avoidable', 'could have been prevented')
      COMMENT = 'Whether readmission was preventable (Yes/No)'
  )
  METRICS (
    PATIENTS.TOTAL_PATIENTS AS COUNT(PATIENTS.PATIENT_ID)
      WITH SYNONYMS = ('patient count', 'number of patients')
      COMMENT = 'Total number of patients',
    PATIENTS.HIGH_RISK_PATIENTS AS COUNT(CASE WHEN PATIENTS.RISK_SCORE = 'High' THEN PATIENTS.PATIENT_ID END)
      COMMENT = 'Number of high risk patients',
    APPOINTMENTS.TOTAL_APPOINTMENTS AS COUNT(APPOINTMENTS.APPOINTMENT_ID)
      WITH SYNONYMS = ('appointment count', 'number of visits')
      COMMENT = 'Total number of appointments',
    APPOINTMENTS.AVG_WAIT_TIME AS AVG(APPOINTMENTS.WAIT_TIME_MINUTES)
      WITH SYNONYMS = ('average wait', 'mean wait time')
      COMMENT = 'Average patient wait time in minutes',
    APPOINTMENTS.NO_SHOW_COUNT AS COUNT(CASE WHEN APPOINTMENTS.NO_SHOW = TRUE THEN APPOINTMENTS.APPOINTMENT_ID END)
      WITH SYNONYMS = ('missed appointments')
      COMMENT = 'Number of no-show appointments',
    READMISSIONS.TOTAL_READMISSIONS AS COUNT(READMISSIONS.READMISSION_ID)
      WITH SYNONYMS = ('readmission count')
      COMMENT = 'Total number of readmissions',
    READMISSIONS.PREVENTABLE_READMISSIONS AS COUNT(CASE WHEN READMISSIONS.PREVENTABLE = 'Yes' THEN READMISSIONS.READMISSION_ID END)
      COMMENT = 'Number of preventable readmissions',
    READMISSIONS.AVG_DAYS_TO_READMISSION AS AVG(READMISSIONS.DAYS_SINCE_DISCHARGE)
      COMMENT = 'Average days between discharge and readmission'
  )
  COMMENT = 'Patient behavior analytics for appointment patterns, wait times, no-shows, and readmission analysis';

-- ============================================================================
-- PATIENT_STRATEGIC_ANALYST
-- Semantic view for strategic analysis including satisfaction metrics
-- Used by: RESEARCH_AGENT
-- Focus: Department performance, satisfaction trends, strategic insights
-- ============================================================================

CREATE OR REPLACE SEMANTIC VIEW PATIENT_STRATEGIC_ANALYST
  TABLES (
    PATIENTS AS PATIENTS_DB.PUBLIC.PATIENTS
      PRIMARY KEY (PATIENT_ID)
      COMMENT = 'Patient demographics for strategic segmentation',
    APPOINTMENTS AS PATIENTS_DB.PUBLIC.APPOINTMENTS
      PRIMARY KEY (APPOINTMENT_ID)
      COMMENT = 'Appointment data for volume and efficiency analysis',
    SATISFACTION_SURVEYS AS PATIENTS_DB.PUBLIC.SATISFACTION_SURVEYS
      PRIMARY KEY (SURVEY_ID)
      COMMENT = 'Patient satisfaction scores and feedback',
    READMISSIONS AS PATIENTS_DB.PUBLIC.READMISSIONS
      PRIMARY KEY (READMISSION_ID)
      COMMENT = 'Readmission data for quality outcome analysis'
  )
  RELATIONSHIPS (
    PATIENT_TO_APPOINTMENTS AS APPOINTMENTS (PATIENT_ID) REFERENCES PATIENTS (PATIENT_ID),
    PATIENT_TO_SURVEYS AS SATISFACTION_SURVEYS (PATIENT_ID) REFERENCES PATIENTS (PATIENT_ID),
    PATIENT_TO_READMISSIONS AS READMISSIONS (PATIENT_ID) REFERENCES PATIENTS (PATIENT_ID),
    APPOINTMENT_TO_SURVEY AS SATISFACTION_SURVEYS (APPOINTMENT_ID) REFERENCES APPOINTMENTS (APPOINTMENT_ID)
  )
  FACTS (
    APPOINTMENTS.WAIT_TIME_MINUTES AS APPOINTMENTS.WAIT_TIME_MINUTES
      WITH SYNONYMS = ('wait time', 'waiting time')
      COMMENT = 'Patient wait time for efficiency metrics',
    APPOINTMENTS.DURATION_MINUTES AS APPOINTMENTS.DURATION_MINUTES
      COMMENT = 'Appointment duration in minutes',
    SATISFACTION_SURVEYS.RATING AS SATISFACTION_SURVEYS.RATING
      WITH SYNONYMS = ('satisfaction score', 'patient rating', 'score')
      COMMENT = 'Satisfaction score (1-5, where 5 is best)',
    READMISSIONS.DAYS_SINCE_DISCHARGE AS READMISSIONS.DAYS_SINCE_DISCHARGE
      COMMENT = 'Days between discharge and readmission'
  )
  DIMENSIONS (
    PATIENTS.PATIENT_ID AS PATIENTS.PATIENT_ID
      COMMENT = 'Unique patient identifier',
    PATIENTS.AGE_GROUP AS PATIENTS.AGE_GROUP
      WITH SYNONYMS = ('age range')
      COMMENT = 'Patient age range for demographic analysis',
    PATIENTS.GENDER AS PATIENTS.GENDER
      COMMENT = 'Patient gender',
    PATIENTS.INSURANCE_TYPE AS PATIENTS.INSURANCE_TYPE
      WITH SYNONYMS = ('insurance', 'payer')
      COMMENT = 'Insurance type for payer mix analysis',
    PATIENTS.PRIMARY_CONDITION AS PATIENTS.PRIMARY_CONDITION
      WITH SYNONYMS = ('condition', 'diagnosis')
      COMMENT = 'Primary diagnosis for service line analysis',
    PATIENTS.ENROLLMENT_DATE AS PATIENTS.ENROLLMENT_DATE
      COMMENT = 'Enrollment date for tenure analysis',
    PATIENTS.RISK_SCORE AS PATIENTS.RISK_SCORE
      WITH SYNONYMS = ('risk level')
      COMMENT = 'Risk stratification level',
    APPOINTMENTS.APPOINTMENT_ID AS APPOINTMENTS.APPOINTMENT_ID
      COMMENT = 'Unique appointment identifier',
    APPOINTMENTS.PATIENT_ID AS APPOINTMENTS.PATIENT_ID
      COMMENT = 'Patient reference',
    APPOINTMENTS.DEPARTMENT AS APPOINTMENTS.DEPARTMENT
      WITH SYNONYMS = ('dept', 'specialty')
      COMMENT = 'Department for service line analysis',
    APPOINTMENTS.PROVIDER_ID AS APPOINTMENTS.PROVIDER_ID
      WITH SYNONYMS = ('doctor', 'physician')
      COMMENT = 'Provider for workload analysis',
    APPOINTMENTS.SCHEDULED_DATE AS APPOINTMENTS.SCHEDULED_DATE
      WITH SYNONYMS = ('appointment date')
      COMMENT = 'Appointment date for trend analysis',
    APPOINTMENTS.APPOINTMENT_TYPE AS APPOINTMENTS.APPOINTMENT_TYPE
      WITH SYNONYMS = ('visit type')
      COMMENT = 'Visit type categorization',
    APPOINTMENTS.NO_SHOW AS APPOINTMENTS.NO_SHOW
      COMMENT = 'No-show indicator',
    APPOINTMENTS.STATUS AS APPOINTMENTS.STATUS
      COMMENT = 'Completion status',
    SATISFACTION_SURVEYS.SURVEY_ID AS SATISFACTION_SURVEYS.SURVEY_ID
      COMMENT = 'Unique survey identifier',
    SATISFACTION_SURVEYS.PATIENT_ID AS SATISFACTION_SURVEYS.PATIENT_ID
      COMMENT = 'Patient reference',
    SATISFACTION_SURVEYS.APPOINTMENT_ID AS SATISFACTION_SURVEYS.APPOINTMENT_ID
      COMMENT = 'Related appointment',
    SATISFACTION_SURVEYS.DEPARTMENT AS SATISFACTION_SURVEYS.DEPARTMENT
      COMMENT = 'Department being rated',
    SATISFACTION_SURVEYS.FEEDBACK_TEXT AS SATISFACTION_SURVEYS.FEEDBACK_TEXT
      WITH SYNONYMS = ('feedback', 'comments', 'patient feedback')
      COMMENT = 'Written patient feedback',
    SATISFACTION_SURVEYS.SURVEY_DATE AS SATISFACTION_SURVEYS.SURVEY_DATE
      COMMENT = 'Date survey was submitted',
    READMISSIONS.READMISSION_ID AS READMISSIONS.READMISSION_ID
      COMMENT = 'Unique readmission identifier',
    READMISSIONS.PATIENT_ID AS READMISSIONS.PATIENT_ID
      COMMENT = 'Patient reference',
    READMISSIONS.READMISSION_DATE AS READMISSIONS.READMISSION_DATE
      COMMENT = 'Date of readmission',
    READMISSIONS.READMISSION_REASON AS READMISSIONS.READMISSION_REASON
      WITH SYNONYMS = ('reason')
      COMMENT = 'Clinical reason for readmission',
    READMISSIONS.DEPARTMENT AS READMISSIONS.DEPARTMENT
      COMMENT = 'Department handling readmission',
    READMISSIONS.SEVERITY AS READMISSIONS.SEVERITY
      COMMENT = 'Severity classification',
    READMISSIONS.PREVENTABLE AS READMISSIONS.PREVENTABLE
      WITH SYNONYMS = ('avoidable')
      COMMENT = 'Preventability flag'
  )
  METRICS (
    PATIENTS.TOTAL_PATIENTS AS COUNT(PATIENTS.PATIENT_ID)
      WITH SYNONYMS = ('patient count')
      COMMENT = 'Total number of patients',
    APPOINTMENTS.TOTAL_APPOINTMENTS AS COUNT(APPOINTMENTS.APPOINTMENT_ID)
      WITH SYNONYMS = ('visit count')
      COMMENT = 'Total number of appointments',
    APPOINTMENTS.AVG_WAIT_TIME AS AVG(APPOINTMENTS.WAIT_TIME_MINUTES)
      WITH SYNONYMS = ('average wait')
      COMMENT = 'Average wait time in minutes',
    SATISFACTION_SURVEYS.AVG_SATISFACTION AS AVG(SATISFACTION_SURVEYS.RATING)
      WITH SYNONYMS = ('average rating', 'mean satisfaction')
      COMMENT = 'Average patient satisfaction score',
    SATISFACTION_SURVEYS.TOTAL_SURVEYS AS COUNT(SATISFACTION_SURVEYS.SURVEY_ID)
      WITH SYNONYMS = ('survey count')
      COMMENT = 'Total number of surveys',
    SATISFACTION_SURVEYS.LOW_SATISFACTION_COUNT AS COUNT(CASE WHEN SATISFACTION_SURVEYS.RATING <= 2 THEN SATISFACTION_SURVEYS.SURVEY_ID END)
      WITH SYNONYMS = ('unhappy patients', 'low ratings')
      COMMENT = 'Number of surveys with low satisfaction (1-2)',
    READMISSIONS.TOTAL_READMISSIONS AS COUNT(READMISSIONS.READMISSION_ID)
      WITH SYNONYMS = ('readmission count')
      COMMENT = 'Total number of readmissions',
    READMISSIONS.PREVENTABLE_READMISSIONS AS COUNT(CASE WHEN READMISSIONS.PREVENTABLE = 'Yes' THEN READMISSIONS.READMISSION_ID END)
      COMMENT = 'Number of preventable readmissions'
  )
  COMMENT = 'Strategic analytics for patient satisfaction, department performance, and quality metrics';

-- ============================================================================
-- VERIFY SEMANTIC VIEWS
-- ============================================================================

SHOW SEMANTIC VIEWS IN SCHEMA PATIENTS_DB.PUBLIC;
