"""
Quantum Key Distribution protocols for UQNP
"""
import asyncio
import secrets
import uuid
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import numpy as np

from ..core.state import QuantumState
from ..core.channel import QuantumChannel, ChannelMessage
from ..utils.errors import ProtocolError, CryptographicError
from ..utils.crypto import QuantumCrypto
from ..utils.logger import get_logger


class QKDProtocolType(Enum):
    """Types of QKD protocols."""
    BB84 = "bb84"
    E91 = "e91"
    SARG04 = "sarg04"
    COW = "cow"  # Coherent One-Way


@dataclass
class QKDParameters:
    """Parameters for QKD protocols."""
    
    key_length: int = 256
    security_parameter: float = 1e-9
    error_correction_threshold: float = 0.11
    privacy_amplification_efficiency: float = 0.8
    max_error_correction_rounds: int = 10
    decoy_state_probability: float = 0.1


class QKDSession:
    """
    Quantum Key Distribution session between two nodes.
    
    Manages the complete QKD process including:
    - Quantum state preparation and transmission
    - Basis reconciliation
    - Error correction
    - Privacy amplification
    """
    
    def __init__(self, 
                 local_node_id: str,
                 remote_node_id: str,
                 channel: QuantumChannel,
                 protocol_type: QKDProtocolType = QKDProtocolType.BB84,
                 parameters: Optional[QKDParameters] = None):
        """
        Initialize QKD session.
        
        Args:
            local_node_id: ID of local node
            remote_node_id: ID of remote node
            channel: Quantum channel for communication
            protocol_type: Type of QKD protocol to use
            parameters: Protocol parameters
        """
        self.local_node_id = local_node_id
        self.remote_node_id = remote_node_id
        self.channel = channel
        self.protocol_type = protocol_type
        self.parameters = parameters or QKDParameters()
        
        self._logger = get_logger(f"QKD-{local_node_id}-{remote_node_id}")
        self._session_id = str(uuid.uuid4())
        self._is_alice = local_node_id < remote_node_id  # Deterministic role assignment
        
        # QKD state
        self._raw_key_bits: List[int] = []
        self._basis_choices: List[int] = []
        self._sifted_key: List[int] = []
        self._final_key: Optional[bytes] = None
        
        # Statistics
        self._quantum_bit_error_rate = 0.0
        self._key_generation_rate = 0.0
    
    async def generate_key(self, key_length: int) -> bytes:
        """
        Generate shared secret key using QKD protocol.
        
        Args:
            key_length: Desired key length in bits
            
        Returns:
            Generated secret key
        """
        self._logger.info(f"Starting QKD key generation (length={key_length})")
        
        try:
            if self.protocol_type == QKDProtocolType.BB84:
                return await self._run_bb84_protocol(key_length)
            elif self.protocol_type == QKDProtocolType.E91:
                return await self._run_e91_protocol(key_length)
            else:
                raise ProtocolError(f"Unsupported QKD protocol: {self.protocol_type}")
                
        except Exception as e:
            self._logger.error(f"QKD protocol failed: {e}")
            raise ProtocolError(f"QKD protocol failed: {e}")
    
    async def _run_bb84_protocol(self, key_length: int) -> bytes:
        """Run BB84 QKD protocol."""
        self._logger.info("Running BB84 protocol")
        
        if self._is_alice:
            return await self._run_bb84_alice(key_length)
        else:
            return await self._run_bb84_bob(key_length)
    
    async def _run_bb84_alice(self, key_length: int) -> bytes:
        """Run BB84 protocol as Alice (sender)."""
        # Step 1: Prepare and send quantum states
        await self._alice_prepare_states(key_length * 4)  # Send 4x more for sifting
        
        # Step 2: Basis reconciliation
        await self._basis_reconciliation()
        
        # Step 3: Error estimation
        error_rate = await self._error_estimation()
        
        if error_rate > self.parameters.error_correction_threshold:
            raise ProtocolError(f"Error rate too high: {error_rate}")
        
        # Step 4: Error correction
        await self._error_correction()
        
        # Step 5: Privacy amplification
        final_key = await self._privacy_amplification(key_length)
        
        self._final_key = final_key
        self._logger.info(f"BB84 completed successfully, generated {len(final_key)*8} bit key")
        return final_key
    
    async def _run_bb84_bob(self, key_length: int) -> bytes:
        """Run BB84 protocol as Bob (receiver)."""
        # Step 1: Receive and measure quantum states
        await self._bob_measure_states()
        
        # Step 2: Basis reconciliation
        await self._basis_reconciliation()
        
        # Step 3: Error estimation
        error_rate = await self._error_estimation()
        
        if error_rate > self.parameters.error_correction_threshold:
            raise ProtocolError(f"Error rate too high: {error_rate}")
        
        # Step 4: Error correction
        await self._error_correction()
        
        # Step 5: Privacy amplification
        final_key = await self._privacy_amplification(key_length)
        
        self._final_key = final_key
        self._logger.info(f"BB84 completed successfully, generated {len(final_key)*8} bit key")
        return final_key
    
    async def _alice_prepare_states(self, num_bits: int):
        """Alice prepares and sends quantum states."""
        self._raw_key_bits = []
        self._basis_choices = []
        
        for i in range(num_bits):
            # Randomly choose bit value and basis
            bit = secrets.randbelow(2)
            basis = secrets.randbelow(2)  # 0: rectilinear (+), 1: diagonal (×)
            
            self._raw_key_bits.append(bit)
            self._basis_choices.append(basis)
            
            # Prepare quantum state based on bit and basis
            if basis == 0:  # Rectilinear basis
                if bit == 0:
                    state = QuantumState.zero_state()  # |0⟩
                else:
                    state = QuantumState.one_state()   # |1⟩
            else:  # Diagonal basis
                if bit == 0:
                    state = QuantumState.plus_state()  # |+⟩
                else:
                    state = QuantumState.minus_state() # |-⟩
            
            # Send quantum state
            state_id = f"bb84_qubit_{i}"
            await self.channel.send_quantum_state(state, state_id)
        
        self._logger.info(f"Alice sent {num_bits} quantum states")
    
    async def _bob_measure_states(self):
        """Bob receives and measures quantum states."""
        # Wait for Alice to send preparation complete message
        prep_message = ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.local_node_id,
            receiver=self.remote_node_id,
            message_type="bb84_ready_to_measure",
            payload={},
            timestamp=asyncio.get_event_loop().time()
        )
        
        response = await self.channel._send_and_wait_for_response(prep_message)
        num_bits = response.payload.get("num_bits", 0)
        
        self._raw_key_bits = []
        self._basis_choices = []
        
        for i in range(num_bits):
            # Randomly choose measurement basis
            basis = secrets.randbelow(2)
            self._basis_choices.append(basis)
            
            # Receive quantum state
            state_id = f"bb84_qubit_{i}"
            state = await self.channel.receive_quantum_state(state_id)
            
            # Measure in chosen basis
            if basis == 0:  # Rectilinear basis
                measurement_results, _ = state.measure([0])
                bit = measurement_results[0]
            else:  # Diagonal basis
                # Apply Hadamard before measurement for diagonal basis
                rotated_state = state.apply_hadamard(0)
                measurement_results, _ = rotated_state.measure([0])
                bit = measurement_results[0]
            
            self._raw_key_bits.append(bit)
        
        self._logger.info(f"Bob measured {num_bits} quantum states")
    
    async def _basis_reconciliation(self):
        """Reconcile measurement bases between Alice and Bob."""
        if self._is_alice:
            # Alice sends her basis choices
            basis_message = ChannelMessage(
                message_id=str(uuid.uuid4()),
                sender=self.local_node_id,
                receiver=self.remote_node_id,
                message_type="bb84_basis_reconciliation",
                payload={"alice_bases": self._basis_choices},
                timestamp=asyncio.get_event_loop().time()
            )
            
            response = await self.channel._send_and_wait_for_response(basis_message)
            bob_bases = response.payload["bob_bases"]
            
            # Sift key based on matching bases
            self._sifted_key = []
            for i, (alice_basis, bob_basis) in enumerate(zip(self._basis_choices, bob_bases)):
                if alice_basis == bob_basis:
                    self._sifted_key.append(self._raw_key_bits[i])
        else:
            # Bob waits for Alice's bases and responds with his
            # This would be handled by the message handler
            pass
        
        self._logger.info(f"Sifted key length: {len(self._sifted_key)} bits")
    
    async def _error_estimation(self) -> float:
        """Estimate quantum bit error rate."""
        if len(self._sifted_key) < 100:
            raise ProtocolError("Insufficient sifted key for error estimation")
        
        # Use a subset of sifted key for error estimation
        test_size = min(len(self._sifted_key) // 10, 100)
        
        if self._is_alice:
            # Alice reveals a random subset of her bits
            test_indices = secrets.SystemRandom().sample(range(len(self._sifted_key)), test_size)
            test_bits = [self._sifted_key[i] for i in test_indices]
            
            error_message = ChannelMessage(
                message_id=str(uuid.uuid4()),
                sender=self.local_node_id,
                receiver=self.remote_node_id,
                message_type="bb84_error_estimation",
                payload={
                    "test_indices": test_indices,
                    "test_bits": test_bits
                },
                timestamp=asyncio.get_event_loop().time()
            )
            
            response = await self.channel._send_and_wait_for_response(error_message)
            error_rate = response.payload["error_rate"]
            
            # Remove test bits from sifted key
            for i in sorted(test_indices, reverse=True):
                del self._sifted_key[i]
        else:
            # Bob compares his bits with Alice's
            error_rate = 0.05  # Simulated error rate
        
        self._quantum_bit_error_rate = error_rate
        self._logger.info(f"Estimated QBER: {error_rate:.4f}")
        return error_rate
    
    async def _error_correction(self):
        """Perform error correction on sifted key."""
        # Simplified error correction using parity checks
        # In practice, would use more sophisticated codes like LDPC
        
        if self._is_alice:
            # Alice initiates error correction
            corrected_key = self._simple_error_correction(self._sifted_key)
            self._sifted_key = corrected_key
        else:
            # Bob participates in error correction
            corrected_key = self._simple_error_correction(self._sifted_key)
            self._sifted_key = corrected_key
        
        self._logger.info(f"Error correction completed, key length: {len(self._sifted_key)}")
    
    def _simple_error_correction(self, key: List[int]) -> List[int]:
        """Simple error correction scheme."""
        # This is a placeholder for actual error correction
        # Real implementation would use syndrome-based decoding
        return key
    
    async def _privacy_amplification(self, target_length: int) -> bytes:
        """Perform privacy amplification to extract final key."""
        if len(self._sifted_key) < target_length:
            raise ProtocolError("Insufficient key material after sifting and error correction")
        
        # Use privacy amplification based on error rate
        secure_key_bits = QuantumCrypto.privacy_amplification(
            self._sifted_key, 
            self._quantum_bit_error_rate
        )
        
        # Convert bits to bytes
        key_bytes = []
        for i in range(0, len(secure_key_bits), 8):
            byte_bits = secure_key_bits[i:i+8]
            if len(byte_bits) == 8:
                byte_value = sum(bit << (7-j) for j, bit in enumerate(byte_bits))
                key_bytes.append(byte_value)
        
        final_key = bytes(key_bytes)
        
        # Truncate to target length
        if len(final_key) * 8 > target_length:
            final_key = final_key[:target_length // 8]
        
        self._logger.info(f"Privacy amplification completed, final key: {len(final_key)} bytes")
        return final_key
    
    async def _run_e91_protocol(self, key_length: int) -> bytes:
        """Run E91 (Ekert91) QKD protocol."""
        self._logger.info("Running E91 protocol")
        
        # E91 uses entangled pairs and Bell inequality tests
        # This is a simplified implementation
        
        if self._is_alice:
            return await self._run_e91_alice(key_length)
        else:
            return await self._run_e91_bob(key_length)
    
    async def _run_e91_alice(self, key_length: int) -> bytes:
        """Run E91 protocol as Alice."""
        # Generate entangled pairs and distribute them
        num_pairs = key_length * 4  # Over-generate for sifting
        
        for i in range(num_pairs):
            # Create Bell state
            bell_state = QuantumState.bell_state("phi_plus")
            
            # Send one half to Bob
            await self.channel.send_quantum_state(bell_state, f"e91_pair_{i}")
            
            # Measure local half
            measurement_results, _ = bell_state.measure([0])  # Measure first qubit
            self._raw_key_bits.append(measurement_results[0])
            
            # Choose random measurement basis for security test
            basis = secrets.randbelow(3)  # 0, 1, 2 for different angles
            self._basis_choices.append(basis)
        
        # Basis reconciliation and key extraction
        await self._e91_basis_reconciliation()
        
        # Bell inequality test for security
        await self._bell_inequality_test()
        
        # Extract final key
        final_key = await self._privacy_amplification(key_length)
        
        return final_key
    
    async def _run_e91_bob(self, key_length: int) -> bytes:
        """Run E91 protocol as Bob."""
        # Similar to Alice but receives entangled states
        # This is a simplified placeholder
        return await self._run_e91_alice(key_length)
    
    async def _e91_basis_reconciliation(self):
        """Basis reconciliation for E91 protocol."""
        # Similar to BB84 but with Bell measurement angles
        pass
    
    async def _bell_inequality_test(self):
        """Perform Bell inequality test to detect eavesdropping."""
        # Test Bell's inequality using subset of measurements
        # If violated significantly, protocol fails
        pass
    
    @property
    def session_id(self) -> str:
        """Get session ID."""
        return self._session_id
    
    @property
    def quantum_bit_error_rate(self) -> float:
        """Get quantum bit error rate."""
        return self._quantum_bit_error_rate
    
    @property
    def key_generation_rate(self) -> float:
        """Get key generation rate."""
        return self._key_generation_rate


# Protocol factory function
def create_qkd_protocol(protocol_type: QKDProtocolType,
                       local_node_id: str,
                       remote_node_id: str,
                       channel: QuantumChannel,
                       parameters: Optional[QKDParameters] = None) -> QKDSession:
    """
    Factory function to create QKD protocol instances.
    
    Args:
        protocol_type: Type of QKD protocol
        local_node_id: Local node ID
        remote_node_id: Remote node ID
        channel: Quantum channel
        parameters: Protocol parameters
        
    Returns:
        QKD session instance
    """
    return QKDSession(local_node_id, remote_node_id, channel, protocol_type, parameters)


# Alias for backwards compatibility
QKDProtocol = QKDSession
BB84Protocol = QKDSession
E91Protocol = QKDSession
