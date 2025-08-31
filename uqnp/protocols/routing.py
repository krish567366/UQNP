"""
Quantum routing protocols for UQNP networks
"""
import asyncio
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import dataclass
from enum import Enum
import heapq
import networkx as nx

from ..utils.errors import QuantumNetworkError
from ..utils.logger import get_logger


class RoutingMetric(Enum):
    """Metrics for quantum routing decisions."""
    HOP_COUNT = "hop_count"
    FIDELITY = "fidelity"
    LATENCY = "latency"
    BANDWIDTH = "bandwidth"
    ENTANGLEMENT_COST = "entanglement_cost"


@dataclass
class QuantumLink:
    """Represents a quantum link between nodes."""
    
    source: str
    target: str
    fidelity: float
    latency: float  # milliseconds
    bandwidth: float  # qubits per second
    entanglement_cost: float
    active: bool = True
    
    def get_metric_value(self, metric: RoutingMetric) -> float:
        """Get value for routing metric."""
        if metric == RoutingMetric.HOP_COUNT:
            return 1.0
        elif metric == RoutingMetric.FIDELITY:
            return 1.0 - self.fidelity  # Lower is better for routing
        elif metric == RoutingMetric.LATENCY:
            return self.latency
        elif metric == RoutingMetric.BANDWIDTH:
            return 1.0 / self.bandwidth if self.bandwidth > 0 else float('inf')
        elif metric == RoutingMetric.ENTANGLEMENT_COST:
            return self.entanglement_cost
        else:
            return 1.0


@dataclass
class RoutingEntry:
    """Entry in quantum routing table."""
    
    destination: str
    next_hop: str
    path: List[str]
    metric_value: float
    timestamp: float


class QuantumRouting:
    """
    Base class for quantum routing protocols.
    
    Handles routing of quantum states and classical control messages
    through a quantum network topology.
    """
    
    def __init__(self, node_id: str):
        """
        Initialize quantum routing.
        
        Args:
            node_id: ID of the local node
        """
        self.node_id = node_id
        self._routing_table: Dict[str, RoutingEntry] = {}
        self._network_topology: Dict[str, List[QuantumLink]] = {}
        self._logger = get_logger(f"QuantumRouting-{node_id}")
    
    def add_link(self, link: QuantumLink):
        """Add a quantum link to the topology."""
        if link.source not in self._network_topology:
            self._network_topology[link.source] = []
        self._network_topology[link.source].append(link)
        
        # Add reverse link for bidirectional communication
        reverse_link = QuantumLink(
            source=link.target,
            target=link.source,
            fidelity=link.fidelity,
            latency=link.latency,
            bandwidth=link.bandwidth,
            entanglement_cost=link.entanglement_cost,
            active=link.active
        )
        
        if link.target not in self._network_topology:
            self._network_topology[link.target] = []
        self._network_topology[link.target].append(reverse_link)
        
        self._logger.info(f"Added quantum link: {link.source} -> {link.target}")
    
    def remove_link(self, source: str, target: str):
        """Remove a quantum link from the topology."""
        if source in self._network_topology:
            self._network_topology[source] = [
                link for link in self._network_topology[source]
                if link.target != target
            ]
        
        if target in self._network_topology:
            self._network_topology[target] = [
                link for link in self._network_topology[target]
                if link.target != source
            ]
        
        self._logger.info(f"Removed quantum link: {source} -> {target}")
    
    async def compute_routes(self, metric: RoutingMetric = RoutingMetric.HOP_COUNT):
        """
        Compute routing tables using specified metric.
        
        Args:
            metric: Routing metric to optimize
        """
        raise NotImplementedError("Subclasses must implement compute_routes")
    
    def get_next_hop(self, destination: str) -> Optional[str]:
        """
        Get next hop for destination.
        
        Args:
            destination: Target node ID
            
        Returns:
            Next hop node ID or None if no route
        """
        if destination in self._routing_table:
            return self._routing_table[destination].next_hop
        return None
    
    def get_route_path(self, destination: str) -> Optional[List[str]]:
        """
        Get complete path to destination.
        
        Args:
            destination: Target node ID
            
        Returns:
            List of node IDs representing the path
        """
        if destination in self._routing_table:
            return self._routing_table[destination].path.copy()
        return None
    
    def get_route_metric(self, destination: str) -> Optional[float]:
        """Get routing metric value for destination."""
        if destination in self._routing_table:
            return self._routing_table[destination].metric_value
        return None


