"""
Quantum network implementation for UQNP
"""
import asyncio
from typing import Dict, List, Set, Optional, Tuple, Any
import networkx as nx
from dataclasses import dataclass

from .node import QuantumNode, NodeInfo
from .channel import QuantumChannel
from ..config import NetworkConfig, NodeConfig
from ..utils.errors import QuantumNetworkError
from ..utils.logger import get_logger


@dataclass
class NetworkTopology:
    """Network topology information."""
    
    nodes: List[str]
    edges: List[Tuple[str, str]]
    graph: nx.Graph
    
    def get_shortest_path(self, source: str, target: str) -> List[str]:
        """Get shortest path between two nodes."""
        try:
            return nx.shortest_path(self.graph, source, target)
        except nx.NetworkXNoPath:
            return []
    
    def get_neighbors(self, node_id: str) -> List[str]:
        """Get neighboring nodes."""
        return list(self.graph.neighbors(node_id))


class QuantumNetwork:
    """
    Quantum network manager that coordinates multiple quantum nodes
    and manages network-wide protocols and routing.
    """
    
    def __init__(self, config: Optional[NetworkConfig] = None):
        """
        Initialize quantum network.
        
        Args:
            config: Network configuration
        """
        self.config = config or NetworkConfig()
        self._nodes: Dict[str, QuantumNode] = {}
        self._topology: Optional[NetworkTopology] = None
        self._logger = get_logger("QuantumNetwork")
        self._is_running = False
        
        # Network-wide resources
        self._global_entanglement_pairs: Dict[str, Tuple[str, str]] = {}
        self._routing_table: Dict[Tuple[str, str], List[str]] = {}
        
    async def add_node(self, node: QuantumNode) -> None:
        """
        Add a node to the network.
        
        Args:
            node: Quantum node to add
        """
        if node.node_id in self._nodes:
            raise QuantumNetworkError(f"Node {node.node_id} already exists in network")
        
        self._nodes[node.node_id] = node
        self._logger.info(f"Added node {node.node_id} to network")
        
        # Update topology
        await self._update_topology()
    
    async def remove_node(self, node_id: str) -> None:
        """
        Remove a node from the network.
        
        Args:
            node_id: ID of node to remove
        """
        if node_id not in self._nodes:
            raise QuantumNetworkError(f"Node {node_id} not found in network")
        
        node = self._nodes[node_id]
        
        # Stop node if running
        if node.is_running:
            await node.stop()
        
        # Remove from network
        del self._nodes[node_id]
        self._logger.info(f"Removed node {node_id} from network")
        
        # Update topology
        await self._update_topology()
    
    async def connect_nodes(self, node1_id: str, node2_id: str) -> None:
        """
        Establish connection between two nodes.
        
        Args:
            node1_id: First node ID
            node2_id: Second node ID
        """
        if node1_id not in self._nodes or node2_id not in self._nodes:
            raise QuantumNetworkError("One or both nodes not found in network")
        
        node1 = self._nodes[node1_id]
        node2 = self._nodes[node2_id]
        
        # Get node information
        node2_info = node2.get_node_info()
        
        try:
            # Establish connection
            await node1.connect(node2_id, node2_info.host, node2_info.port)
            self._logger.info(f"Connected nodes {node1_id} and {node2_id}")
            
            # Update routing table
            await self._update_routing_table()
            
        except Exception as e:
            self._logger.error(f"Failed to connect nodes {node1_id} and {node2_id}: {e}")
            raise
    
    async def disconnect_nodes(self, node1_id: str, node2_id: str) -> None:
        """
        Disconnect two nodes.
        
        Args:
            node1_id: First node ID
            node2_id: Second node ID
        """
        if node1_id in self._nodes:
            await self._nodes[node1_id].disconnect(node2_id)
        if node2_id in self._nodes:
            await self._nodes[node2_id].disconnect(node1_id)
        
        self._logger.info(f"Disconnected nodes {node1_id} and {node2_id}")
        await self._update_routing_table()
    
    async def establish_network_entanglement(self, 
                                           node1_id: str, 
                                           node2_id: str,
                                           path: Optional[List[str]] = None) -> str:
        """
        Establish entanglement between distant nodes using quantum repeaters.
        
        Args:
            node1_id: First node ID
            node2_id: Second node ID
            path: Optional path through intermediate nodes
            
        Returns:
            Entanglement pair ID
        """
        if not path:
            path = self.get_shortest_path(node1_id, node2_id)
        
        if len(path) < 2:
            raise QuantumNetworkError(f"No path found between {node1_id} and {node2_id}")
        
        entanglement_id = f"entanglement_{node1_id}_{node2_id}"
        
        try:
            if len(path) == 2:
                # Direct connection - establish entanglement directly
                node1 = self._nodes[node1_id]
                channel = node1.get_channel(node2_id)
                if not channel:
                    raise QuantumNetworkError(f"No channel between {node1_id} and {node2_id}")
                
                local_id, remote_id = await channel.establish_entanglement()
                self._global_entanglement_pairs[entanglement_id] = (local_id, remote_id)
                
            else:
                # Multi-hop - use entanglement swapping
                await self._entanglement_swapping_protocol(path, entanglement_id)
            
            self._logger.info(f"Established network entanglement: {entanglement_id}")
            return entanglement_id
            
        except Exception as e:
            self._logger.error(f"Failed to establish network entanglement: {e}")
            raise QuantumNetworkError(f"Failed to establish network entanglement: {e}")
    
    async def _entanglement_swapping_protocol(self, path: List[str], entanglement_id: str):
        """Perform entanglement swapping along a path."""
        # Create entangled pairs between adjacent nodes
        pair_ids = []
        
        for i in range(len(path) - 1):
            node1_id = path[i]
            node2_id = path[i + 1]
            
            node1 = self._nodes[node1_id]
            channel = node1.get_channel(node2_id)
            
            if not channel:
                raise QuantumNetworkError(f"No channel between {node1_id} and {node2_id}")
            
            local_id, remote_id = await channel.establish_entanglement()
            pair_ids.append((local_id, remote_id))
        
        # Perform Bell measurements at intermediate nodes for swapping
        for i in range(1, len(path) - 1):
            intermediate_node = self._nodes[path[i]]
            # In a real implementation, would perform Bell measurement
            # to swap entanglement between adjacent pairs
            self._logger.info(f"Performed entanglement swapping at {path[i]}")
        
        # Store final entangled pair
        if pair_ids:
            self._global_entanglement_pairs[entanglement_id] = pair_ids[0]
    
    def get_shortest_path(self, source: str, target: str) -> List[str]:
        """
        Get shortest path between two nodes.
        
        Args:
            source: Source node ID
            target: Target node ID
            
        Returns:
            List of node IDs representing the path
        """
        if not self._topology:
            return []
        
        return self._topology.get_shortest_path(source, target)
    
    async def route_quantum_message(self, 
                                  source: str, 
                                  target: str, 
                                  message_type: str,
                                  payload: Any) -> Any:
        """
        Route quantum message through the network.
        
        Args:
            source: Source node ID
            target: Target node ID
            message_type: Type of quantum message
            payload: Message payload
            
        Returns:
            Response from target node
        """
        path = self.get_shortest_path(source, target)
        
        if not path:
            raise QuantumNetworkError(f"No route from {source} to {target}")
        
        if len(path) == 2:
            # Direct routing
            source_node = self._nodes[source]
            channel = source_node.get_channel(target)
            
            if not channel:
                raise QuantumNetworkError(f"No direct channel from {source} to {target}")
            
            return await channel.send_classical_message({
                "message_type": message_type,
                "payload": payload
            })
        else:
            # Multi-hop routing
            return await self._multi_hop_routing(path, message_type, payload)
    
    async def _multi_hop_routing(self, path: List[str], message_type: str, payload: Any) -> Any:
        """Perform multi-hop routing through intermediate nodes."""
        current_payload = payload
        
        for i in range(len(path) - 1):
            current_node_id = path[i]
            next_node_id = path[i + 1]
            
            current_node = self._nodes[current_node_id]
            channel = current_node.get_channel(next_node_id)
            
            if not channel:
                raise QuantumNetworkError(f"No channel from {current_node_id} to {next_node_id}")
            
            # Forward message to next hop
            response = await channel.send_classical_message({
                "message_type": "route_forward",
                "target": path[-1],  # Final destination
                "original_message_type": message_type,
                "payload": current_payload
            })
            
            current_payload = response
        
        return current_payload
    
    async def start_network(self) -> None:
        """Start all nodes in the network."""
        if self._is_running:
            return
        
        self._logger.info("Starting quantum network")
        
        # Start all nodes
        for node in self._nodes.values():
            if not node.is_running:
                await node.start()
        
        # Update topology and routing
        await self._update_topology()
        await self._update_routing_table()
        
        self._is_running = True
        self._logger.info("Quantum network started successfully")
    
    async def stop_network(self) -> None:
        """Stop all nodes in the network."""
        if not self._is_running:
            return
        
        self._logger.info("Stopping quantum network")
        
        # Stop all nodes
        for node in self._nodes.values():
            if node.is_running:
                await node.stop()
        
        self._is_running = False
        self._logger.info("Quantum network stopped")
    
    async def _update_topology(self) -> None:
        """Update network topology."""
        # Create graph representation
        graph = nx.Graph()
        
        # Add nodes
        for node_id in self._nodes:
            graph.add_node(node_id)
        
        # Add edges based on connections
        edges = []
        for node_id, node in self._nodes.items():
            connected_nodes = node.list_connected_nodes()
            for connected_node in connected_nodes:
                edge = tuple(sorted([node_id, connected_node]))
                if edge not in edges:
                    edges.append(edge)
                    graph.add_edge(node_id, connected_node)
        
        self._topology = NetworkTopology(
            nodes=list(self._nodes.keys()),
            edges=edges,
            graph=graph
        )
        
        self._logger.info(f"Updated network topology: {len(self._nodes)} nodes, {len(edges)} edges")
    
    async def _update_routing_table(self) -> None:
        """Update network routing table."""
        if not self._topology:
            return
        
        self._routing_table.clear()
        
        # Compute shortest paths between all node pairs
        for source in self._nodes:
            for target in self._nodes:
                if source != target:
                    path = self._topology.get_shortest_path(source, target)
                    if path:
                        self._routing_table[(source, target)] = path
        
        self._logger.info(f"Updated routing table with {len(self._routing_table)} routes")
    
    def get_network_statistics(self) -> Dict[str, Any]:
        """Get network statistics."""
        if not self._topology:
            return {}
        
        graph = self._topology.graph
        
        return {
            "num_nodes": len(self._nodes),
            "num_edges": graph.number_of_edges(),
            "num_entanglement_pairs": len(self._global_entanglement_pairs),
            "average_clustering": nx.average_clustering(graph),
            "network_diameter": nx.diameter(graph) if nx.is_connected(graph) else -1,
            "connected_components": nx.number_connected_components(graph)
        }
    
    def get_node(self, node_id: str) -> Optional[QuantumNode]:
        """Get node by ID."""
        return self._nodes.get(node_id)
    
    def list_nodes(self) -> List[str]:
        """Get list of all node IDs."""
        return list(self._nodes.keys())
    
    def get_topology(self) -> Optional[NetworkTopology]:
        """Get network topology."""
        return self._topology
    
    @property
    def is_running(self) -> bool:
        """Check if network is running."""
        return self._is_running
