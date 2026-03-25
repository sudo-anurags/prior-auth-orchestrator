import logging
import sys
from config import settings

def setup_logger(name: str) -> logging.Logger:
    """Sets up a structured logger for the given module name."""
    logger = logging.getLogger(name)
    
    # Avoid adding multiple handlers if logger already exists
    if not logger.handlers:
        # We can implement structured JSON logging here or just standard formatted logging
        # For simplicity and rapid feedback, a standard text format is used, but structured fields can be added.
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Set level based on config
        level = getattr(logging, settings.log_level.upper(), logging.INFO)
        logger.setLevel(level)
        
    return logger

# Default logger instance for the brain service
logger = setup_logger("brain")
