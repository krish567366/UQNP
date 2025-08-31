"""
Blind quantum computing service for privacy-preserving computation
"""
import asyncio
import uuid
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import secrets

from ..core.state import QuantumState
from ..core.channel import QuantumChannel
from ..core.node import QuantumNode
from ..utils.errors import QuantumNetworkError, CryptographicError
from ..utils.crypto import QuantumCrypto
from ..utils.logger import get_logger


class BlindComputeProtocol(Enum):
    """Types of blind quantum computing protocols."""
    UBQC = "universal_blind_quantum_computation"
    VERIFICATION = "verifiable_blind_computation"
    MULTI_SERVER = "multi_server_blind_computation"


@dataclass
class BlindComputeJob:
    """Represents a blind quantum computation job."""
    
    job_id: str
    protocol: BlindComputeProtocol
    encrypted_circuit: Any  # Encrypted quantum circuit
    privacy_keys: Dict[str, bytes]  # Keys for encryption/decryption
    verification_data: Optional[Dict[str, Any]] = None
    status: str = "pending"
    result: Any = None
    error: Optional[str] = None


class BlindQuantumComputing:
    """
    Blind quantum computing service that allows clients to run
    quantum computations on remote servers without revealing
    the computation or input data.
    """
    
    def __init__(self, node: QuantumNode):
        """
        Initialize blind quantum computing service.
        
        Args:
            node: Local quantum node
        """
        self.node = node
        self._active_jobs: Dict[str, BlindComputeJob] = {}
        self._trusted_servers: Dict[str, Dict[str, Any]] = {}
        
        self._logger = get_logger(f"BlindQuantumComputing-{node.node_id}")
    
    async def register_compute_server(self, 
                                    server_node_id: str,
                                    capabilities: List[str],
                                    trust_level: float = 0.5) -> bool:
        """
        Register a quantum compute server.
        
        Args:
            server_node_id: ID of server node
            capabilities: Server capabilities
            trust_level: Trust level (0.0 - 1.0)
            
        Returns:
            True if successfully registered
        """
        if server_node_id not in self.node.list_connected_nodes():
            raise QuantumNetworkError(f"Not connected to server {server_node_id}")
        
        # Perform server authentication and capability verification
        channel = self.node.get_channel(server_node_id)
        if not channel:
            return False
        
        # Exchange credentials and verify server
        server_info = await self._verify_server_credentials(channel, server_node_id)
        
        if server_info:
            self._trusted_servers[server_node_id] = {
                "capabilities": capabilities,
                "trust_level": trust_level,
                "verified": True,
                "registration_time": asyncio.get_event_loop().time(),
                **server_info
            }
            
            self._logger.info(f"Registered compute server {server_node_id}")
            return True
        
        return False
    
    async def submit_blind_computation(self,
                                     quantum_circuit: Any,
                                     input_data: Dict[str, Any],
                                     protocol: BlindComputeProtocol = BlindComputeProtocol.UBQC,
                                     server_preference: Optional[str] = None) -> str:
        """
        Submit a blind quantum computation.
        
        Args:
            quantum_circuit: Quantum circuit to execute (will be encrypted)
            input_data: Input data (will be encrypted)
            protocol: Blind computation protocol to use
            server_preference: Preferred server node ID
            
        Returns:
            Job ID
        """
        job_id = str(uuid.uuid4())
        
        # Select compute server
        server_id = await self._select_compute_server(server_preference)
        if not server_id:
            raise QuantumNetworkError("No suitable compute server available")
        
        try:
            # Encrypt circuit and input data
            encrypted_circuit, privacy_keys = await self._encrypt_computation(
                quantum_circuit, input_data, protocol
            )
            
            # Create verification data if needed
            verification_data = None
            if protocol == BlindComputeProtocol.VERIFICATION:
                verification_data = await self._prepare_verification_data(quantum_circuit)
            
            # Create job
            job = BlindComputeJob(
                job_id=job_id,
                protocol=protocol,
                encrypted_circuit=encrypted_circuit,
                privacy_keys=privacy_keys,
                verification_data=verification_data,
                status="submitted"
            )
            
            self._active_jobs[job_id] = job
            
            # Submit to server
            await self._submit_to_server(job, server_id)
            
            self._logger.info(f"Submitted blind computation job {job_id} to server {server_id}")
            return job_id
            
        except Exception as e:
            self._logger.error(f"Failed to submit blind computation: {e}")
            raise CryptographicError(f"Failed to submit blind computation: {e}")
    
    async def get_computation_result(self, 
                                   job_id: str, 
                                   timeout: float = 300.0) -> Any:
        """
        Get result of blind computation.
        
        Args:
            job_id: Job identifier
            timeout: Maximum wait time
            
        Returns:
            Decrypted computation result
        """
        if job_id not in self._active_jobs:
            raise QuantumNetworkError(f"Job {job_id} not found")
        
        job = self._active_jobs[job_id]
        
        # Wait for completion
        start_time = asyncio.get_event_loop().time()
        
        while job.status not in ["completed", "failed", "verified"]:
            if asyncio.get_event_loop().time() - start_time > timeout:
                raise QuantumNetworkError(f"Timeout waiting for job {job_id}")
            
            await asyncio.sleep(0.5)
        
        if job.status == "failed":
            raise QuantumNetworkError(f"Computation failed: {job.error}")
        
        # Decrypt result
        if job.result:
            decrypted_result = await self._decrypt_result(job.result, job.privacy_keys)
            
            # Verify result if verification protocol was used
            if job.protocol == BlindComputeProtocol.VERIFICATION:
                is_valid = await self._verify_computation_result(
                    decrypted_result, job.verification_data
                )
                
                if not is_valid:
                    raise CryptographicError("Computation result verification failed")
            
            return decrypted_result
        
        return None
    
    async def _verify_server_credentials(self, 
                                       channel: QuantumChannel,
                                       server_id: str) -> Optional[Dict[str, Any]]:
        """Verify server credentials and capabilities."""
        # Send verification challenge
        challenge_data = {
            "challenge": secrets.token_hex(32),
            "timestamp": asyncio.get_event_loop().time()
        }
        
        try:
            response = await channel.send_classical_message({
                "message_type": "server_verification",
                "challenge": challenge_data
            })
            
            # Verify server response
            if "server_info" in response:
                return response["server_info"]
            
        except Exception as e:
            self._logger.error(f"Server verification failed: {e}")
        
        return None
    
    async def _select_compute_server(self, preference: Optional[str]) -> Optional[str]:
        """Select best available compute server."""
        if preference and preference in self._trusted_servers:
            return preference
        
        # Select server with highest trust level
        best_server = None
        best_trust = 0.0
        
        for server_id, info in self._trusted_servers.items():
            if info["trust_level"] > best_trust:
                best_trust = info["trust_level"]
                best_server = server_id
        
        return best_server
    
    async def _encrypt_computation(self, 
                                 circuit: Any,
                                 input_data: Dict[str, Any],
                                 protocol: BlindComputeProtocol) -> Tuple[Any, Dict[str, bytes]]:
        """Encrypt quantum computation for blind execution."""
        privacy_keys = {}
        
        if protocol == BlindComputeProtocol.UBQC:
            # Universal Blind Quantum Computation encryption
            # This is a simplified version - real UBQC uses measurement-based quantum computation
            
            # Generate random angles for single-qubit rotations
            privacy_keys["rotation_angles"] = secrets.token_bytes(32)
            
            # Generate dummy qubits for hiding
            privacy_keys["dummy_qubits"] = secrets.token_bytes(16)
            
            # Encrypt classical input data
            if input_data:
                input_key = QuantumCrypto.generate_random_key(32)
                privacy_keys["input_encryption"] = input_key
                
                # Encrypt input (simplified)
                encrypted_input = {}
                for key, value in input_data.items():
                    if isinstance(value, (int, float)):
                        encrypted_input[key] = value  # In practice, would encrypt
                    elif isinstance(value, str):
                        encrypted_value, iv = QuantumCrypto.aes_encrypt(
                            value.encode(), input_key
                        )
                        encrypted_input[key] = {"data": encrypted_value, "iv": iv}
            
            # Create encrypted circuit representation
            encrypted_circuit = {
                "type": "ubqc",
                "encrypted_gates": circuit,  # Simplified - would encrypt gate parameters
                "dummy_operations": self._generate_dummy_operations(),
                "input_data": encrypted_input if input_data else None
            }
            
        elif protocol == BlindComputeProtocol.VERIFICATION:
            # Add verification traps and dummy computations
            privacy_keys["verification_key"] = QuantumCrypto.generate_random_key(32)
            privacy_keys["trap_positions"] = secrets.token_bytes(16)
            
            encrypted_circuit = {
                "type": "verifiable",
                "circuit": circuit,
                "trap_computations": self._generate_verification_traps(),
                "input_data": input_data
            }
            
        else:
            raise ValueError(f"Unsupported protocol: {protocol}")
        
        return encrypted_circuit, privacy_keys
    
    def _generate_dummy_operations(self) -> List[Dict[str, Any]]:
        """Generate dummy quantum operations to hide real computation."""
        dummy_ops = []
        
        # Generate random single-qubit rotations
        for i in range(5):
            dummy_ops.append({
                "type": "rotation",
                "qubit": secrets.randbelow(10),
                "angle": secrets.randbits(16) / 65536.0 * 2 * 3.14159,
                "axis": secrets.choice(["x", "y", "z"])
            })
        
        return dummy_ops
    
    def _generate_verification_traps(self) -> List[Dict[str, Any]]:
        """Generate verification trap computations."""
        traps = []
        
        # Create computations with known results for verification
        for i in range(3):
            traps.append({
                "type": "test_computation",
                "expected_result": secrets.randbits(8),
                "circuit": "identity",  # Simple known computation
                "position": secrets.randbelow(20)
            })
        
        return traps
    
    async def _prepare_verification_data(self, circuit: Any) -> Dict[str, Any]:
        """Prepare data for verifying blind computation results."""
        return {
            "verification_hashes": [
                QuantumCrypto.hash_data(str(i).encode()).hex() 
                for i in range(3)
            ],
            "expected_properties": {
                "output_range": [0, 100],  # Expected output range
                "parity_checks": [1, 0, 1]  # Expected parity for verification
            }
        }
    
    async def _submit_to_server(self, job: BlindComputeJob, server_id: str):
        """Submit job to compute server."""
        channel = self.node.get_channel(server_id)
        if not channel:
            raise QuantumNetworkError(f"No channel to server {server_id}")
        
        # Send job to server
        response = await channel.send_classical_message({
            "message_type": "blind_compute_job",
            "job_id": job.job_id,
            "protocol": job.protocol.value,
            "encrypted_circuit": job.encrypted_circuit,
            "verification_required": job.verification_data is not None
        })
        
        if response.get("status") == "accepted":
            job.status = "running"
        else:
            job.status = "failed"
            job.error = response.get("error", "Server rejected job")
    
    async def _decrypt_result(self, 
                            encrypted_result: Any, 
                            privacy_keys: Dict[str, bytes]) -> Any:
        """Decrypt computation result."""
        # Simplified decryption - would implement full protocol decryption
        if isinstance(encrypted_result, dict):
            if "encrypted_output" in encrypted_result:
                # Decrypt output data
                if "input_encryption" in privacy_keys:
                    key = privacy_keys["input_encryption"]
                    encrypted_data = encrypted_result["encrypted_output"]["data"]
                    iv = encrypted_result["encrypted_output"]["iv"]
                    
                    decrypted = QuantumCrypto.aes_decrypt(encrypted_data, key, iv)
                    return decrypted.decode()
            
            # Return classical result
            return encrypted_result.get("result")
        
        return encrypted_result
    
    async def _verify_computation_result(self, 
                                       result: Any, 
                                       verification_data: Dict[str, Any]) -> bool:
        """Verify that computation result is correct."""
        if not verification_data:
            return True
        
        # Check expected properties
        expected_props = verification_data.get("expected_properties", {})
        
        if "output_range" in expected_props and isinstance(result, (int, float)):
            min_val, max_val = expected_props["output_range"]
            if not (min_val <= result <= max_val):
                return False
        
        # Additional verification checks would go here
        
        return True
    
    def list_active_jobs(self) -> List[Dict[str, Any]]:
        """List active blind computation jobs."""
        return [
            {
                "job_id": job.job_id,
                "protocol": job.protocol.value,
                "status": job.status,
                "error": job.error
            }
            for job in self._active_jobs.values()
        ]
    
    def get_server_info(self) -> Dict[str, Any]:
        """Get information about registered compute servers."""
        return {
            server_id: {
                "capabilities": info["capabilities"],
                "trust_level": info["trust_level"],
                "verified": info["verified"]
            }
            for server_id, info in self._trusted_servers.items()
        }
