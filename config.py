import os

# Secret key for JWT token encryption
# In production this should be a long random string stored in environment variables
SECRET_KEY = "your-secret-key-change-this-in-production"

# JWT token settings
ALGORITHM = "HS256"  # The encryption algorithm used for JWT
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # Token expires after 60 minutes

# Database settings
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'attendance.db')}"

# Default admin credentials (created on first launch)
DEFAULT_ADMIN_LOGIN = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"