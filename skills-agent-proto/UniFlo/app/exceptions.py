class ToolError(Exception):
    """Raised when a tool encounters an error."""

    def __init__(self, message):
        self.message = message


class UniFloError(Exception):
    """Base exception for all UniFlo errors"""


class TokenLimitExceeded(UniFloError):
    """Exception raised when the token limit is exceeded"""
