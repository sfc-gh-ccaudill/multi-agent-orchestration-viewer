-- ============================================================================
-- 01_setup_database.sql
-- Creates PATIENTS_DB database, tables for healthcare data, and loads CSV data
-- ============================================================================


USE ROLE SECURITYADMIN;
CREATE ROLE cortex_user_role;
GRANT DATABASE ROLE SNOWFLAKE.CORTEX_USER TO ROLE cortex_user_role;
GRANT ROLE cortex_user_role TO USER <user>;

USE ROLE sysadmin;

CREATE WAREHOUSE IF NOT EXISTS COMPUTE_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE;


-- Create database and schema
CREATE DATABASE IF NOT EXISTS PATIENTS_DB;
CREATE SCHEMA IF NOT EXISTS PUBLIC;

GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE cortex_user_role;
GRANT OPERATE ON WAREHOUSE COMPUTE_WH TO ROLE cortex_user_role;
GRANT OWNERSHIP ON SCHEMA PATIENTS_DB.PUBLIC TO ROLE cortex_user_role;
GRANT OWNERSHIP ON DATABASE PATIENTS_DB TO ROLE cortex_user_role;

USE ROLE cortex_user_role;
USE DATABASE PATIENTS_DB;
USE SCHEMA PUBLIC;

-- ============================================================================
-- FILE FORMAT AND STAGE FOR DATA LOADING
-- ============================================================================

CREATE OR REPLACE FILE FORMAT csv_format
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NULL');

CREATE OR REPLACE STAGE patient_data_stage
    FILE_FORMAT = csv_format;

-- ============================================================================
-- PATIENTS TABLE
-- Base table containing patient demographics and risk information
-- ============================================================================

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

-- ============================================================================
-- APPOINTMENTS TABLE
-- Records of patient appointments with wait times and outcomes
-- ============================================================================

CREATE OR REPLACE TABLE APPOINTMENTS (
    appointment_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20),
    department VARCHAR(50),
    provider_id VARCHAR(20),
    scheduled_date DATE,
    appointment_type VARCHAR(30),
    wait_time_minutes INTEGER,
    duration_minutes INTEGER,
    no_show BOOLEAN,
    status VARCHAR(20)
);

-- ============================================================================
-- SATISFACTION_SURVEYS TABLE
-- Patient feedback with searchable text for sentiment analysis
-- ============================================================================

CREATE OR REPLACE TABLE SATISFACTION_SURVEYS (
    survey_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20),
    appointment_id VARCHAR(20),
    department VARCHAR(50),
    rating INTEGER,
    feedback_text VARCHAR(2000),
    survey_date DATE
);

-- ============================================================================
-- READMISSIONS TABLE
-- Hospital readmission events with preventability analysis
-- ============================================================================

CREATE OR REPLACE TABLE READMISSIONS (
    readmission_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20),
    original_discharge_date DATE,
    readmission_date DATE,
    days_since_discharge INTEGER,
    readmission_reason VARCHAR(100),
    department VARCHAR(50),
    severity VARCHAR(20),
    preventable VARCHAR(10)
);

-- ============================================================================
-- DATA LOADING INSTRUCTIONS
-- ============================================================================
-- 
-- Option 1: Upload CSV files to stage and run COPY commands
-- 
-- Step 1: Upload files to the stage (run from SnowSQL or Snowsight):
--   PUT file:///path/to/data/patients.csv @patient_data_stage AUTO_COMPRESS=FALSE;
--   PUT file:///path/to/data/appointments.csv @patient_data_stage AUTO_COMPRESS=FALSE;
--   PUT file:///path/to/data/satisfaction_surveys.csv @patient_data_stage AUTO_COMPRESS=FALSE;
--   PUT file:///path/to/data/readmissions.csv @patient_data_stage AUTO_COMPRESS=FALSE;
--
-- Step 2: Load data from stage:
COPY INTO PATIENTS FROM @patient_data_stage/patients.csv FILE_FORMAT = csv_format ON_ERROR = 'CONTINUE';
COPY INTO APPOINTMENTS FROM @patient_data_stage/appointments.csv FILE_FORMAT = csv_format ON_ERROR = 'CONTINUE';
COPY INTO SATISFACTION_SURVEYS FROM @patient_data_stage/satisfaction_surveys.csv FILE_FORMAT = csv_format ON_ERROR = 'CONTINUE';
COPY INTO READMISSIONS FROM @patient_data_stage/readmissions.csv FILE_FORMAT = csv_format ON_ERROR = 'CONTINUE';

-- ============================================================================
-- VERIFY DATA LOADED
-- ============================================================================

SELECT 'PATIENTS' AS table_name, COUNT(*) AS row_count FROM PATIENTS
UNION ALL
SELECT 'APPOINTMENTS', COUNT(*) FROM APPOINTMENTS
UNION ALL
SELECT 'SATISFACTION_SURVEYS', COUNT(*) FROM SATISFACTION_SURVEYS
UNION ALL
SELECT 'READMISSIONS', COUNT(*) FROM READMISSIONS;

-- Sample data check
SELECT * FROM PATIENTS LIMIT 5;
SELECT * FROM APPOINTMENTS LIMIT 5;
SELECT * FROM SATISFACTION_SURVEYS LIMIT 5;
SELECT * FROM READMISSIONS LIMIT 5;
