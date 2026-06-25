import hashlib
import hmac

from app.config import get_settings


def pseudonymize_identity(raw_identity: str | None) -> str | None:
    """Return deterministic HMAC pseudonym for a workplace identity.

    The raw employee identifier is never persisted. HR can map identities outside this service
    only when intervention is justified and compliant with company policy.
    """

    if raw_identity is None:
        return None
    settings = get_settings()
    return hmac.new(
        settings.hash_salt.encode("utf-8"), raw_identity.encode("utf-8"), hashlib.sha256
    ).hexdigest()
