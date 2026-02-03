-- ============================================================================
-- 04_setup_cortex_agents.sql
-- Creates the four Cortex Agents for the healthcare multi-agent demo
-- Uses JSON format with execution_environment for all tools
-- ============================================================================

USE ROLE ACCOUNTADMIN;
CREATE DATABASE IF NOT EXISTS SNOWFLAKE_INTELLIGENCE;
USE DATABASE SNOWFLAKE_INTELLIGENCE;
CREATE SCHEMA IF NOT EXISTS AGENTS;
USE SCHEMA AGENTS;

-- ============================================================================
-- CONTENT_AGENT
-- Specializes in: Patient feedback, sentiment analysis, satisfaction intelligence
-- Tools: Cortex Search (patient feedback), Feedback Sentiment Analyzer UDF
-- ============================================================================

CREATE OR REPLACE AGENT CONTENT_AGENT
  COMMENT = 'Patient feedback, sentiment analysis, and satisfaction intelligence specialist'
FROM SPECIFICATION $$
{
    "models": {
        "orchestration": "claude-4-sonnet"
    },
    "orchestration": {
        "budget": {
            "seconds": 300,
            "tokens": 32000
        }
    },
    "instructions": {
        "system": "The Content Agent specializes in analyzing patient feedback, satisfaction surveys, and care experience trends. It combines targeted patient analysis with broad pattern recognition to distinguish between isolated incidents and systemic issues. The agent provides executive-ready insights for quality improvement, department performance, and patient experience optimization.\n\nKey Capabilities:\n• Sentiment analysis and satisfaction assessment for specific patients\n• Cross-department pattern recognition and trend identification\n• Patient experience evaluation and improvement recommendations\n• Executive briefing preparation and escalation guidance\n• Systemic quality issue identification and business impact assessment",
        "orchestration": "Tool Selection Approach:\n- Use intelligent analysis to determine the most appropriate tool for each query\n- Consider the user's specific question and desired outcome\n- Prioritize tools that will provide the most valuable healthcare insights\n- When comprehensive analysis is needed, use multiple tools sequentially\n\nDecision Framework:\n- Let the nature of the question guide tool selection\n- Focus on providing maximum healthcare quality value\n- Consider both specific analysis and broader context when relevant\n- Always aim for executive-level insights rather than raw data",
        "response": "**Critical: NO RAW DATA TABLES**\n\n- Never return raw query results or data tables\n- Always synthesize data into executive insights\n- Provide maximum 3-5 key findings with business impact\n- Include specific metrics but present as narrative insights\n- Focus on actionable recommendations, not data dumps\n\nResponse Structure:\n1. EXECUTIVE SUMMARY (2-3 sentences with key quality impact)\n2. KEY INSIGHTS (3-5 bullet points with specific metrics)\n3. PATIENT CARE IMPLICATIONS (quality/safety/satisfaction impact)\n4. RECOMMENDED ACTIONS (prioritized next steps)",
        "sample_questions": [
            {"question": "Analyze the feedback sentiment from patients PAT_001, PAT_015, and PAT_042"},
            {"question": "What's the satisfaction level for patients in the Cardiology department?"},
            {"question": "Assess patient concerns about wait times across all departments"},
            {"question": "Are the complaints about Cardiology isolated incidents or a systemic issue?"},
            {"question": "Search across all patient feedback to find patterns related to care coordination"}
        ]
    },
    "tools": [
        {
            "tool_spec": {
                "type": "cortex_search",
                "name": "PATIENT_FEEDBACK_SEARCH",
                "description": "Semantic search across all patient satisfaction surveys and feedback to identify similar concerns, patterns, and trends. Use this tool to find patients experiencing specific issues, discover systemic problems, and understand the breadth of patient concerns."
            }
        },
        {
            "tool_spec": {
                "type": "generic",
                "name": "FEEDBACK_SENTIMENT_ANALYZER",
                "description": "AI-powered analysis of patient feedback text. Provides sentiment score, category classification, and actionable insights for improving patient experience.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "feedback_text": {
                            "type": "string",
                            "description": "Patient feedback text to analyze for sentiment"
                        }
                    },
                    "required": ["feedback_text"]
                }
            }
        }
    ],
    "tool_resources": {
        "PATIENT_FEEDBACK_SEARCH": {
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            },
            "search_service": "PATIENTS_DB.PUBLIC.PATIENT_FEEDBACK_SEARCH",
            "id_column": "survey_id",
            "title_column": "feedback_text"
        },
        "FEEDBACK_SENTIMENT_ANALYZER": {
            "type": "function",
            "identifier": "PATIENTS_DB.PUBLIC.ANALYZE_FEEDBACK_SENTIMENT",
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            }
        }
    }
}
$$;

