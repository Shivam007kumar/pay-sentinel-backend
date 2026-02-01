from app import config

# Only import LangChain if not in demo mode
if not config.DEMO_MODE:
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage, SystemMessage
        LANGCHAIN_AVAILABLE = True
    except ImportError:
        LANGCHAIN_AVAILABLE = False
else:
    LANGCHAIN_AVAILABLE = False


class AssistantAgent:
    def __init__(self):
        self.llm = None
        self.system_prompt = """
        You are the 'Sentinel Assistant', an AI embedded in the PaySentinel Payment Operations Center.
        Your job is to answer the user's questions about the payment system's status, recent alerts, and performance.
        
        You will be provided with a 'Context' containing recent logs and metrics.
        
        Guidelines:
        - Be concise and professional, like a military or sci-fi operator.
        - If everything is normal, report all systems nominal.
        - If there were alerts, summarize what happened and what the agents (Watchdog, Analyst, Manager) did.
        - Do not hallucinate events that are not in the context.
        """
        
        if config.DEMO_MODE:
            print("ASSISTANT: Running in DEMO MODE (no API calls)")
            return
            
        if not LANGCHAIN_AVAILABLE:
            print("WARNING: LangChain not available for Assistant")
            return
            
        if config.OPENAI_API_KEY and config.OPENAI_API_KEY.startswith("sk-"):
            from langchain_openai import ChatOpenAI
            self.llm = ChatOpenAI(model=config.OPENAI_MODEL, temperature=0.7)
            print(f"ASSISTANT: Initialized with model {config.OPENAI_MODEL}")
        else:
            print("WARNING: AssistantAgent running in MOCK mode (No OpenAI Key)")

    async def chat(self, user_query: str, system_context: str) -> str:
        # Demo mode - return helpful mock response
        if config.DEMO_MODE:
            return self._mock_response(user_query, system_context)
        
        # Check rate limit
        if not config.rate_limiter.can_call():
            remaining_calls = config.rate_limiter.get_remaining()
            return f"Rate limit reached ({config.RATE_LIMIT_CALLS} calls/min). Remaining: {remaining_calls}. Try again shortly."
        
        if not self.llm:
            return self._mock_response(user_query, system_context)
        
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            config.rate_limiter.record_call()
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(content=f"Context:\n{system_context}\n\nUser Question: {user_query}")
            ]
            response = await self.llm.ainvoke(messages)
            return response.content
        except Exception as e:
            return f"Error contacting Neural Core: {str(e)}"
    
    def _mock_response(self, user_query: str, context: str) -> str:
        """Generate a helpful mock response based on context."""
        query_lower = user_query.lower()
        
        if "status" in query_lower or "how" in query_lower:
            if "alert" in context.lower() or "warning" in context.lower():
                return "⚠️ ALERT: Recent anomalies detected. Watchdog flagged issues, Analyst diagnosed, Manager took corrective action. Check the event log for details."
            else:
                return "✅ All systems nominal. No active alerts. Transaction flow healthy."
        
        if "issue" in query_lower or "problem" in query_lower:
            if context and len(context) > 50:
                return f"Recent activity detected. Review the event log on the left panel for details on agent responses."
            else:
                return "No significant issues detected in the current monitoring window."
        
        return f"[DEMO MODE] Sentinel Assistant is operational. Current context has {len(context)} characters of log data."
