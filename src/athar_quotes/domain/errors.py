class QuoteVerifierError(Exception):
    """Base class for all library errors."""


class UnsupportedKindError(QuoteVerifierError):
    """No matcher is registered for the requested quotation kind."""


class ReferenceDataError(QuoteVerifierError):
    """Reference data is missing or malformed."""
