"""
Central configuration for PaySentinel backend.
Controls API usage, demo mode, and rate limiting.
"""
import os
from dotenv import load_dotenv
import time
from collections import deque
from threading import Lock

load_dotenv()

# === API Configuration ===
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # Default to cheaper model

# === Feature Flags ===
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
CHAOS_ENABLED = os.getenv("CHAOS_ENABLED", "true").lower() == "true"

# === Rate Limiting ===
RATE_LIMIT_CALLS = int(os.getenv("RATE_LIMIT_CALLS", "10"))  # Max calls per minute
RATE_LIMIT_WINDOW = 60  # seconds


class RateLimiter:
    """Simple rate limiter to prevent excessive API calls."""
    
    def __init__(self, max_calls: int = RATE_LIMIT_CALLS, window_seconds: int = RATE_LIMIT_WINDOW):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.calls = deque()
        self._lock = Lock()
    
    def can_call(self) -> bool:
        """Check if we can make an API call without exceeding rate limit."""
        with self._lock:
            now = time.time()
            # Remove old calls outside the window
            while self.calls and self.calls[0] < now - self.window_seconds:
                self.calls.popleft()
            
            return len(self.calls) < self.max_calls
    
    def record_call(self):
        """Record that an API call was made."""
        with self._lock:
            self.calls.append(time.time())
    
    def get_remaining(self) -> int:
        """Get remaining calls in current window."""
        with self._lock:
            now = time.time()
            while self.calls and self.calls[0] < now - self.window_seconds:
                self.calls.popleft()
            return self.max_calls - len(self.calls)


# Global rate limiter instance
rate_limiter = RateLimiter()


def log_config():
    """Log current configuration (call on startup)."""
    print("=" * 50)
    print("PaySentinel Configuration")
    print("=" * 50)
    print(f"  DEMO_MODE:       {DEMO_MODE}")
    print(f"  CHAOS_ENABLED:   {CHAOS_ENABLED}")
    print(f"  OPENAI_MODEL:    {OPENAI_MODEL}")
    print(f"  RATE_LIMIT:      {RATE_LIMIT_CALLS} calls/{RATE_LIMIT_WINDOW}s")
    print(f"  API Key Present: {bool(OPENAI_API_KEY and OPENAI_API_KEY.startswith('sk-'))}")
    print("=" * 50)
