"""
Universal Quantum Network Protocols (UQNP)

A comprehensive library for quantum networking protocols and infrastructure.
"""

__version__ = "0.1.0"
__author__ = "Krishna Bajpai, Vedanshi Gupta"
__email__ = "krishna@krishnabajpai.me, vedanshigupta158@gmail.com"

# Core imports
from .core.node import QuantumNode
from .core.network import QuantumNetwork
from .core.state import QuantumState
from .core.channel import QuantumChannel
from .core.cluster import QuantumCluster

# Protocol imports
from .protocols.qkd import QKDProtocol, BB84Protocol, E91Protocol
from .protocols.routing import QuantumRouting, DijkstraQuantumRouting
from .protocols.transport import QuantumTransport, ReliableQuantumTransport

# Configuration imports
from .config import NodeConfig, NetworkConfig, SecurityConfig

# Application layer imports
from .application.qkd_service import QKDService
from .application.distributed_computing import DistributedQuantumComputing
from .application.blind_computing import BlindQuantumComputing

# Utility imports
from .utils.crypto import QuantumCrypto
from .utils.errors import UQNPError, QuantumNetworkError, ProtocolError
from .utils.logger import get_logger

# Export main classes
__all__ = [
    # Core classes
    "QuantumNode",
    "QuantumNetwork", 
    "QuantumState",
    "QuantumChannel",
    "QuantumCluster",
    
    # Protocols
    "QKDProtocol",
    "BB84Protocol", 
    "E91Protocol",
    "QuantumRouting",
    "DijkstraQuantumRouting",
    "QuantumTransport",
    "ReliableQuantumTransport",
    
    # Configuration
    "NodeConfig",
    "NetworkConfig",
    "SecurityConfig",
    
    # Applications
    "QKDService",
    "DistributedQuantumComputing",
    "BlindQuantumComputing",
    
    # Utils
    "QuantumCrypto",
    "UQNPError",
    "QuantumNetworkError", 
    "ProtocolError",
    "get_logger",
]
