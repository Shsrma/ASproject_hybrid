"""Custom exceptions for BlockShareCloud."""


class BlockShareCloudException(Exception):
    """Base exception for BlockShareCloud."""

    pass


class ValidationError(BlockShareCloudException):
    """Raised when input validation fails."""

    pass


class IPFSError(BlockShareCloudException):
    """Raised when IPFS operation fails."""

    pass


class BlockchainError(BlockShareCloudException):
    """Raised when blockchain operation fails."""

    pass


class JavaBridgeError(BlockShareCloudException):
    """Raised when Java microservice communication fails."""

    pass


class FileNotFoundError(BlockShareCloudException):
    """Raised when requested file is not found."""

    pass


class FileStorageError(BlockShareCloudException):
    """Raised when file storage operation fails."""

    pass