class DijkstraQuantumRouting(QuantumRouting):
    """
    Quantum routing using Dijkstra's shortest path algorithm.
    
    Supports various quantum-specific metrics including fidelity,
    entanglement cost, and latency.
    """
    
    async def compute_routes(self, metric: RoutingMetric = RoutingMetric.HOP_COUNT):
        """Compute shortest paths using Dijkstra's algorithm."""
        self._logger.info(f"Computing routes using Dijkstra with metric: {metric.value}")
        
        # Get all nodes in the network
        all_nodes = set([self.node_id])
        for source_links in self._network_topology.values():
            for link in source_links:
                all_nodes.add(link.source)
                all_nodes.add(link.target)
        
        # Run Dijkstra from this node to all other nodes
        distances, predecessors = self._dijkstra(self.node_id, metric)
        
        # Build routing table
        self._routing_table.clear()
        current_time = asyncio.get_event_loop().time()
        
        for destination in all_nodes:
            if destination != self.node_id and destination in distances:
                path = self._reconstruct_path(predecessors, self.node_id, destination)
                if len(path) > 1:
                    next_hop = path[1]  # First hop after source
                    
                    self._routing_table[destination] = RoutingEntry(
                        destination=destination,
                        next_hop=next_hop,
                        path=path,
                        metric_value=distances[destination],
                        timestamp=current_time
                    )
        
        self._logger.info(f"Computed {len(self._routing_table)} routes")
    
    def _dijkstra(self, source: str, metric: RoutingMetric) -> Tuple[Dict[str, float], Dict[str, str]]:
        """
        Run Dijkstra's algorithm.
        
        Returns:
            Tuple of (distances, predecessors)
        """
        distances = {source: 0.0}
        predecessors = {}
        visited = set()
        
        # Priority queue: (distance, node)
        pq = [(0.0, source)]
        
        while pq:
            current_distance, current = heapq.heappop(pq)
            
            if current in visited:
                continue
            
            visited.add(current)
            
            # Check neighbors
            if current in self._network_topology:
                for link in self._network_topology[current]:
                    if not link.active:
                        continue
                    
                    neighbor = link.target
                    edge_weight = link.get_metric_value(metric)
                    distance = current_distance + edge_weight
                    
                    if neighbor not in distances or distance < distances[neighbor]:
                        distances[neighbor] = distance
                        predecessors[neighbor] = current
                        heapq.heappush(pq, (distance, neighbor))
        
        return distances, predecessors
    
    def _reconstruct_path(self, predecessors: Dict[str, str], source: str, target: str) -> List[str]:
        """Reconstruct path from predecessors."""
        path = []
        current = target
        
        while current is not None:
            path.insert(0, current)
            current = predecessors.get(current)
        
        return path if path[0] == source else []


