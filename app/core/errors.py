class ModelUnavailableError(Exception):
    """A model could not be loaded or contacted. Never include source text."""


class ModelTimeoutError(ModelUnavailableError):
    """The local generation service took too long to respond."""


class ModelProtocolError(ModelUnavailableError):
    """The generation service returned an invalid or incomplete response."""
