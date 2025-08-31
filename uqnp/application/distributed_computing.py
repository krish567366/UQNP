"""
Distributed quantum computing service
"""
import asyncio
import uuid
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass
from enum import Enum

from ..core.cluster import QuantumCluster, AlgorithmType, ComputeTask
from ..core.network import QuantumNetwork
from ..core.state import QuantumState
from ..utils.errors import QuantumNetworkError
from ..utils.logger import get_logger


class ComputeJobStatus(Enum):
    """Status of distributed compute jobs."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ComputeJobResult:
    """Result of a distributed quantum computation."""
    
    job_id: str
    status: ComputeJobStatus
    algorithm: str
    parameters: Dict[str, Any]
    result: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    nodes_used: List[str] = None
    
    def __post_init__(self):
        if self.nodes_used is None:
            self.nodes_used = []


class DistributedQuantumComputing:
    """
    High-level service for distributed quantum computing.
    
    Provides easy-to-use interface for running quantum algorithms
    across multiple quantum nodes in a network.
    """
    
    def __init__(self, cluster: Optional[QuantumCluster] = None):
        """
        Initialize distributed computing service.
        
        Args:
            cluster: Quantum cluster to use (creates new if None)
        """
        self.cluster = cluster or QuantumCluster()
        self._compute_jobs: Dict[str, ComputeJobResult] = {}
        self._job_queue: List[str] = []
        self._active_jobs: Dict[str, asyncio.Task] = {}
        
        # Service callbacks
        self._job_callbacks: Dict[str, List[Callable]] = {}
        
        self._logger = get_logger("DistributedQuantumComputing")
        self._is_running = False
        self._max_concurrent_jobs = 5
    
    async def start_service(self):
        """Start the distributed computing service."""
        if self._is_running:
            return
        
        self._is_running = True
        
        # Start job processing loop
        asyncio.create_task(self._job_processing_loop())
        
        self._logger.info("Distributed quantum computing service started")
    
    async def stop_service(self):
        """Stop the service and cancel running jobs."""
        if not self._is_running:
            return
        
        self._is_running = False
        
        # Cancel active jobs
        for job_id, task in self._active_jobs.items():
            task.cancel()
            if job_id in self._compute_jobs:
                self._compute_jobs[job_id].status = ComputeJobStatus.CANCELLED
        
        if self._active_jobs:
            await asyncio.gather(*self._active_jobs.values(), return_exceptions=True)
        
        self._active_jobs.clear()
        self._logger.info("Distributed quantum computing service stopped")
    
    async def submit_job(self, 
                        algorithm: str,
                        parameters: Dict[str, Any],
                        priority: int = 0) -> str:
        """
        Submit a quantum computing job.
        
        Args:
            algorithm: Algorithm name
            parameters: Algorithm parameters
            priority: Job priority (higher = more priority)
            
        Returns:
            Job ID
        """
        job_id = str(uuid.uuid4())
        
        job_result = ComputeJobResult(
            job_id=job_id,
            status=ComputeJobStatus.QUEUED,
            algorithm=algorithm,
            parameters=parameters.copy()
        )
        
        self._compute_jobs[job_id] = job_result
        self._job_queue.append(job_id)
        
        # Sort queue by priority (would need to store priority)
        # For now, FIFO processing
        
        self._logger.info(f"Submitted job {job_id}: {algorithm}")
        
        # Trigger callback
        await self._trigger_job_callback("job_submitted", job_result)
        
        return job_id
    
    async def get_job_result(self, job_id: str, timeout: Optional[float] = None) -> ComputeJobResult:
        """
        Get result of a compute job, waiting for completion if necessary.
        
        Args:
            job_id: Job identifier
            timeout: Maximum wait time in seconds
            
        Returns:
            Job result
        """
        if job_id not in self._compute_jobs:
            raise QuantumNetworkError(f"Job {job_id} not found")
        
        job = self._compute_jobs[job_id]
        
        if job.status in [ComputeJobStatus.COMPLETED, ComputeJobStatus.FAILED, ComputeJobStatus.CANCELLED]:
            return job
        
        # Wait for completion
        start_time = asyncio.get_event_loop().time()
        
        while job.status not in [ComputeJobStatus.COMPLETED, ComputeJobStatus.FAILED, ComputeJobStatus.CANCELLED]:
            if timeout and (asyncio.get_event_loop().time() - start_time) > timeout:
                raise QuantumNetworkError(f"Timeout waiting for job {job_id}")
            
            await asyncio.sleep(0.1)
        
        return job
    
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a compute job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if job was cancelled
        """
        if job_id not in self._compute_jobs:
            return False
        
        job = self._compute_jobs[job_id]
        
        if job.status == ComputeJobStatus.QUEUED:
            # Remove from queue
            if job_id in self._job_queue:
                self._job_queue.remove(job_id)
            job.status = ComputeJobStatus.CANCELLED
            
            await self._trigger_job_callback("job_cancelled", job)
            return True
        
        elif job.status == ComputeJobStatus.RUNNING and job_id in self._active_jobs:
            # Cancel running task
            self._active_jobs[job_id].cancel()
            job.status = ComputeJobStatus.CANCELLED
            
            await self._trigger_job_callback("job_cancelled", job)
            return True
        
        return False
    
    async def run_shor_factorization(self, n: int) -> Dict[str, Any]:
        """
        Run Shor's factorization algorithm.
        
        Args:
            n: Number to factorize
            
        Returns:
            Factorization result
        """
        job_id = await self.submit_job("shor_factorization", {"N": n})
        result = await self.get_job_result(job_id)
        
        if result.status == ComputeJobStatus.COMPLETED:
            return result.result
        else:
            raise QuantumNetworkError(f"Shor's algorithm failed: {result.error}")
    
    async def run_grovers_search(self, database_size: int, target_item: Any) -> Dict[str, Any]:
        """
        Run Grover's search algorithm.
        
        Args:
            database_size: Size of search database
            target_item: Item to search for
            
        Returns:
            Search result
        """
        job_id = await self.submit_job("grovers_search", {
            "database_size": database_size,
            "target_item": target_item
        })
        
        result = await self.get_job_result(job_id)
        
        if result.status == ComputeJobStatus.COMPLETED:
            return result.result
        else:
            raise QuantumNetworkError(f"Grover's search failed: {result.error}")
    
    async def run_quantum_simulation(self, 
                                   system_size: int, 
                                   simulation_type: str = "hamiltonian") -> Dict[str, Any]:
        """
        Run quantum simulation.
        
        Args:
            system_size: Size of quantum system to simulate
            simulation_type: Type of simulation
            
        Returns:
            Simulation result
        """
        job_id = await self.submit_job("quantum_simulation", {
            "system_size": system_size,
            "type": simulation_type
        })
        
        result = await self.get_job_result(job_id)
        
        if result.status == ComputeJobStatus.COMPLETED:
            return result.result
        else:
            raise QuantumNetworkError(f"Quantum simulation failed: {result.error}")
    
    async def run_custom_algorithm(self, 
                                 algorithm_func: Callable,
                                 parameters: Dict[str, Any]) -> Any:
        """
        Run custom quantum algorithm.
        
        Args:
            algorithm_func: Custom algorithm function
            parameters: Algorithm parameters
            
        Returns:
            Algorithm result
        """
        # This would require more complex implementation to serialize and distribute
        # custom functions. For now, return a placeholder.
        raise NotImplementedError("Custom algorithms not yet supported")
    
    def list_jobs(self, status: Optional[ComputeJobStatus] = None) -> List[ComputeJobResult]:
        """
        List compute jobs.
        
        Args:
            status: Filter by job status
            
        Returns:
            List of job results
        """
        jobs = list(self._compute_jobs.values())
        
        if status:
            jobs = [job for job in jobs if job.status == status]
        
        return jobs
    
    def get_job_statistics(self) -> Dict[str, Any]:
        """Get job processing statistics."""
        status_counts = {}
        for status in ComputeJobStatus:
            count = len([job for job in self._compute_jobs.values() if job.status == status])
            status_counts[status.value] = count
        
        return {
            "total_jobs": len(self._compute_jobs),
            "queued_jobs": len(self._job_queue),
            "active_jobs": len(self._active_jobs),
            "status_counts": status_counts,
            "cluster_status": self.cluster.get_cluster_status()
        }
    
    def register_job_callback(self, event_type: str, callback: Callable):
        """
        Register callback for job events.
        
        Args:
            event_type: Event type ('job_submitted', 'job_completed', etc.)
            callback: Callback function
        """
        if event_type not in self._job_callbacks:
            self._job_callbacks[event_type] = []
        self._job_callbacks[event_type].append(callback)
    
    async def _trigger_job_callback(self, event_type: str, job_result: ComputeJobResult):
        """Trigger callbacks for job events."""
        if event_type in self._job_callbacks:
            for callback in self._job_callbacks[event_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(job_result)
                    else:
                        callback(job_result)
                except Exception as e:
                    self._logger.error(f"Job callback error: {e}")
    
    async def _job_processing_loop(self):
        """Main job processing loop."""
        while self._is_running:
            try:
                # Process queued jobs if we have capacity
                if (len(self._active_jobs) < self._max_concurrent_jobs and 
                    self._job_queue):
                    
                    job_id = self._job_queue.pop(0)
                    job = self._compute_jobs[job_id]
                    
                    # Start job execution
                    task = asyncio.create_task(self._execute_job(job))
                    self._active_jobs[job_id] = task
                
                # Clean up completed tasks
                completed_jobs = []
                for job_id, task in self._active_jobs.items():
                    if task.done():
                        completed_jobs.append(job_id)
                
                for job_id in completed_jobs:
                    del self._active_jobs[job_id]
                
                await asyncio.sleep(0.1)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error(f"Error in job processing loop: {e}")
                await asyncio.sleep(1)
    
    async def _execute_job(self, job: ComputeJobResult):
        """Execute a compute job."""
        job.status = ComputeJobStatus.RUNNING
        start_time = asyncio.get_event_loop().time()
        
        await self._trigger_job_callback("job_started", job)
        
        try:
            # Execute algorithm on cluster
            result = await self.cluster.execute_distributed_algorithm(
                algorithm=job.algorithm,
                parameters=job.parameters
            )
            
            job.result = result
            job.status = ComputeJobStatus.COMPLETED
            job.execution_time = asyncio.get_event_loop().time() - start_time
            job.nodes_used = result.get("nodes_used", [])
            
            self._logger.info(f"Job {job.job_id} completed successfully")
            await self._trigger_job_callback("job_completed", job)
            
        except Exception as e:
            job.error = str(e)
            job.status = ComputeJobStatus.FAILED
            job.execution_time = asyncio.get_event_loop().time() - start_time
            
            self._logger.error(f"Job {job.job_id} failed: {e}")
            await self._trigger_job_callback("job_failed", job)
