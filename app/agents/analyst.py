import os
import json
from typing import Dict, Any, List
from dotenv import load_dotenv

from app import config

# Only import LangChain if not in demo mode
if not config.DEMO_MODE:
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import SystemMessage, HumanMessage
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import JsonOutputParser
        LANGCHAIN_AVAILABLE = True
    except ImportError:
        LANGCHAIN_AVAILABLE = False
else:
    LANGCHAIN_AVAILABLE = False

from pydantic import BaseModel, Field

from app.tools.definitions import AVAILABLE_TOOLS

load_dotenv()

class AnalystInvestigation(BaseModel):
    root_cause: str = Field(description="The identified root cause of the anomaly")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0")
    evidence: List[str] = Field(description="List of evidence supporting the diagnosis")
    recommended_action: str = Field(description="High level recommendation (e.g. 'Route Traffic')")

class AnalystAgent:
    def __init__(self):
        self.tools = AVAILABLE_TOOLS
        self.llm = None
        
        if config.DEMO_MODE:
            print("ANALYST: Running in DEMO MODE (no API calls)")
            return
            
        if not LANGCHAIN_AVAILABLE:
            print("WARNING: LangChain not available, using mock mode")
            return
            
        if config.OPENAI_API_KEY and config.OPENAI_API_KEY.startswith("sk-"):
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import JsonOutputParser
            
            self.llm = ChatOpenAI(model=config.OPENAI_MODEL, temperature=0)
            self._setup_chain()
            print(f"ANALYST: Initialized with model {config.OPENAI_MODEL}")
        else:
            print("WARNING: AnalystAgent running in MOCK mode (No OpenAI Key)")

    def _setup_chain(self):
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import JsonOutputParser
        
        system_prompt = """You are an expert Payment Support Analyst. 
        Your job is to diagnose payment anomalies based on the provided alert and tool outputs.
        
        You have access to these tools (results provided):
        - check_external_status: Checks status pages of banks.
        - query_database: Checks historical error counts.

        Analyze the situation and provide a structured diagnosis.
        """
        
        parser = JsonOutputParser(pydantic_object=AnalystInvestigation)
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "Alert: {alert}\nContext: {context}\n\nProvide diagnosis.\n{format_instructions}")
        ])

        self.chain = prompt | self.llm | parser

    async def investigate(self, alert: str, issuer: str) -> Dict[str, Any]:
        """
        Main entry point. 
        1. Uses tools to gather context.
        2. Calls LLM (or mock) to diagnose.
        """
        print(f"ANALYST: Investigating {alert} on {issuer}...")
        
        # 1. Gather Context (Hardcoded tool usage for now to save latency/complexity)
        context = {}
        
        # Check external status for the issuer
        status_tool = self.tools["check_external_status"]
        status_result = status_tool.execute(issuer)
        context["external_status"] = status_result.data
        
        # Query DB for recent errors (Mock query)
        db_tool = self.tools["query_database"]
        db_result = db_tool.execute(f"SELECT * FROM errors WHERE issuer='{issuer}' AND time > NOW() - INTERVAL '5 min'")
        context["recent_errors"] = db_result.data
        
        # 2. Check if we should use LLM
        if config.DEMO_MODE:
            print("ANALYST: Demo mode - returning mock diagnosis")
            return self._mock_diagnosis(alert, issuer, context)
        
        # 3. Check rate limit
        if not config.rate_limiter.can_call():
            print(f"ANALYST: Rate limit reached ({config.RATE_LIMIT_CALLS}/min), using mock")
            return self._mock_diagnosis(alert, issuer, context)
        
        # 4. Make LLM call if available
        if self.llm:
            try:
                from langchain_core.output_parsers import JsonOutputParser
                config.rate_limiter.record_call()
                result = self.chain.invoke({
                    "alert": alert,
                    "context": str(context),
                    "format_instructions": JsonOutputParser(pydantic_object=AnalystInvestigation).get_format_instructions()
                })
                return result
            except Exception as e:
                print(f"ANALYST ERROR: {e}")
                return self._mock_diagnosis(alert, issuer, context)
        else:
            return self._mock_diagnosis(alert, issuer, context)

    def _mock_diagnosis(self, alert, issuer, context):
        """Fallback if no LLM"""
        is_degraded = context.get("external_status", {}).get("status") == "degraded"
        
        if is_degraded:
            return {
                "root_cause": f"External outage detected at {issuer}",
                "confidence": 0.95,
                "evidence": [f"{issuer} status page reports 'degraded'"],
                "recommended_action": "route_traffic"
            }
        else:
            return {
                "root_cause": "Unknown latency spike",
                "confidence": 0.5,
                "evidence": ["No external incidents reported", "High error count in DB"],
                "recommended_action": "monitor"
            }