class QuantumLinkStateRouting(QuantumRouting):
    """
    Link-state routing protocol for quantum networks.
    
    Maintains complete network topology and computes optimal paths
    based on current network state.
    """
    
    def __init__(self, node_id: str):
        super().__init__(node_id)
        self._link_state_database: Dict[str, Dict[str, QuantumLink]] = {}
        self._sequence_numbers: Dict[str, int] = {}
    
    async def advertise_links(self) -> Dict[str, Any]:
        """
        Create link state advertisement for this node.
        
        Returns:
            Link state advertisement
        """
        links = self._network_topology.get(self.node_id, [])
        
        advertisement = {
            "source": self.node_id,
            "sequence_number": self._sequence_numbers.get(self.node_id, 0) + 1,
            "links": [
                {
                    "target": link.target,
                    "fidelity": link.fidelity,
                    "latency": link.latency,
                    "bandwidth": link.bandwidth,
                    "entanglement_cost": link.entanglement_cost,
                    "active": link.active
                }
                for link in links
            ],
            "timestamp": asyncio.get_event_loop().time()
        }
        
        self._sequence_numbers[self.node_id] = advertisement["sequence_number"]
        return advertisement
    
    def process_link_state_advertisement(self, advertisement: Dict[str, Any]) -> bool:
        """
        Process incoming link state advertisement.
        
        Args:
            advertisement: Link state advertisement
            
        Returns:
            True if advertisement was newer and processed
        """
        source = advertisement["source"]
        sequence_number = advertisement["sequence_number"]
        
        # Check if this is a newer advertisement
        if (source not in self._sequence_numbers or 
            sequence_number > self._sequence_numbers[source]):
            
            # Update link state database
            self._link_state_database[source] = {}
            
            for link_data in advertisement["links"]:
                link = QuantumLink(
                    source=source,
                    target=link_data["target"],
                    fidelity=link_data["fidelity"],
                    latency=link_data["latency"],
                    bandwidth=link_data["bandwidth"],
                    entanglement_cost=link_data["entanglement_cost"],
                    active=link_data["active"]
                )
                self._link_state_database[source][link.target] = link
            
            self._sequence_numbers[source] = sequence_number
            self._logger.info(f"Processed LSA from {source}, sequence {sequence_number}")
            return True
        
        return False
    
    async def compute_routes(self, metric: RoutingMetric = RoutingMetric.HOP_COUNT):
        """Compute routes using complete network topology."""
        self._logger.info(f"Computing routes using link-state with metric: {metric.value}")
        
        # Build complete network graph from link state database
        graph = nx.Graph()
        
        for source, links in self._link_state_database.items():
            for target, link in links.items():
                if link.active:
                    weight = link.get_metric_value(metric)
                    graph.add_edge(source, target, weight=weight)
        
        # Add local links
        if self.node_id in self._network_topology:
            for link in self._network_topology[self.node_id]:
                if link.active:
                    weight = link.get_metric_value(metric)
                    graph.add_edge(self.node_id, link.target, weight=weight)
        
        # Compute shortest paths to all destinations
        self._routing_table.clear()
        current_time = asyncio.get_event_loop().time()
        
        try:
            paths = nx.single_source_shortest_path(graph, self.node_id)
            distances = nx.single_source_shortest_path_length(graph, self.node_id, weight='weight')
            
            for destination, path in paths.items():
                if destination != self.node_id and len(path) > 1:
                    next_hop = path[1]
                    
                    self._routing_table[destination] = RoutingEntry(
                        destination=destination,
                        next_hop=next_hop,
                        path=path,
                        metric_value=distances.get(destination, float('inf')),
                        timestamp=current_time
                    )
            
            self._logger.info(f"Computed {len(self._routing_table)} routes using link-state")
            
        except nx.NetworkXError as e:
            self._logger.error(f"Error computing routes: {e}")


class AdaptiveQuantumRouting(QuantumRouting):
    """
    Adaptive routing that adjusts to quantum network conditions.
    
    Monitors link quality and automatically switches metrics based
    on network performance.
    """
    
    def __init__(self, node_id: str):
        super().__init__(node_id)
        self._link_quality_history: Dict[str, List[float]] = {}
        self._current_metric = RoutingMetric.HOP_COUNT
        self._adaptation_threshold = 0.1
    
    def update_link_quality(self, source: str, target: str, fidelity: float):
        """Update link quality measurements."""
        link_id = f"{source}->{target}"
        
        if link_id not in self._link_quality_history:
            self._link_quality_history[link_id] = []
        
        self._link_quality_history[link_id].append(fidelity)
        
        # Keep only recent measurements
        if len(self._link_quality_history[link_id]) > 10:
            self._link_quality_history[link_id].pop(0)
    
    async def compute_routes(self, metric: Optional[RoutingMetric] = None):
        """Compute routes with adaptive metric selection."""
        if metric is None:
            metric = self._select_optimal_metric()
        
        self._current_metric = metric
        
        # Use Dijkstra with selected metric
        dijkstra_router = DijkstraQuantumRouting(self.node_id)
        dijkstra_router._network_topology = self._network_topology
        
        await dijkstra_router.compute_routes(metric)
        self._routing_table = dijkstra_router._routing_table
        
        self._logger.info(f"Adaptive routing selected metric: {metric.value}")
    
    def _select_optimal_metric(self) -> RoutingMetric:
        """Select optimal routing metric based on network conditions."""
        # Analyze network conditions
        avg_fidelity = self._calculate_average_fidelity()
        
        if avg_fidelity < 0.8:
            return RoutingMetric.FIDELITY
        elif self._has_high_latency_variance():
            return RoutingMetric.LATENCY
        else:
            return RoutingMetric.HOP_COUNT
    
    def _calculate_average_fidelity(self) -> float:
        """Calculate average network fidelity."""
        all_fidelities = []
        
        for history in self._link_quality_history.values():
            if history:
                all_fidelities.extend(history)
        
        return sum(all_fidelities) / len(all_fidelities) if all_fidelities else 1.0
    
    def _has_high_latency_variance(self) -> bool:
        """Check if network has high latency variance."""
        # Simplified check - in practice would analyze latency measurements
        return False
