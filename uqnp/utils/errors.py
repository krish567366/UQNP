"""
Core utility classes and exceptions for UQNP
"""

class UQNPError(Exception):
    """Base exception for all UQNP errors."""
    pass


class QuantumNetworkError(UQNPError):
    """Exception for quantum network related errors."""
    pass


class ProtocolError(UQNPError):
    """Exception for protocol related errors."""
    pass


class AuthenticationError(UQNPError):
    """Exception for authentication related errors."""
    pass


class CryptographicError(UQNPError):
    """Exception for cryptographic operation errors."""
    pass


class HardwareError(UQNPError):
    """Exception for quantum hardware related errors."""
    pass


class SimulationError(UQNPError):
    """Exception for simulation related errors."""
    pass


class ConfigurationError(UQNPError):
    """Exception for configuration related errors."""
    pass
