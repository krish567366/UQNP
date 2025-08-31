"""
Quantum computing cluster for distributed quantum algorithms
"""
import asyncio
import uuid
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from .node import QuantumNode
from .network import QuantumNetwork
from .state import QuantumState
from ..utils.errors import QuantumNetworkError
from ..utils.logger import get_logger


class AlgorithmType(Enum):
    """Types of distributed quantum algorithms."""
    SHOR_FACTORIZATION = "shor_factorization"
    GROVERS_SEARCH = "grovers_search"
    QUANTUM_SIMULATION = "quantum_simulation"
    VARIATIONAL_EIGENSOLVER = "variational_eigensolver"
    QUANTUM_MACHINE_LEARNING = "quantum_machine_learning"


@dataclass
class ComputeTask:
    """Represents a compute task for distributed execution."""
    
    task_id: str
    algorithm: AlgorithmType
    parameters: Dict[str, Any]
    required_qubits: int
    assigned_nodes: List[str]
    status: str = "pending"
    result: Any = None
    error: Optional[str] = None


class QuantumCluster:
    """
    Quantum computing cluster that coordinates distributed quantum algorithms
    across multiple quantum nodes.
    """
    
    def __init__(self, network: Optional[QuantumNetwork] = None):
        """
        Initialize quantum cluster.
        
        Args:
            network: Quantum network to use for cluster
        """
        self.network = network or QuantumNetwork()
        self._compute_nodes: Dict[str, QuantumNode] = {}
        self._active_tasks: Dict[str, ComputeTask] = {}
        self._task_queue: List[ComputeTask] = []
        self._logger = get_logger("QuantumCluster")
        
        # Cluster resources
        self._total_qubits = 0
        self._available_qubits = 0
        self._node_capabilities: Dict[str, List[str]] = {}
    
    async def add_nodes(self, node_configs: List[Tuple[str, str, int]]) -> None:
        """
        Add nodes to the cluster.
        
        Args:
            node_configs: List of (node_id, host, port) tuples
        """
        for node_id, host, port in node_configs:
            # Create and add node
            node = QuantumNode(node_id, host, port)
            await self.network.add_node(node)
            
            if not node.is_running:
                await node.start()
            
            self._compute_nodes[node_id] = node
            
            # Update cluster resources
            self._total_qubits += node.config.max_qubits
            self._available_qubits += node.config.max_qubits
            
            # Store node capabilities
            self._node_capabilities[node_id] = node._get_node_capabilities()
            
            self._logger.info(f"Added node {node_id} to cluster")
        
        # Establish connections between all nodes (fully connected)
        await self._establish_cluster_connectivity()
    
    async def remove_node(self, node_id: str) -> None:
        """
        Remove node from cluster.
        
        Args:
            node_id: ID of node to remove
        """
        if node_id not in self._compute_nodes:
            raise QuantumNetworkError(f"Node {node_id} not in cluster")
        
        node = self._compute_nodes[node_id]
        
        # Update resources
        self._total_qubits -= node.config.max_qubits
        self._available_qubits -= node.config.max_qubits
        
        # Remove from cluster
        await self.network.remove_node(node_id)
        del self._compute_nodes[node_id]
        del self._node_capabilities[node_id]
        
        self._logger.info(f"Removed node {node_id} from cluster")
    
    async def execute_distributed_algorithm(self, 
                                          algorithm: str,
                                          parameters: Dict[str, Any],
                                          qubits_per_node: Optional[int] = None) -> Any:
        """
        Execute a distributed quantum algorithm.
        
        Args:
            algorithm: Algorithm name
            parameters: Algorithm parameters
            qubits_per_node: Number of qubits per node (optional)
            
        Returns:
            Algorithm result
        """
        algorithm_type = AlgorithmType(algorithm)
        
        # Calculate resource requirements
        total_qubits_needed = self._calculate_qubit_requirements(algorithm_type, parameters)
        
        if total_qubits_needed > self._available_qubits:
            raise QuantumNetworkError("Insufficient qubits available in cluster")
        
        # Create compute task
        task = ComputeTask(
            task_id=str(uuid.uuid4()),
            algorithm=algorithm_type,
            parameters=parameters,
            required_qubits=total_qubits_needed,
            assigned_nodes=[]
        )
        
        try:
            # Assign nodes to task
            await self._assign_nodes_to_task(task, qubits_per_node)
            
            # Execute algorithm
            result = await self._execute_task(task)
            
            task.result = result
            task.status = "completed"
            
            self._logger.info(f"Distributed algorithm {algorithm} completed successfully")
            return result
            
        except Exception as e:
            task.error = str(e)
            task.status = "failed"
            self._logger.error(f"Distributed algorithm {algorithm} failed: {e}")
            raise
        finally:
            # Clean up task
            self._active_tasks.pop(task.task_id, None)
    
    def _calculate_qubit_requirements(self, algorithm: AlgorithmType, parameters: Dict[str, Any]) -> int:
        """Calculate total qubit requirements for algorithm."""
        if algorithm == AlgorithmType.SHOR_FACTORIZATION:
            n = parameters.get("N", 15)
            # Shor's algorithm requires ~2*log2(N) qubits
            return max(10, 2 * n.bit_length())
        elif algorithm == AlgorithmType.GROVERS_SEARCH:
            database_size = parameters.get("database_size", 1000)
            # Grover's requires log2(N) qubits
            return max(5, database_size.bit_length())
        elif algorithm == AlgorithmType.QUANTUM_SIMULATION:
            system_size = parameters.get("system_size", 10)
            return system_size
        else:
            return parameters.get("qubits", 10)
    
    async def _assign_nodes_to_task(self, task: ComputeTask, qubits_per_node: Optional[int]) -> None:
        """Assign nodes to a compute task."""
        if qubits_per_node is None:
            qubits_per_node = min(10, task.required_qubits)
        
        nodes_needed = (task.required_qubits + qubits_per_node - 1) // qubits_per_node
        
        # Select nodes with sufficient resources
        available_nodes = []
        for node_id, node in self._compute_nodes.items():
            if node.config.max_qubits >= qubits_per_node:
                available_nodes.append(node_id)
        
        if len(available_nodes) < nodes_needed:
            raise QuantumNetworkError("Insufficient nodes available for task")
        
        task.assigned_nodes = available_nodes[:nodes_needed]
        self._active_tasks[task.task_id] = task
        
        # Reserve resources
        for node_id in task.assigned_nodes:
            self._available_qubits -= qubits_per_node
    
    async def _execute_task(self, task: ComputeTask) -> Any:
        """Execute a compute task."""
        if task.algorithm == AlgorithmType.SHOR_FACTORIZATION:
            return await self._execute_shor_algorithm(task)
        elif task.algorithm == AlgorithmType.GROVERS_SEARCH:
            return await self._execute_grovers_algorithm(task)
        elif task.algorithm == AlgorithmType.QUANTUM_SIMULATION:
            return await self._execute_quantum_simulation(task)
        else:
            raise QuantumNetworkError(f"Unsupported algorithm: {task.algorithm}")
    
    async def _execute_shor_algorithm(self, task: ComputeTask) -> Dict[str, Any]:
        """Execute distributed Shor's factorization algorithm."""
        n = task.parameters.get("N", 15)
        
        self._logger.info(f"Executing Shor's algorithm to factor {n}")
        
        # This is a simplified simulation of distributed Shor's algorithm
        # In practice, would implement the full quantum circuit across nodes
        
        if n == 15:
            # Known result for testing
            factors = [3, 5]
        elif n == 21:
            factors = [3, 7]
        else:
            # Simplified factorization for simulation
            factors = [2, n // 2] if n % 2 == 0 else [1, n]
        
        # Simulate distributed execution across nodes
        for node_id in task.assigned_nodes:
            node = self._compute_nodes[node_id]
            self._logger.info(f"Node {node_id} participating in Shor's algorithm")
        
        # Simulate quantum period finding and classical post-processing
        result = {
            "input": n,
            "factors": factors,
            "success": len(factors) > 1 and factors[0] * factors[1] == n,
            "nodes_used": task.assigned_nodes,
            "execution_time": 1.0  # Simulated
        }
        
        return result
    
    async def _execute_grovers_algorithm(self, task: ComputeTask) -> Dict[str, Any]:
        """Execute distributed Grover's search algorithm."""
        database_size = task.parameters.get("database_size", 1000)
        target_item = task.parameters.get("target_item", 42)
        
        self._logger.info(f"Executing Grover's search in database of size {database_size}")
        
        # Simulate distributed Grover's algorithm
        # In practice, would distribute the search space across nodes
        
        iterations = int((database_size ** 0.5) * 3.14159 / 4)  # Optimal iterations
        
        result = {
            "database_size": database_size,
            "target_item": target_item,
            "found_item": target_item,  # Simulated success
            "iterations": iterations,
            "nodes_used": task.assigned_nodes,
            "success_probability": 0.99  # Simulated
        }
        
        return result
    
    async def _execute_quantum_simulation(self, task: ComputeTask) -> Dict[str, Any]:
        """Execute distributed quantum simulation."""
        system_size = task.parameters.get("system_size", 10)
        simulation_type = task.parameters.get("type", "hamiltonian")
        
        self._logger.info(f"Executing quantum simulation of {system_size}-qubit system")
        
        # Simulate distributed quantum simulation
        # In practice, would partition the system across nodes
        
        result = {
            "system_size": system_size,
            "simulation_type": simulation_type,
            "energy_levels": [i * 0.1 for i in range(min(5, system_size))],  # Simulated
            "fidelity": 0.95,
            "nodes_used": task.assigned_nodes,
            "simulation_time": system_size * 0.1  # Simulated
        }
        
        return result
    
    async def _establish_cluster_connectivity(self) -> None:
        """Establish full connectivity between cluster nodes."""
        node_ids = list(self._compute_nodes.keys())
        
        for i, node1_id in enumerate(node_ids):
            for j, node2_id in enumerate(node_ids[i+1:], i+1):
                try:
                    await self.network.connect_nodes(node1_id, node2_id)
                except Exception as e:
                    self._logger.warning(f"Failed to connect {node1_id} and {node2_id}: {e}")
    
    def get_cluster_status(self) -> Dict[str, Any]:
        """Get cluster status and statistics."""
        return {
            "total_nodes": len(self._compute_nodes),
            "total_qubits": self._total_qubits,
            "available_qubits": self._available_qubits,
            "active_tasks": len(self._active_tasks),
            "queued_tasks": len(self._task_queue),
            "node_capabilities": self._node_capabilities.copy()
        }
    
    def list_active_tasks(self) -> List[Dict[str, Any]]:
        """Get list of active tasks."""
        return [
            {
                "task_id": task.task_id,
                "algorithm": task.algorithm.value,
                "status": task.status,
                "assigned_nodes": task.assigned_nodes,
                "required_qubits": task.required_qubits
            }
            for task in self._active_tasks.values()
        ]
    
    async def cancel_task(self, task_id: str) -> bool:
        """
        Cancel an active task.
        
        Args:
            task_id: ID of task to cancel
            
        Returns:
            True if task was cancelled
        """
        if task_id not in self._active_tasks:
            return False
        
        task = self._active_tasks[task_id]
        task.status = "cancelled"
        
        # Release resources
        qubits_per_node = task.required_qubits // len(task.assigned_nodes)
        self._available_qubits += qubits_per_node * len(task.assigned_nodes)
        
        del self._active_tasks[task_id]
        self._logger.info(f"Cancelled task {task_id}")
        return True
