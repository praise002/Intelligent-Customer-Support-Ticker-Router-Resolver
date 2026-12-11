from enum import Enum


class Priority(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class IssueType(str, Enum):
    account_verification = "account_verification"
    cards = "cards"
    transfers = "transfers"
    integrations = "integrations"
    fees = "fees"
    account_access = "account_access"
    technical = "technical"
    general = "general"


class Status(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    blocked = "blocked"


class Route(str, Enum):
    reply = "reply"
    review = "review"
    handoff = "handoff"
    blocked = "blocked"


class RoutingReason(str, Enum):
    weak_match = "weak_match"
    contradicts_kb = "contradicts_kb"
    no_match = "no_match"
    fabrication = "fabrication"
    policy_violation = "policy_violation"
    human_requested = "human_requested"
    ai_unavailable = "ai_unavailable"


class MatchStrength(str, Enum):
    strong = "strong"
    weak = "weak"
    none = "none"


class Verdict(str, Enum):
    clean = "clean"
    contradicts_kb = "contradicts_kb"
    fabricated = "fabricated"
    restricted_topic = "restricted_topic"


PRIORITY_QUEUE_WEIGHT = {Priority.high: 10, Priority.medium: 5, Priority.low: 1}
