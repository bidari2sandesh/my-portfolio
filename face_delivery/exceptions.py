class FaceDeliveryError(Exception):
    """Base error for the face delivery module."""


class RecognitionBackendUnavailable(FaceDeliveryError):
    """Raised when OpenCV or the required face models are not configured."""


class FaceNotFoundError(FaceDeliveryError):
    """Raised when no face is found in an uploaded image."""


class MultipleFacesFoundError(FaceDeliveryError):
    """Raised when a single-face input contains multiple faces."""


class InvalidEventAccessError(FaceDeliveryError):
    """Raised when a public event delivery token is invalid or expired."""
