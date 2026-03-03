"""Configuration for AI Leave Approval Assistant."""
import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "orangehrm-ai-leave-assistant-secret")
    # OrangeHRM API - set via env or .env
    ORANGEHRM_BASE_URL = os.environ.get("ORANGEHRM_BASE_URL", "https://rainforest-temp14-kord.orangehrm.com/")
    ORANGEHRM_API_PATH = "/api/leave/requests"
    ORANGEHRM_ACCESS_TOKEN = os.environ.get("ORANGEHRM_ACCESS_TOKEN", "8c095eb8c6e774bba3dfeee8024bb35baef9e22c")
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max upload
    # Risk thresholds (from spec)
    RISK_LOW_MAX = 30
    RISK_MEDIUM_MAX = 60
    RELEASE_WINDOW_DAYS = 5
    MAX_TEAM_MEMBERS = 5
    MAX_FEATURES_PER_EMPLOYEE = 3