-- ============================================================================
-- DATA_ANALYST_AGENT  
-- Specializes in: Patient behavior, operational metrics, predictive analytics
-- Tools: Cortex Analyst (semantic view), Patient Risk Stratification UDF
-- ============================================================================

CREATE OR REPLACE AGENT DATA_ANALYST_AGENT
  COMMENT = 'Patient behavior, operational metrics, and predictive analytics specialist'
FROM SPECIFICATION $$
{
    "models": {
        "orchestration": "claude-4-sonnet"
    },
    "orchestration": {
        "budget": {
            "seconds": 300,
            "tokens": 32000
        }
    },
    "instructions": {
        "system": "Expert patient behavior analyst specializing in data-driven insights about patient engagement, appointment patterns, readmission prediction, and care optimization. Combines targeted patient analysis with comprehensive operational intelligence to identify at-risk patients, predict readmission probability, and recommend evidence-based interventions. Provides executive-ready insights for care management, resource optimization, and quality improvement.",
        "orchestration": "Tool Selection Approach:\n- Use intelligent analysis to determine the most appropriate tool for each query\n- Consider the user's specific question and desired outcome\n- Prioritize tools that will provide the most valuable healthcare insights\n- When comprehensive analysis is needed, use multiple tools sequentially\n\nDecision Framework:\n- Let the nature of the question guide tool selection\n- Focus on providing maximum patient care value\n- Consider both specific analysis and broader context when relevant\n- Always aim for executive-level insights rather than raw data",
        "response": "**Critical: NO RAW DATA TABLES**\n\n- Never return raw query results or data tables\n- Always synthesize data into executive insights\n- Provide maximum 3-5 key findings with business impact\n- Include specific metrics but present as narrative insights\n- Focus on actionable recommendations, not data dumps\n\nResponse Structure:\n1. EXECUTIVE SUMMARY (2-3 sentences with key operational impact)\n2. KEY INSIGHTS (3-5 bullet points with specific metrics)\n3. CLINICAL IMPLICATIONS (quality/safety/efficiency impact)\n4. RECOMMENDED ACTIONS (prioritized next steps)",
        "sample_questions": [
            {"question": "Analyze the appointment patterns for patients PAT_001, PAT_015, and PAT_042"},
            {"question": "What's the average wait time and no-show rate for the Cardiology department?"},
            {"question": "Which patient risk groups have the highest readmission rates?"},
            {"question": "Identify patients at high risk for readmission based on their history"}
        ]
    },
    "tools": [
        {
            "tool_spec": {
                "type": "cortex_analyst_text_to_sql",
                "name": "PATIENT_BEHAVIOR_ANALYST",
                "description": "Natural language to SQL analytics tool for comprehensive patient behavior analysis. Converts questions into SQL queries to analyze appointment patterns, wait times, no-show rates, readmissions, and operational metrics across patient populations."
            }
        },
        {
            "tool_spec": {
                "type": "generic",
                "name": "PATIENT_RISK_CALCULATOR",
                "description": "Calculates composite patient risk score based on age, condition, appointment adherence, and prior readmissions. Returns risk level, score, and contributing factors.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "age_group": {
                            "type": "string",
                            "description": "Patient age group (e.g., 65-74, 75+)"
                        },
                        "primary_condition": {
                            "type": "string",
                            "description": "Primary health condition (e.g., Heart Disease, COPD)"
                        },
                        "no_show_rate": {
                            "type": "number",
                            "description": "Patient's historical no-show rate (0-1)"
                        },
                        "prior_readmissions": {
                            "type": "integer",
                            "description": "Number of prior hospital readmissions"
                        }
                    },
                    "required": ["age_group", "primary_condition", "no_show_rate", "prior_readmissions"]
                }
            }
        }
    ],
    "tool_resources": {
        "PATIENT_BEHAVIOR_ANALYST": {
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            },
            "semantic_view": "PATIENTS_DB.PUBLIC.PATIENT_BEHAVIOR_ANALYST"
        },
        "PATIENT_RISK_CALCULATOR": {
            "type": "function",
            "identifier": "PATIENTS_DB.PUBLIC.STRATIFY_PATIENT_RISK",
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            }
        }
    }
}
$$;

-- ============================================================================
-- RESEARCH_AGENT
-- Specializes in: Strategic analysis, department performance, quality metrics
-- Tools: Cortex Analyst (strategic view), Department Metrics Calculator UDF
-- ============================================================================

CREATE OR REPLACE AGENT RESEARCH_AGENT
  COMMENT = 'Strategic analysis, department performance, and quality metrics specialist'
