"""
Quantum state representation and manipulation for UQNP
"""
import numpy as np
from typing import List, Tuple, Optional, Union, Dict, Any
import secrets
import math
from ..utils.errors import QuantumNetworkError


class QuantumState:
    """
    Representation of a quantum state for network protocols.
    
    This class provides a high-level interface for quantum states
    used in quantum networking, including qubits, entangled states,
    and measurement operations.
    """
    
    def __init__(self, 
                 amplitudes: Optional[np.ndarray] = None, 
                 num_qubits: Optional[int] = None):
        """
        Initialize a quantum state.
        
        Args:
            amplitudes: State vector amplitudes
            num_qubits: Number of qubits (if amplitudes not provided)
        """
        if amplitudes is not None:
            self._amplitudes = np.array(amplitudes, dtype=complex)
            self._num_qubits = int(math.log2(len(amplitudes)))
        elif num_qubits is not None:
            self._num_qubits = num_qubits
            # Initialize to |0...0⟩ state
            self._amplitudes = np.zeros(2**num_qubits, dtype=complex)
            self._amplitudes[0] = 1.0
        else:
            raise ValueError("Must provide either amplitudes or num_qubits")
        
        # Validate state vector
        if not np.isclose(np.linalg.norm(self._amplitudes), 1.0):
            raise ValueError("State vector must be normalized")
    
    @property
    def amplitudes(self) -> np.ndarray:
        """Get state vector amplitudes."""
        return self._amplitudes.copy()
    
    @property
    def num_qubits(self) -> int:
        """Get number of qubits."""
        return self._num_qubits
    
    @classmethod
    def zero_state(cls, num_qubits: int = 1) -> 'QuantumState':
        """Create |0...0⟩ state."""
        return cls(num_qubits=num_qubits)
    
    @classmethod 
    def one_state(cls) -> 'QuantumState':
        """Create |1⟩ state."""
        amplitudes = np.array([0, 1], dtype=complex)
        return cls(amplitudes=amplitudes)
    
    @classmethod
    def plus_state(cls) -> 'QuantumState':
        """Create |+⟩ = (|0⟩ + |1⟩)/√2 state."""
        amplitudes = np.array([1/np.sqrt(2), 1/np.sqrt(2)], dtype=complex)
        return cls(amplitudes=amplitudes)
    
    @classmethod
    def minus_state(cls) -> 'QuantumState':
        """Create |-⟩ = (|0⟩ - |1⟩)/√2 state.""" 
        amplitudes = np.array([1/np.sqrt(2), -1/np.sqrt(2)], dtype=complex)
        return cls(amplitudes=amplitudes)
    
    @classmethod
    def bell_state(cls, bell_type: str = "phi_plus") -> 'QuantumState':
        """
        Create Bell states.
        
        Args:
            bell_type: "phi_plus", "phi_minus", "psi_plus", or "psi_minus"
        """
        if bell_type == "phi_plus":
            # |Φ+⟩ = (|00⟩ + |11⟩)/√2
            amplitudes = np.array([1/np.sqrt(2), 0, 0, 1/np.sqrt(2)], dtype=complex)
        elif bell_type == "phi_minus":
            # |Φ-⟩ = (|00⟩ - |11⟩)/√2
            amplitudes = np.array([1/np.sqrt(2), 0, 0, -1/np.sqrt(2)], dtype=complex)
        elif bell_type == "psi_plus":
            # |Ψ+⟩ = (|01⟩ + |10⟩)/√2
            amplitudes = np.array([0, 1/np.sqrt(2), 1/np.sqrt(2), 0], dtype=complex)
        elif bell_type == "psi_minus":
            # |Ψ-⟩ = (|01⟩ - |10⟩)/√2
            amplitudes = np.array([0, 1/np.sqrt(2), -1/np.sqrt(2), 0], dtype=complex)
        else:
            raise ValueError(f"Unknown Bell state type: {bell_type}")
        
        return cls(amplitudes=amplitudes)
    
    @classmethod
    def random_qubit(cls) -> 'QuantumState':
        """Create a random single-qubit state."""
        # Random point on Bloch sphere
        theta = np.random.uniform(0, np.pi)
        phi = np.random.uniform(0, 2*np.pi)
        
        amplitudes = np.array([
            np.cos(theta/2),
            np.exp(1j*phi) * np.sin(theta/2)
        ], dtype=complex)
        
        return cls(amplitudes=amplitudes)
    
    def measure(self, qubit_indices: Optional[List[int]] = None) -> Tuple[List[int], 'QuantumState']:
        """
        Perform computational basis measurement.
        
        Args:
            qubit_indices: Which qubits to measure (None for all)
            
        Returns:
            Tuple of (measurement results, post-measurement state)
        """
        if qubit_indices is None:
            qubit_indices = list(range(self._num_qubits))
        
        # Calculate measurement probabilities
        probabilities = np.abs(self._amplitudes) ** 2
        
        # Sample measurement outcome
        outcome_index = np.random.choice(len(probabilities), p=probabilities)
        
        # Convert to bit string
        bit_string = format(outcome_index, f'0{self._num_qubits}b')
        measurement_results = [int(bit) for bit in bit_string]
        
        # Create post-measurement state (collapsed to measured outcome)
        new_amplitudes = np.zeros_like(self._amplitudes)
        new_amplitudes[outcome_index] = 1.0
        post_measurement_state = QuantumState(amplitudes=new_amplitudes)
        
        # Return only requested qubit measurements
        filtered_results = [measurement_results[i] for i in qubit_indices]
        
        return filtered_results, post_measurement_state
    
    def apply_pauli_x(self, qubit_index: int) -> 'QuantumState':
        """Apply Pauli-X (bit flip) gate to specified qubit."""
        return self._apply_single_qubit_gate(qubit_index, np.array([[0, 1], [1, 0]]))
    
    def apply_pauli_z(self, qubit_index: int) -> 'QuantumState':
        """Apply Pauli-Z (phase flip) gate to specified qubit.""" 
        return self._apply_single_qubit_gate(qubit_index, np.array([[1, 0], [0, -1]]))
    
    def apply_hadamard(self, qubit_index: int) -> 'QuantumState':
        """Apply Hadamard gate to specified qubit."""
        h_gate = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
        return self._apply_single_qubit_gate(qubit_index, h_gate)
    
    def _apply_single_qubit_gate(self, qubit_index: int, gate: np.ndarray) -> 'QuantumState':
        """Apply single-qubit gate to the state."""
        if qubit_index >= self._num_qubits:
            raise ValueError(f"Qubit index {qubit_index} out of range")
        
        # Create full gate matrix using tensor products
        gates = []
        for i in range(self._num_qubits):
            if i == qubit_index:
                gates.append(gate)
            else:
                gates.append(np.eye(2))  # Identity
        
        # Tensor product to create full gate
        full_gate = gates[0]
        for g in gates[1:]:
            full_gate = np.kron(full_gate, g)
        
        # Apply gate
        new_amplitudes = full_gate @ self._amplitudes
        return QuantumState(amplitudes=new_amplitudes)
    
    def fidelity(self, other: 'QuantumState') -> float:
        """Calculate fidelity with another quantum state."""
        if self._num_qubits != other._num_qubits:
            raise ValueError("States must have the same number of qubits")
        
        overlap = np.vdot(self._amplitudes, other._amplitudes)
        return abs(overlap) ** 2
    
    def density_matrix(self) -> np.ndarray:
        """Get density matrix representation."""
        return np.outer(self._amplitudes, np.conj(self._amplitudes))
    
    def partial_trace(self, traced_qubits: List[int]) -> np.ndarray:
        """Compute partial trace over specified qubits."""
        rho = self.density_matrix()
        
        # This is a simplified implementation
        # For full implementation, would need proper tensor reshaping
        remaining_qubits = [i for i in range(self._num_qubits) if i not in traced_qubits]
        dim = 2 ** len(remaining_qubits)
        
        if len(remaining_qubits) == 0:
            return np.array([[np.trace(rho)]])
        
        # Simplified partial trace (works for specific cases)
        traced_rho = np.zeros((dim, dim), dtype=complex)
        
        for i in range(dim):
            for j in range(dim):
                for k in range(2 ** len(traced_qubits)):
                    # Map indices appropriately
                    full_i = self._combine_indices(i, k, remaining_qubits, traced_qubits)
                    full_j = self._combine_indices(j, k, remaining_qubits, traced_qubits)
                    traced_rho[i, j] += rho[full_i, full_j]
        
        return traced_rho
    
    def _combine_indices(self, remaining_idx: int, traced_idx: int, 
                        remaining_qubits: List[int], traced_qubits: List[int]) -> int:
        """Helper function for partial trace index mapping."""
        result = 0
        remaining_bits = format(remaining_idx, f'0{len(remaining_qubits)}b')
        traced_bits = format(traced_idx, f'0{len(traced_qubits)}b')
        
        full_bits = ['0'] * self._num_qubits
        
        for i, qubit in enumerate(remaining_qubits):
            full_bits[qubit] = remaining_bits[i]
        
        for i, qubit in enumerate(traced_qubits):
            full_bits[qubit] = traced_bits[i]
        
        return int(''.join(full_bits), 2)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize state to dictionary."""
        return {
            'amplitudes': self._amplitudes.tolist(),
            'num_qubits': self._num_qubits
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QuantumState':
        """Deserialize state from dictionary."""
        amplitudes = np.array(data['amplitudes'], dtype=complex)
        return cls(amplitudes=amplitudes)
    
    def __str__(self) -> str:
        """String representation of the quantum state."""
        result = "QuantumState:\n"
        for i, amp in enumerate(self._amplitudes):
            if abs(amp) > 1e-10:  # Only show non-zero amplitudes
                basis_state = format(i, f'0{self._num_qubits}b')
                result += f"  {amp:.4f}|{basis_state}⟩\n"
        return result.strip()
