"""Bearer-token auth for the operator surfaces (/api/* and /cmd/run).

Fail closed, the same standard as the webhook signature checks:
- ADMIN_API_TOKEN unset -> protected endpoints return 503 instead of
  running open.
- Missing or wrong token -> 401.

The token is read from the environment at request time and compared in
constant time. It is never logged and never stored in code.
"""
import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException


def require_admin_token(authorization: Optional[str] = Header(default=None)) -> None:
    token = os.getenv("ADMIN_API_TOKEN", "")
    if not token:
        raise HTTPException(status_code=503, detail="ADMIN_API_TOKEN not configured")
    scheme, _, presented = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not presented or not hmac.compare_digest(presented, token):
        raise HTTPException(status_code=401, detail="Invalid or missing admin token")
