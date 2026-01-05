"""Configuration module for loading environment variables."""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Application configuration."""
    
    # ============================================================================
    # DEVELOPMENT MODE: Hardcoded credentials for initial testing
    # TODO: Remove these and use environment variables for production
    # ============================================================================
    # To get your API credentials:
    # 1. Log into https://sandbox.authorize.net/
    # 2. Go to Account → Settings → Security Settings → API Credentials & Keys
    # 3. Copy your API Login ID and Transaction Key
    
    # DEVELOPMENT CREDENTIALS (temporary for testing)
    # TODO: Move these to environment variables for production
    # Instructions: Log into https://sandbox.authorize.net/ with your credentials
    # Then go to: Account → Settings → Security Settings → API Credentials & Keys
    DEV_API_LOGIN_ID = "3VvW6r8V"
    DEV_TRANSACTION_KEY = "54Km4YG63h6k3fKN"
    
    # ============================================================================
    
    # Authorize.Net API Credentials
    # Priority: Environment variables > Hardcoded dev credentials
    API_LOGIN_ID = os.getenv("AUTHNET_API_LOGIN_ID") or DEV_API_LOGIN_ID
    TRANSACTION_KEY = os.getenv("AUTHNET_TRANSACTION_KEY") or DEV_TRANSACTION_KEY
    
    # Sandbox mode (default to True for development)
    SANDBOX = os.getenv("AUTHNET_SANDBOX", "True").lower() == "true"
    
    # FastAPI settings
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", 8000))
    
    # Streamlit settings
    STREAMLIT_PORT = int(os.getenv("STREAMLIT_PORT", 8501))
    
    @classmethod
    def validate(cls):
        """Validate that required configuration is present."""
        if not cls.API_LOGIN_ID:
            raise ValueError(
                "AUTHNET_API_LOGIN_ID environment variable or DEV_API_LOGIN_ID is required.\n"
                "Get your API credentials from: https://sandbox.authorize.net/ → Account → Settings → Security Settings → API Credentials & Keys"
            )
        if not cls.TRANSACTION_KEY:
            raise ValueError(
                "AUTHNET_TRANSACTION_KEY environment variable or DEV_TRANSACTION_KEY is required.\n"
                "Get your API credentials from: https://sandbox.authorize.net/ → Account → Settings → Security Settings → API Credentials & Keys"
            )
        
        return True
