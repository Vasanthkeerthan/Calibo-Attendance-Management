import os
import secrets

os.environ.update(APP_ENV="test", DATABASE_URL="sqlite://", JWT_SECRET_KEY=secrets.token_hex(32),
                  ACCESS_TOKEN_EXPIRE_MINUTES="60", CORS_ORIGINS="")

import pytest


@pytest.fixture(autouse=True)
def clear_limits():
    from app.routers.auth import _attempts
    _attempts.clear()
