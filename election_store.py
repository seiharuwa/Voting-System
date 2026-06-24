"""
election_store.py
Shared source of truth for candidates and votes.
Both admin_dashboard and user_dashboard import this module and
reference CANDIDATES directly, so any mutation is instantly visible
to every live widget that holds the list reference.
"""

import threading

# ── Candidate list ─────────────────────────────────────────────────────────────
# Each candidate is a plain dict:
#   name, position, party, votes, color, avatar (base64 str or None),
#   campaign_promise (str)
CANDIDATES: list[dict] = [
    {
        "name": "John Smith",
        "position": "President",
        "party": "Democratic Party",
        "votes": 0,
        "color": "#2847B8",
        "avatar": None,
        "campaign_promise": "Working hard to make our community better every day. "
                            "Focused on economic growth, education, and healthcare.",
    },
    {
        "name": "Sarah Johnson",
        "position": "Vice President",
        "party": "Republican Party",
        "votes": 0,
        "color": "#19A64A",
        "avatar": None,
        "campaign_promise": "Committed to transparency, public safety, and a thriving local economy.",
    },
    {
        "name": "Michael Brown",
        "position": "Secretary",
        "party": "Independent",
        "votes": 0,
        "color": "#F45A00",
        "avatar": None,
        "campaign_promise": "Standing for the people, not the party. Clean governance for everyone.",
    },
]

# Colour palette cycled when the admin adds new candidates
_PALETTE = ["#2847B8", "#19A64A", "#F45A00", "#9333EA", "#0891B2", "#B45309",
            "#BE185D", "#047857", "#B91C1C", "#1D4ED8"]

# ── Change listeners ───────────────────────────────────────────────────────────
_listeners: list = []
_lock = threading.Lock()


def add_listener(fn):
    """Register a zero-argument callable that is called after every mutation."""
    with _lock:
        if fn not in _listeners:
            _listeners.append(fn)


def remove_listener(fn):
    """Unregister a previously added listener."""
    with _lock:
        if fn in _listeners:
            _listeners.remove(fn)


def _notify():
    with _lock:
        fns = list(_listeners)
    for fn in fns:
        try:
            fn()
        except Exception:
            pass


# ── Mutations ──────────────────────────────────────────────────────────────────

def add_candidate(name: str, position: str, party: str,
                  avatar=None, campaign_promise: str = "") -> dict:
    """Append a new candidate and notify listeners. Returns the new candidate dict."""
    color = _PALETTE[len(CANDIDATES) % len(_PALETTE)]
    candidate = {
        "name": name,
        "position": position,
        "party": party,
        "votes": 0,
        "color": color,
        "avatar": avatar,
        "campaign_promise": campaign_promise or
            "Working hard to serve the community with integrity and dedication.",
    }
    CANDIDATES.append(candidate)
    _notify()
    return candidate


def delete_candidate(index: int) -> None:
    """Remove the candidate at *index* and notify listeners."""
    if 0 <= index < len(CANDIDATES):
        CANDIDATES.pop(index)
        _notify()


def update_candidate(index: int, **kwargs) -> None:
    """
    Update fields of the candidate at *index*.
    Accepted kwargs: name, position, party, votes, color, avatar, campaign_promise.
    """
    if 0 <= index < len(CANDIDATES):
        for key, value in kwargs.items():
            if key in CANDIDATES[index]:
                CANDIDATES[index][key] = value
        _notify()


def increment_vote(index: int) -> None:
    """Add one vote to the candidate at *index*."""
    if 0 <= index < len(CANDIDATES):
        CANDIDATES[index]["votes"] += 1
        _notify()


def reset_all_votes() -> None:
    """Set every candidate's vote count back to zero."""
    for c in CANDIDATES:
        c["votes"] = 0
    _notify()


# ── Read helpers ───────────────────────────────────────────────────────────────

def total_votes() -> int:
    return sum(c["votes"] for c in CANDIDATES)


def get_candidate(index: int) -> dict | None:
    if 0 <= index < len(CANDIDATES):
        return CANDIDATES[index]
    return None