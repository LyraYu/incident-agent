"""
A small usage cap for the public demo.

Every investigation and follow-up calls the model, so a public page needs a
limit: a few calls per visitor per hour, and a daily total for everyone.
In-memory and single-process, like the session store; a restart resets it.
Both limits can be changed with environment variables.
"""

import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

PER_IP_PER_HOUR = int(os.environ.get("DEMO_PER_IP_PER_HOUR", "6"))
PER_DAY = int(os.environ.get("DEMO_PER_DAY", "80"))

_lock = threading.Lock()
_by_ip: dict[str, deque] = defaultdict(deque)
_day = {"date": "", "count": 0}


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def take(request: Request) -> str | None:
    """Count one model call. Returns a message if the limit is reached, else None."""
    now = time.time()
    today = time.strftime("%Y-%m-%d", time.gmtime(now))
    ip = _client_ip(request)
    with _lock:
        if _day["date"] != today:
            _day["date"], _day["count"] = today, 0
        if _day["count"] >= PER_DAY:
            return ("The demo has reached today's limit. It resets at midnight UTC. "
                    "The code and the evaluation results are on GitHub.")
        q = _by_ip[ip]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= PER_IP_PER_HOUR:
            wait = int((3600 - (now - q[0])) // 60) + 1
            return f"You have reached the limit for this hour. Please try again in about {wait} minutes."
        q.append(now)
        _day["count"] += 1
    return None


def enforce(request: Request) -> None:
    """Same as take(), for the REST API: answer 429 when the limit is reached."""
    msg = take(request)
    if msg:
        raise HTTPException(status_code=429, detail=msg)
