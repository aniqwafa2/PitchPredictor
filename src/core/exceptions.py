class PitchPredictorError(Exception):
    """Base exception for all PitchPredictor errors."""


class ApiError(PitchPredictorError):
    """Error communicating with an external API."""


class ApiRateLimitError(ApiError):
    """Rate limited by external API."""


class ApiNotFoundError(ApiError):
    """Resource not found in external API."""


class ApiConnectionError(ApiError):
    """Network/DNS error connecting to external API."""


class SyncError(PitchPredictorError):
    """Error during data synchronization."""


class PlayerNotFoundError(PitchPredictorError):
    """Player not found in database or external source."""


class SentimentError(PitchPredictorError):
    """Error fetching or analyzing sentiment data."""


class ConfigError(PitchPredictorError):
    """Configuration or environment error."""


class PredictionError(PitchPredictorError):
    """Error during prediction calculation."""


class PortfolioError(PitchPredictorError):
    """Portfolio management error."""


class DatabaseError(PitchPredictorError):
    """Database operation error."""
