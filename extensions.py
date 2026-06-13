"""
Extensions initialization for RecruitFlow.
"""
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Initialize limiter (will be attached to app later)
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=None,
    storage_uri="memory://",
)

# Initialize SocketIO (will be attached to app later)
import os
from flask_socketio import SocketIO
_sio_origins = os.environ.get('ALLOWED_ORIGINS', 'http://localhost:5000,http://127.0.0.1:5000,http://localhost:4200,http://127.0.0.1:4200').split(',')
socketio = SocketIO(cors_allowed_origins=_sio_origins, async_mode='threading')

# Initialize CSRFProtect (will be attached to app later)
from flask_wtf.csrf import CSRFProtect
csrf = CSRFProtect()