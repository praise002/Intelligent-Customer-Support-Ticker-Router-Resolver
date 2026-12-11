from langchain_core.tools import tool

# Mock records standing in for a verification-provider sync.
MOCK_KYC_STATUSES = {
    "ada.nnamdi@yahoo.com": {
        "status": "pending_review",
        "last_updated": "2026-03-19T10:15:00Z",
        "notes": "Passport and utility bill received. Waiting for a person to check them.",
    },
    "chidi.okafor@gmail.com": {
        "status": "approved",
        "last_updated": "2026-03-15T08:30:00Z",
        "notes": "Approved automatically.",
    },
    "blessing.trade@gmail.com": {
        "status": "declined",
        "last_updated": "2026-03-10T14:20:00Z",
        "notes": "Identity document could not be verified.",
    },
}


def lookup_kyc_status(email: str) -> dict:
    record = MOCK_KYC_STATUSES.get(email.strip().lower())
    if not record:
        return {"error": f"No verification record found for {email}."}
    return record


@tool
def check_kyc_status(email: str) -> dict:
    """Look up a customer's current identity verification status by their account email."""
    return lookup_kyc_status(email)
