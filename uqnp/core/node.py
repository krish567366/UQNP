"""
Quantum network node implementation for UQNP
"""
import asyncio
import uuid
from typing import Dict, List, Optional, Any, Set
import websockets
from websockets.server import WebSocketServerProtocol
import json
from dataclasses import dataclass

from uqnp.protocols.qkd import QKDSession

from .state import QuantumState
from .channel import QuantumChannel, ChannelMessage
from ..config import NodeConfig, SecurityConfig
from ..utils.errors import QuantumNetworkError, AuthenticationError
from ..utils.logger import get_logger
from ..utils.crypto import QuantumCrypto


@dataclass
class NodeInfo:
    """Information about a network node."""
    
    node_id: str
    host: str
    port: int
    public_key: Optional[bytes] = None
    capabilities: List[str] = None
    last_seen: Optional[float] = None
    
    def __post_init__(self):
        if self.capabilities is None:
            self.capabilities = []


class QuantumNode:
    """
    A quantum network node that can communicate with other nodes
    and execute quantum protocols.
    """
    
    def __init__(self, 
                 node_id: str,
                 host: str = "localhost", 
                 port: int = 8080,
                 config: Optional[NodeConfig] = None):
        """
        Initialize quantum node.
        
        Args:
            node_id: Unique identifier for this node
            host: Host address to bind to
            port: Port to listen on
            config: Node configuration
        """
        self.node_id = node_id
        self.host = host
        self.port = port
        self.config = config or NodeConfig(node_id=node_id, host=host, port=port)
        
        # Network components
        self._server: Optional[websockets.WebSocketServer] = None
        self._channels: Dict[str, QuantumChannel] = {}
        self._known_nodes: Dict[str, NodeInfo] = {}
        self._active_connections: Dict[str, WebSocketServerProtocol] = {}
        
        # Security
        self._public_key: Optional[bytes] = None
        self._private_key: Optional[bytes] = None
        self._authenticated_nodes: Set[str] = set()
        
        # Quantum resources
        self._quantum_states: Dict[str, QuantumState] = {}
        self._entangled_pairs: Dict[str, str] = {}  # local_id -> remote_id mapping
        
        # Protocol handling
        self._protocol_handlers: Dict[str, Any] = {}
        self._active_protocols: Dict[str, Any] = {}
        
        # Logging
        self._logger = get_logger(f"QuantumNode-{node_id}")
        self._is_running = False
        
        # Initialize cryptographic keys
        self._initialize_crypto()
        
        # Register default message handlers
        self._register_default_handlers()
    
    def _initialize_crypto(self):
        """Initialize cryptographic keys for the node."""
        try:
            self._public_key, self._private_key = QuantumCrypto.generate_rsa_keys()
            self._logger.info("Cryptographic keys generated successfully")
        except Exception as e:
            self._logger.error(f"Failed to initialize crypto: {e}")
            raise
    
    def _register_default_handlers(self):
        """Register default message handlers."""
        async def handle_auth_request(message: ChannelMessage) -> ChannelMessage:
            return await self._handle_authentication_request(message)
        
        async def handle_node_discovery(message: ChannelMessage) -> ChannelMessage:
            return await self._handle_node_discovery(message)
        
        async def handle_quantum_state_metadata(message: ChannelMessage) -> ChannelMessage:
            return await self._handle_quantum_state_metadata(message)
        
        # Register handlers
        self._register_message_handler("auth_request", handle_auth_request)
        self._register_message_handler("node_discovery", handle_node_discovery)
        self._register_message_handler("quantum_state_metadata", handle_quantum_state_metadata)
    
    async def start(self):
        """Start the quantum node server."""
        if self._is_running:
            self._logger.warning("Node is already running")
            return
        
        try:
            self._server = await websockets.serve(
                self._handle_connection,
                self.host,
                self.port,
                max_size=None,  # Allow large quantum state data
                ping_interval=self.config.heartbeat_interval,
                ping_timeout=self.config.connection_timeout
            )
            
            self._is_running = True
            self._logger.info(f"Quantum node {self.node_id} started on {self.host}:{self.port}")
            
            # Start background tasks
            asyncio.create_task(self._periodic_tasks())
            
        except Exception as e:
            self._logger.error(f"Failed to start node: {e}")
            raise QuantumNetworkError(f"Failed to start node: {e}")
    
    async def stop(self):
        """Stop the quantum node server."""
        if not self._is_running:
            return
        
        self._is_running = False
        
        # Close all channels
        for channel in list(self._channels.values()):
            await channel.deactivate()
        
        # Close server
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        
        self._logger.info(f"Quantum node {self.node_id} stopped")
    
    async def connect(self, remote_node_id: str, host: str, port: int) -> QuantumChannel:
        """
        Connect to a remote quantum node.
        
        Args:
            remote_node_id: ID of the remote node
            host: Remote node host
            port: Remote node port
            
        Returns:
            Established quantum channel
        """
        if remote_node_id in self._channels:
            self._logger.info(f"Already connected to {remote_node_id}")
            return self._channels[remote_node_id]
        
        try:
            # Establish WebSocket connection
            uri = f"ws://{host}:{port}"
            websocket = await websockets.connect(
                uri,
                ping_interval=self.config.heartbeat_interval,
                ping_timeout=self.config.connection_timeout
            )
            
            # Create quantum channel
            channel = QuantumChannel(self.node_id, remote_node_id, websocket)
            await channel.activate()
            
            # Perform authentication
            auth_data = {
                "node_id": self.node_id,
                "public_key": self._public_key.decode() if self._public_key else None,
                "capabilities": self._get_node_capabilities()
            }
            
            if await channel.authenticate(auth_data):
                self._channels[remote_node_id] = channel
                self._authenticated_nodes.add(remote_node_id)
                
                # Store node info
                self._known_nodes[remote_node_id] = NodeInfo(
                    node_id=remote_node_id,
                    host=host,
                    port=port,
                    last_seen=asyncio.get_event_loop().time()
                )
                
                self._logger.info(f"Successfully connected to {remote_node_id}")
                return channel
            else:
                await channel.deactivate()
                raise AuthenticationError(f"Authentication failed with {remote_node_id}")
                
        except Exception as e:
            self._logger.error(f"Failed to connect to {remote_node_id}: {e}")
            raise QuantumNetworkError(f"Failed to connect to {remote_node_id}: {e}")
    
    async def disconnect(self, remote_node_id: str):
        """Disconnect from a remote node."""
        if remote_node_id in self._channels:
            channel = self._channels.pop(remote_node_id)
            await channel.deactivate()
            self._authenticated_nodes.discard(remote_node_id)
            self._logger.info(f"Disconnected from {remote_node_id}")
    
    def get_channel(self, remote_node_id: str) -> Optional[QuantumChannel]:
        """Get quantum channel to a specific node."""
        return self._channels.get(remote_node_id)
    
    def list_connected_nodes(self) -> List[str]:
        """Get list of connected node IDs."""
        return list(self._channels.keys())
    
    async def create_qkd_session(self, remote_node_id: str) -> 'QKDSession':
        """
        Create a Quantum Key Distribution session with a remote node.
        
        Args:
            remote_node_id: ID of the remote node
            
        Returns:
            QKD session object
        """
        from ..protocols.qkd import QKDSession
        
        if remote_node_id not in self._channels:
            raise QuantumNetworkError(f"Not connected to {remote_node_id}")
        
        channel = self._channels[remote_node_id]
        session = QKDSession(self.node_id, remote_node_id, channel)
        
        return session
    
    def register_protocol_handler(self, protocol_name: str, handler: Any):
        """Register a handler for a specific quantum protocol."""
        self._protocol_handlers[protocol_name] = handler
        self._logger.info(f"Registered protocol handler for {protocol_name}")
    
    def _register_message_handler(self, message_type: str, handler):
        """Register a handler for a specific message type."""
        # This would be used by all channels
        for channel in self._channels.values():
            channel.register_message_handler(message_type, handler)
    
    async def _handle_connection(self, websocket: WebSocketServerProtocol, path: str):
        """Handle incoming WebSocket connection."""
        client_host = websocket.remote_address[0] if websocket.remote_address else "unknown"
        self._logger.info(f"New connection from {client_host}")
        
        try:
            # Wait for authentication message
            auth_message = await asyncio.wait_for(websocket.recv(), timeout=30.0)
            message = ChannelMessage.from_json(auth_message)
            
            if message.message_type == "auth_request":
                # Extract remote node ID
                remote_node_id = message.sender
                
                # Create quantum channel
                channel = QuantumChannel(self.node_id, remote_node_id, websocket)
                
                # Store active connection
                self._active_connections[remote_node_id] = websocket
                
                # Handle authentication
                response = await self._handle_authentication_request(message)
                await websocket.send(response.to_json())
                
                if response.payload.get("status") == "authenticated":
                    # Activate channel
                    await channel.activate()
                    self._channels[remote_node_id] = channel
                    self._authenticated_nodes.add(remote_node_id)
                    
                    # Keep connection alive
                    await self._maintain_connection(websocket, remote_node_id)
                else:
                    await websocket.close()
            else:
                self._logger.warning("Expected authentication message")
                await websocket.close()
                
        except asyncio.TimeoutError:
            self._logger.warning("Authentication timeout")
            await websocket.close()
        except Exception as e:
            self._logger.error(f"Error handling connection: {e}")
            await websocket.close()
    
    async def _maintain_connection(self, websocket: WebSocketServerProtocol, remote_node_id: str):
        """Maintain connection with remote node."""
        try:
            async for message in websocket:
                # Messages are handled by the quantum channel
                pass
        except websockets.exceptions.ConnectionClosed:
            self._logger.info(f"Connection closed with {remote_node_id}")
        except Exception as e:
            self._logger.error(f"Connection error with {remote_node_id}: {e}")
        finally:
            # Clean up
            self._active_connections.pop(remote_node_id, None)
            if remote_node_id in self._channels:
                await self.disconnect(remote_node_id)
    
    async def _handle_authentication_request(self, message: ChannelMessage) -> ChannelMessage:
        """Handle authentication request from remote node."""
        try:
            remote_node_id = message.sender
            auth_data = message.payload
            
            # Verify node credentials (simplified)
            if self._verify_node_credentials(remote_node_id, auth_data):
                # Generate shared secret (simplified)
                shared_secret = QuantumCrypto.generate_random_key(32)
                
                # Store node info
                self._known_nodes[remote_node_id] = NodeInfo(
                    node_id=remote_node_id,
                    public_key=auth_data.get("public_key", "").encode() if auth_data.get("public_key") else None,
                    capabilities=auth_data.get("capabilities", []),
                    last_seen=asyncio.get_event_loop().time(),
                    host="unknown",  # Will be updated later
                    port=0
                )
                
                return ChannelMessage(
                    message_id=str(uuid.uuid4()),
                    sender=self.node_id,
                    receiver=remote_node_id,
                    message_type="auth_response",
                    payload={
                        "status": "authenticated",
                        "node_id": self.node_id,
                        "shared_secret": shared_secret.hex(),
                        "capabilities": self._get_node_capabilities()
                    },
                    timestamp=asyncio.get_event_loop().time()
                )
            else:
                return ChannelMessage(
                    message_id=str(uuid.uuid4()),
                    sender=self.node_id,
                    receiver=remote_node_id,
                    message_type="auth_response",
                    payload={"status": "authentication_failed"},
                    timestamp=asyncio.get_event_loop().time()
                )
                
        except Exception as e:
            self._logger.error(f"Authentication error: {e}")
            return ChannelMessage(
                message_id=str(uuid.uuid4()),
                sender=self.node_id,
                receiver=message.sender,
                message_type="auth_response",
                payload={"status": "error", "message": str(e)},
                timestamp=asyncio.get_event_loop().time()
            )
    
    async def _handle_node_discovery(self, message: ChannelMessage) -> ChannelMessage:
        """Handle node discovery request."""
        return ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.node_id,
            receiver=message.sender,
            message_type="node_discovery_response",
            payload={
                "node_id": self.node_id,
                "host": self.host,
                "port": self.port,
                "capabilities": self._get_node_capabilities(),
                "connected_nodes": list(self._channels.keys())
            },
            timestamp=asyncio.get_event_loop().time()
        )
    
    async def _handle_quantum_state_metadata(self, message: ChannelMessage) -> ChannelMessage:
        """Handle quantum state metadata message."""
        state_id = message.payload.get("state_id")
        
        # In a real implementation, this would involve quantum hardware
        # For simulation, we acknowledge receipt
        return ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.node_id,
            receiver=message.sender,
            message_type="quantum_state_metadata_response",
            payload={"status": "received", "state_id": state_id},
            timestamp=asyncio.get_event_loop().time()
        )
    
    def _verify_node_credentials(self, node_id: str, auth_data: Dict[str, Any]) -> bool:
        """Verify authentication credentials of a remote node."""
        # Simplified verification - in practice would check certificates, signatures, etc.
        required_fields = ["node_id", "capabilities"]
        
        for field in required_fields:
            if field not in auth_data:
                return False
        
        # Additional security checks could be added here
        return True
    
    def _get_node_capabilities(self) -> List[str]:
        """Get list of node capabilities."""
        capabilities = ["quantum_communication", "classical_communication"]
        
        if self.config.enable_qkd:
            capabilities.append("qkd")
        if self.config.enable_entanglement_distribution:
            capabilities.append("entanglement_distribution")
        if self.config.enable_error_correction:
            capabilities.append("error_correction")
        
        return capabilities
    
    async def _periodic_tasks(self):
        """Execute periodic maintenance tasks."""
        while self._is_running:
            try:
                # Update node status
                await self._update_node_status()
                
                # Clean up expired resources
                await self._cleanup_expired_resources()
                
                # Health checks
                await self._perform_health_checks()
                
                # Wait before next iteration
                await asyncio.sleep(self.config.heartbeat_interval)
                
            except Exception as e:
                self._logger.error(f"Error in periodic tasks: {e}")
    
    async def _update_node_status(self):
        """Update node status and metrics."""
        # Update internal metrics
        current_time = asyncio.get_event_loop().time()
        
        # Update last seen times for connected nodes
        for node_id in self._channels.keys():
            if node_id in self._known_nodes:
                self._known_nodes[node_id].last_seen = current_time
    
    async def _cleanup_expired_resources(self):
        """Clean up expired quantum resources."""
        current_time = asyncio.get_event_loop().time()
        
        # Clean up old quantum states (simplified)
        expired_states = []
        for state_id in self._quantum_states:
            # In practice, would check actual expiration times
            # This is just a placeholder
            pass
        
        for state_id in expired_states:
            self._quantum_states.pop(state_id, None)
    
    async def _perform_health_checks(self):
        """Perform health checks on connections and resources."""
        # Check channel health
        unhealthy_channels = []
        for node_id, channel in self._channels.items():
            if not channel.is_active:
                unhealthy_channels.append(node_id)
        
        # Reconnect to unhealthy channels if needed
        for node_id in unhealthy_channels:
            if node_id in self._known_nodes:
                node_info = self._known_nodes[node_id]
                try:
                    await self.connect(node_id, node_info.host, node_info.port)
                except Exception as e:
                    self._logger.error(f"Failed to reconnect to {node_id}: {e}")
    
    @property
    def is_running(self) -> bool:
        """Check if the node is running."""
        return self._is_running
    
    def get_node_info(self) -> NodeInfo:
        """Get information about this node."""
        return NodeInfo(
            node_id=self.node_id,
            host=self.host,
            port=self.port,
            public_key=self._public_key,
            capabilities=self._get_node_capabilities(),
            last_seen=asyncio.get_event_loop().time()
        )