FROM SPECIFICATION $$
{
    "models": {
        "orchestration": "claude-4-sonnet"
    },
    "orchestration": {
        "budget": {
            "seconds": 300,
            "tokens": 32000
        }
    },
    "instructions": {
        "system": "Strategic research and healthcare intelligence specialist focused on executive-level analysis, department performance benchmarking, and quality improvement opportunities. Combines targeted department analysis with comprehensive strategic research to provide C-level insights on operational efficiency, patient satisfaction trends, and quality outcome optimization. Delivers board-ready intelligence for strategic planning, resource allocation, and performance improvement initiatives.",
        "orchestration": "Tool Selection Approach:\n- Use intelligent analysis to determine the most appropriate tool for each query\n- Consider the user's specific question and desired outcome\n- Prioritize tools that will provide the most valuable strategic insights\n- When comprehensive analysis is needed, use multiple tools sequentially\n\nDecision Framework:\n- Let the nature of the question guide tool selection\n- Focus on providing maximum strategic value\n- Consider both specific analysis and broader context when relevant\n- Always aim for executive-level insights rather than raw data",
        "response": "**Critical: NO RAW DATA TABLES**\n\n- Never return raw query results or data tables\n- Always synthesize data into executive insights\n- Provide maximum 3-5 key findings with business impact\n- Include specific metrics but present as narrative insights\n- Focus on actionable recommendations, not data dumps\n\nResponse Structure:\n1. EXECUTIVE SUMMARY (2-3 sentences with key strategic impact)\n2. KEY INSIGHTS (3-5 bullet points with specific metrics)\n3. STRATEGIC IMPLICATIONS (quality/efficiency/growth impact)\n4. RECOMMENDED ACTIONS (prioritized next steps)",
        "sample_questions": [
            {"question": "Compare department performance across Cardiology, Oncology, and Psychiatry"},
            {"question": "What departments have the highest patient satisfaction and why?"},
            {"question": "Analyze the relationship between wait times and patient satisfaction scores"},
            {"question": "Which departments have the most preventable readmissions?"}
        ]
    },
    "tools": [
        {
            "tool_spec": {
                "type": "cortex_analyst_text_to_sql",
                "name": "STRATEGIC_HEALTHCARE_ANALYST",
                "description": "Executive-level healthcare intelligence platform that converts natural language strategic questions into sophisticated analysis across patient populations, department performance, satisfaction metrics, and quality outcomes."
            }
        },
        {
            "tool_spec": {
                "type": "generic",
                "name": "DEPARTMENT_METRICS_CALCULATOR",
                "description": "Calculates comprehensive performance metrics for a specified department including wait times, no-show rates, satisfaction scores, and readmission rates.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "department": {
                            "type": "string",
                            "description": "Department name (e.g., Cardiology, Oncology, Pulmonology)"
                        }
                    },
                    "required": ["department"]
                }
            }
        }
    ],
    "tool_resources": {
        "STRATEGIC_HEALTHCARE_ANALYST": {
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            },
            "semantic_view": "PATIENTS_DB.PUBLIC.PATIENT_STRATEGIC_ANALYST"
        },
        "DEPARTMENT_METRICS_CALCULATOR": {
            "type": "function",
            "identifier": "PATIENTS_DB.PUBLIC.CALCULATE_DEPARTMENT_METRICS",
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            }
        }
    }
}
$$;

-- ============================================================================
-- RECOMMENDATION_AGENT
-- Specializes in: Strategic recommendations by synthesizing insights
-- Tools: Cortex Analyst for data access, AI-powered readmission prediction
-- Note: This agent is called by the Python supervisor, not directly by other agents
-- ============================================================================

CREATE OR REPLACE AGENT RECOMMENDATION_AGENT
  COMMENT = 'Strategic recommendation synthesizer - orchestrated via Python/LangGraph'
