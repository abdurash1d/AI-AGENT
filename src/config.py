"""Configuration settings for the AI Browser Agent."""
from pathlib import Path
from typing import Optional, Dict, Any
try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings."""
    
    # Application
    APP_NAME: str = "AI Browser Agent"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    
    # Model Configuration
    MODEL_NAME: str = "mistralai/Mistral-7B-Instruct-v0.1"
    MODEL_TEMPERATURE: float = 0.7
    MODEL_MAX_TOKENS: int = 1000
    
    # Browser Configuration
    HEADLESS: bool = False
    BROWSER_TYPE: str = "chromium"  # chromium, firefox, webkit
    BROWSER_TIMEOUT: int = 30000  # ms
    
    # Agent Configuration
    MAX_STEPS: int = 50
    REFLECTION_INTERVAL: int = 5
    THINKING_TIMEOUT: int = 30  # seconds
    
    # LLM Configuration
    LLM_PROVIDER: str = "mock"  # mock, openai, anthropic, glm
    
    # OpenAI Configuration
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4"
    
    # Anthropic Configuration
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-3-sonnet-20240229"
    
    # GLM Configuration
    GLM_API_KEY: Optional[str] = None
    GLM_MODEL: str = "glm-4"
    
    # Memory Configuration
    MAX_MEMORY_ITEMS: int = 100
    
    # Tool Configuration
    TOOL_TIMEOUT: int = 30  # seconds
    
    # Safety Configuration
    MAX_CONCURRENT_ACTIONS: int = 3
    RATE_LIMIT: int = 10  # actions per minute
    
    # Paths
    BASE_DIR: Path = Path(__file__).parent.parent
    LOGS_DIR: Path = BASE_DIR / "logs"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "allow"  # Allow extra fields from environment


# Initialize settings
settings = Settings()

# Ensure directories exist
settings.LOGS_DIR.mkdir(exist_ok=True)
