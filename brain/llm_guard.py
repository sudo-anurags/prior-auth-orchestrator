import time
import threading
from logger import logger

class LLMGuard:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(LLMGuard, cls).__new__(cls)
                    cls._instance.agent_lock = threading.Lock()
                    cls._instance.cooldown_seconds = 2 
        return cls._instance

    def execute_with_lock(self, agent_name: str, func, *args, **kwargs):
        """
        Acquires a global primitive lock to ensure only 1 LLM request fires at a time
        across the entire Python process. Applies a mandatory sleep cooldown before releasing.
        """
        logger.info(f"[{agent_name}] Waiting for LLM Token Lock...")
        
        with self.agent_lock:
            logger.info(f"[{agent_name}] Lock Acquired. Executing LLM Call...")
            
            try:
                # Fire the actual generation method
                result = func(*args, **kwargs)
                return result
            finally:
                logger.info(f"[{agent_name}] LLM Call Complete. Enforcing {self.cooldown_seconds}s cooldown to prevent API 429 Error.")
                time.sleep(self.cooldown_seconds)
                logger.info(f"[{agent_name}] Cooldown complete. Releasing Lock.")
