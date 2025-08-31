"""
Configuration classes for UQNP
"""
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum


class HardwareType(Enum):
    """Supported quantum hardware types."""
    SIMULATOR = "simulator"
    IBM_QUANTUM = "ibm_quantum"
    GOOGLE_QUANTUM = "google_quantum"
    IONQ = "ionq"
    RIGETTI = "rigetti"
    XANADU = "xanadu"


class SecurityLevel(Enum):
    """Security levels for quantum protocols."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    ULTRA_HIGH = "ultra_high"


class NetworkTopology(Enum):
    """Network topology types."""
    MESH = "mesh"
    STAR = "star"
    RING = "ring"
    TREE = "tree"
    CUSTOM = "custom"


@dataclass
class NodeConfig:
    """Configuration for a quantum network node."""
    
    node_id: str
    hardware_type: HardwareType = HardwareType.SIMULATOR
    host: str = "localhost"
    port: int = 8080
    max_qubits: int = 10
    security_level: SecurityLevel = SecurityLevel.HIGH
    
    # Protocol settings
    enable_qkd: bool = True
    enable_entanglement_distribution: bool = True
    enable_error_correction: bool = True
    enable_entanglement_purification: bool = True
    
    # Network settings
    max_connections: int = 100
    connection_timeout: float = 30.0
    heartbeat_interval: float = 10.0
    
    # Hardware-specific settings
    hardware_config: Dict[str, Any] = field(default_factory=dict)
    
    # Authentication
    certificate_path: Optional[str] = None
    private_key_path: Optional[str] = None
    trusted_certificates: List[str] = field(default_factory=list)


@dataclass  
class NetworkConfig:
    """Configuration for quantum network."""
    
    topology: NetworkTopology = NetworkTopology.MESH
    routing_protocol: str = "quantum_dijkstra"
    
    # Entanglement settings
    max_entanglement_hops: int = 10
    fidelity_threshold: float = 0.95
    entanglement_lifetime: float = 1000.0  # microseconds
    
    # Error correction settings
    error_correction_threshold: float = 0.11
    max_error_correction_rounds: int = 10
    
    # QKD settings
    qkd_key_length: int = 256
    qkd_security_parameter: float = 1e-9
    
    # Performance settings
    max_concurrent_protocols: int = 50
    protocol_timeout: float = 60.0
    
    # Monitoring
    enable_monitoring: bool = True
    metrics_collection_interval: float = 5.0


@dataclass
class SecurityConfig:
    """Security configuration for UQNP."""
    
    # Authentication
    require_mutual_auth: bool = True
    auth_timeout: float = 30.0
    
    # Encryption
    classical_encryption_algorithm: str = "AES-256-GCM"
    key_derivation_function: str = "HKDF-SHA256"
    
    # QKD parameters
    bb84_basis_choice_probability: float = 0.5
    decoy_state_probability: float = 0.1
    privacy_amplification_efficiency: float = 0.8
    
    # Post-quantum cryptography
    enable_pqc_hybrid: bool = True
    pqc_algorithm: str = "CRYSTALS-Kyber"
    
    # Security policies
    min_key_length: int = 128
    max_error_rate: float = 0.11
    security_audit_logging: bool = True


@dataclass
class SimulationConfig:
    """Configuration for quantum network simulation."""
    
    # Physical simulation
    enable_noise: bool = True
    gate_error_rate: float = 0.001
    measurement_error_rate: float = 0.01
    decoherence_time: float = 100.0  # microseconds
    
    # Channel simulation  
    channel_loss_probability: float = 0.1
    channel_error_probability: float = 0.05
    propagation_delay: float = 1.0  # milliseconds
    
    # Network simulation
    packet_loss_probability: float = 0.01
    network_jitter: float = 0.1  # milliseconds
    bandwidth_limit: Optional[float] = None  # bits per second
    
    # Performance
    simulation_precision: int = 6  # decimal places
    max_simulation_time: float = 3600.0  # seconds
    enable_parallel_simulation: bool = True