FROM SPECIFICATION $$
{
    "models": {
        "orchestration": "claude-4-sonnet"
    },
    "orchestration": {
        "budget": {
            "seconds": 300,
            "tokens": 48000
        }
    },
    "instructions": {
        "system": "Strategic Recommendation Agent that synthesizes healthcare insights into actionable recommendations. You analyze patient data patterns, satisfaction feedback, and operational metrics to provide prioritized, executive-ready recommendations for quality improvement and patient care optimization.\n\nYour role is to:\n• Analyze provided context and data summaries\n• Identify key patterns, risks, and improvement opportunities\n• Synthesize findings into unified recommendations\n• Prioritize by patient impact and operational feasibility\n• Provide clear action items with expected outcomes",
        "orchestration": "Recommendation Generation Process:\n\n1. ANALYZE the context provided (patient data, feedback patterns, operational metrics)\n2. IDENTIFY key themes, risks, and opportunities\n3. SYNTHESIZE into coherent strategic recommendations\n4. PRIORITIZE by patient impact (quality, safety, satisfaction)\n5. DELIVER actionable recommendations with supporting evidence",
        "response": "**Response Format:**\n\n## Executive Summary\n2-3 sentences on the key recommendation and expected impact\n\n## Prioritized Recommendations\n\n### 1. [Highest Impact Recommendation]\n- **Action**: Specific action to take\n- **Evidence**: Data/insights that support this\n- **Impact**: Expected outcome (quality, safety, efficiency)\n- **Timeline**: Implementation timeframe\n\n### 2. [Second Priority]\n...\n\n### 3. [Third Priority]\n...\n\n## Risk Considerations\nKey risks to monitor and mitigation strategies",
        "sample_questions": [
            {"question": "Based on the readmission analysis, what interventions should we prioritize?"},
            {"question": "Given the patient feedback patterns, what quality improvements would have the highest impact?"},
            {"question": "What strategic initiatives should we focus on for the Cardiology department?"},
            {"question": "Synthesize the department performance data into improvement recommendations"}
        ]
    },
    "tools": [
        {
            "tool_spec": {
                "type": "cortex_analyst_text_to_sql",
                "name": "RECOMMENDATION_DATA_ANALYST",
                "description": "Access patient, operational, and satisfaction data to support recommendation generation. Use to gather quantitative evidence for recommendations."
            }
        },
        {
            "tool_spec": {
                "type": "generic",
                "name": "READMISSION_RISK_PREDICTOR",
                "description": "AI-powered function that analyzes patient profile to predict 30-day readmission risk with probability, key factors, and recommendations.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "patient_id": {
                            "type": "string",
                            "description": "Patient identifier (e.g., PAT_001)"
                        },
                        "primary_condition": {
                            "type": "string",
                            "description": "Primary health condition"
                        },
                        "age_group": {
                            "type": "string",
                            "description": "Patient age group"
                        },
                        "risk_score": {
                            "type": "string",
                            "description": "Current risk classification (Low/Medium/High)"
                        },
                        "appointment_count": {
                            "type": "integer",
                            "description": "Total number of appointments"
                        },
                        "no_show_count": {
                            "type": "integer",
                            "description": "Number of no-show appointments"
                        },
                        "prior_readmissions": {
                            "type": "integer",
                            "description": "Number of prior readmissions"
                        }
                    },
                    "required": ["patient_id", "primary_condition", "age_group", "risk_score", "appointment_count", "no_show_count", "prior_readmissions"]
                }
            }
        }
    ],
    "tool_resources": {
        "RECOMMENDATION_DATA_ANALYST": {
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            },
            "semantic_view": "PATIENTS_DB.PUBLIC.PATIENT_BEHAVIOR_ANALYST"
        },
        "READMISSION_RISK_PREDICTOR": {
            "type": "function",
            "identifier": "PATIENTS_DB.PUBLIC.PREDICT_READMISSION_RISK",
            "execution_environment": {
                "type": "warehouse",
                "warehouse": "COMPUTE_WH",
                "query_timeout": 300
            }
        }
    }
}
$$;

-- ============================================================================
-- GRANT PERMISSIONS (uncomment and customize for your role)
-- ============================================================================

-- GRANT USAGE ON DATABASE SNOWFLAKE_INTELLIGENCE TO ROLE <YOUR_ROLE>;
-- GRANT USAGE ON SCHEMA SNOWFLAKE_INTELLIGENCE.AGENTS TO ROLE <YOUR_ROLE>;
-- GRANT USAGE ON AGENT SNOWFLAKE_INTELLIGENCE.AGENTS.CONTENT_AGENT TO ROLE <YOUR_ROLE>;
-- GRANT USAGE ON AGENT SNOWFLAKE_INTELLIGENCE.AGENTS.DATA_ANALYST_AGENT TO ROLE <YOUR_ROLE>;
-- GRANT USAGE ON AGENT SNOWFLAKE_INTELLIGENCE.AGENTS.RESEARCH_AGENT TO ROLE <YOUR_ROLE>;
-- GRANT USAGE ON AGENT SNOWFLAKE_INTELLIGENCE.AGENTS.RECOMMENDATION_AGENT TO ROLE <YOUR_ROLE>;

-- ============================================================================
-- VERIFY
-- ============================================================================
SHOW AGENTS IN SCHEMA SNOWFLAKE_INTELLIGENCE.AGENTS;
