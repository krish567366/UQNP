"""
Quantum communication channels for UQNP
"""
import asyncio
import json
import uuid
from typing import Dict, Any, Optional, List, Callable, Tuple
import websockets
import numpy as np
from dataclasses import dataclass
from .state import QuantumState
from ..utils.errors import QuantumNetworkError, ProtocolError
from ..utils.logger import get_logger
from ..utils.crypto import QuantumCrypto


@dataclass
class ChannelMessage:
    """Message structure for quantum channel communication."""
    
    message_id: str
    sender: str  
    receiver: str
    message_type: str
    payload: Dict[str, Any]
    timestamp: float
    
    def to_json(self) -> str:
        """Serialize message to JSON."""
        return json.dumps({
            'message_id': self.message_id,
            'sender': self.sender,
            'receiver': self.receiver, 
            'message_type': self.message_type,
            'payload': self.payload,
            'timestamp': self.timestamp
        })
    
    @classmethod
    def from_json(cls, json_str: str) -> 'ChannelMessage':
        """Deserialize message from JSON."""
        data = json.loads(json_str)
        return cls(**data)


class QuantumChannel:
    """
    Quantum communication channel between two nodes.
    
    Provides high-level interface for quantum state transmission,
    classical communication, and protocol coordination.
    """
    
    def __init__(self, 
                 local_node_id: str,
                 remote_node_id: str,
                 websocket: Optional[websockets.WebSocketServerProtocol] = None):
        """
        Initialize quantum channel.
        
        Args:
            local_node_id: ID of local node
            remote_node_id: ID of remote node  
            websocket: WebSocket connection for classical communication
        """
        self.local_node_id = local_node_id
        self.remote_node_id = remote_node_id
        self._websocket = websocket
        self._is_authenticated = False
        self._shared_secret: Optional[bytes] = None
        self._message_handlers: Dict[str, Callable] = {}
        self._pending_responses: Dict[str, asyncio.Future] = {}
        self._quantum_states: Dict[str, QuantumState] = {}
        self._logger = get_logger(f"QuantumChannel-{local_node_id}-{remote_node_id}")
        self._is_active = False
        
    async def __aenter__(self):
        """Async context manager entry."""
        await self.activate()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.deactivate()
    
    async def activate(self):
        """Activate the quantum channel."""
        if self._websocket and not self._is_active:
            self._is_active = True
            # Start message listening task
            asyncio.create_task(self._listen_for_messages())
            self._logger.info(f"Quantum channel activated with {self.remote_node_id}")
    
    async def deactivate(self):
        """Deactivate the quantum channel."""
        self._is_active = False
        if self._websocket:
            await self._websocket.close()
        self._logger.info(f"Quantum channel deactivated with {self.remote_node_id}")
    
    def register_message_handler(self, message_type: str, handler: Callable):
        """Register handler for specific message type."""
        self._message_handlers[message_type] = handler
    
    async def authenticate(self, authentication_data: Dict[str, Any]) -> bool:
        """
        Perform mutual authentication with remote node.
        
        Args:
            authentication_data: Authentication credentials/certificates
            
        Returns:
            True if authentication successful
        """
        try:
            # Send authentication request
            auth_message = ChannelMessage(
                message_id=str(uuid.uuid4()),
                sender=self.local_node_id,
                receiver=self.remote_node_id,
                message_type="auth_request", 
                payload=authentication_data,
                timestamp=asyncio.get_event_loop().time()
            )
            
            response = await self._send_and_wait_for_response(auth_message, timeout=30.0)
            
            if response.payload.get("status") == "authenticated":
                self._is_authenticated = True
                self._shared_secret = response.payload.get("shared_secret", b"").encode()
                self._logger.info(f"Authentication successful with {self.remote_node_id}")
                return True
            else:
                self._logger.warning(f"Authentication failed with {self.remote_node_id}")
                return False
                
        except Exception as e:
            self._logger.error(f"Authentication error: {e}")
            return False
    
    async def send_quantum_state(self, 
                                state: QuantumState, 
                                state_id: Optional[str] = None) -> str:
        """
        Send quantum state to remote node.
        
        Args:
            state: Quantum state to send
            state_id: Optional identifier for the state
            
        Returns:
            State identifier
        """
        if not self._is_authenticated:
            raise QuantumNetworkError("Channel not authenticated")
        
        if state_id is None:
            state_id = str(uuid.uuid4())
        
        # Store state locally (in real implementation, this would involve
        # actual quantum hardware operations)
        self._quantum_states[state_id] = state
        
        # Send state metadata to remote node
        metadata_message = ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.local_node_id,
            receiver=self.remote_node_id,
            message_type="quantum_state_metadata",
            payload={
                "state_id": state_id,
                "num_qubits": state.num_qubits,
                "state_type": "general",  # Could be "bell_state", "ghz_state", etc.
                "fidelity": 1.0  # Initial fidelity
            },
            timestamp=asyncio.get_event_loop().time()
        )
        
        response = await self._send_and_wait_for_response(metadata_message)
        
        if response.payload.get("status") != "received":
            raise QuantumNetworkError("Failed to send quantum state")
        
        self._logger.info(f"Quantum state {state_id} sent to {self.remote_node_id}")
        return state_id
    
    async def receive_quantum_state(self, state_id: str) -> QuantumState:
        """
        Receive quantum state from remote node.
        
        Args:
            state_id: Identifier of the state to receive
            
        Returns:
            Received quantum state
        """
        if not self._is_authenticated:
            raise QuantumNetworkError("Channel not authenticated")
        
        # In a real implementation, this would involve quantum hardware operations
        # For simulation, we'll retrieve from stored states
        if state_id not in self._quantum_states:
            # Request state from remote node
            request_message = ChannelMessage(
                message_id=str(uuid.uuid4()),
                sender=self.local_node_id,
                receiver=self.remote_node_id,
                message_type="quantum_state_request",
                payload={"state_id": state_id},
                timestamp=asyncio.get_event_loop().time()
            )
            
            response = await self._send_and_wait_for_response(request_message)
            
            if "state_data" in response.payload:
                state = QuantumState.from_dict(response.payload["state_data"])
                self._quantum_states[state_id] = state
            else:
                raise QuantumNetworkError(f"Could not retrieve quantum state {state_id}")
        
        self._logger.info(f"Quantum state {state_id} received from {self.remote_node_id}")
        return self._quantum_states[state_id]
    
    async def quantum_teleport(self, message_state: QuantumState) -> QuantumState:
        """
        Perform quantum teleportation protocol.
        
        Args:
            message_state: Quantum state to teleport
            
        Returns:
            Reconstructed state at receiver
        """
        if not self._is_authenticated:
            raise QuantumNetworkError("Channel not authenticated")
        
        # Create Bell pair for teleportation
        bell_state = QuantumState.bell_state("phi_plus")
        
        # Send half of Bell pair to remote node
        bell_id = await self.send_quantum_state(bell_state, f"bell_half_{uuid.uuid4()}")
        
        # Perform Bell measurement on message state and local Bell half
        # (This is simplified - real implementation would use proper quantum circuits)
        measurement_results, _ = message_state.measure()
        
        # Send classical measurement results
        classical_message = ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.local_node_id,
            receiver=self.remote_node_id,
            message_type="teleportation_data",
            payload={
                "bell_id": bell_id,
                "measurement_results": measurement_results,
                "correction_operations": self._calculate_correction_operations(measurement_results)
            },
            timestamp=asyncio.get_event_loop().time()
        )
        
        response = await self._send_and_wait_for_response(classical_message)
        
        if response.payload.get("status") == "teleportation_complete":
            # Return the reconstructed state (simulation)
            reconstructed_state = message_state  # In simulation, perfect teleportation
            self._logger.info("Quantum teleportation completed successfully")
            return reconstructed_state
        else:
            raise ProtocolError("Quantum teleportation failed")
    
    def _calculate_correction_operations(self, measurement_results: List[int]) -> List[str]:
        """Calculate correction operations based on Bell measurement results."""
        operations = []
        
        # Standard teleportation correction table
        if measurement_results[0] == 1:
            operations.append("pauli_z")
        if measurement_results[1] == 1:
            operations.append("pauli_x")
        
        return operations
    
    async def establish_entanglement(self, 
                                   entanglement_type: str = "bell_state",
                                   fidelity_threshold: float = 0.95) -> Tuple[str, str]:
        """
        Establish entangled state between nodes.
        
        Args:
            entanglement_type: Type of entanglement to establish
            fidelity_threshold: Minimum acceptable fidelity
            
        Returns:
            Tuple of (local_state_id, remote_state_id)
        """
        if not self._is_authenticated:
            raise QuantumNetworkError("Channel not authenticated")
        
        # Generate entangled state
        if entanglement_type == "bell_state":
            entangled_state = QuantumState.bell_state("phi_plus")
        else:
            raise ValueError(f"Unsupported entanglement type: {entanglement_type}")
        
        # Generate unique IDs for the entangled pair
        local_state_id = f"entangled_local_{uuid.uuid4()}"
        remote_state_id = f"entangled_remote_{uuid.uuid4()}"
        
        # Store local half
        self._quantum_states[local_state_id] = entangled_state
        
        # Negotiate entanglement with remote node
        entanglement_message = ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.local_node_id,
            receiver=self.remote_node_id,
            message_type="entanglement_request",
            payload={
                "entanglement_type": entanglement_type,
                "local_state_id": local_state_id,
                "remote_state_id": remote_state_id,
                "fidelity_threshold": fidelity_threshold
            },
            timestamp=asyncio.get_event_loop().time()
        )
        
        response = await self._send_and_wait_for_response(entanglement_message)
        
        if response.payload.get("status") == "entanglement_established":
            self._logger.info(f"Entanglement established: {local_state_id} <-> {remote_state_id}")
            return local_state_id, remote_state_id
        else:
            raise ProtocolError("Failed to establish entanglement")
    
    async def send_classical_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Send classical message and wait for response.
        
        Args:
            message: Message payload
            
        Returns:
            Response payload
        """
        if not self._websocket:
            raise QuantumNetworkError("No classical communication channel available")
        
        msg = ChannelMessage(
            message_id=str(uuid.uuid4()),
            sender=self.local_node_id,
            receiver=self.remote_node_id,
            message_type="classical_message",
            payload=message,
            timestamp=asyncio.get_event_loop().time()
        )
        
        response = await self._send_and_wait_for_response(msg)
        return response.payload
    
    async def _send_and_wait_for_response(self, 
                                        message: ChannelMessage,
                                        timeout: float = 30.0) -> ChannelMessage:
        """Send message and wait for response."""
        if not self._websocket:
            raise QuantumNetworkError("No communication channel available")
        
        # Create future for response
        response_future = asyncio.Future()
        self._pending_responses[message.message_id] = response_future
        
        try:
            # Send message
            await self._websocket.send(message.to_json())
            
            # Wait for response
            response = await asyncio.wait_for(response_future, timeout=timeout)
            return response
            
        except asyncio.TimeoutError:
            raise QuantumNetworkError(f"Timeout waiting for response to {message.message_type}")
        finally:
            # Clean up
            self._pending_responses.pop(message.message_id, None)
    
    async def _listen_for_messages(self):
        """Listen for incoming messages on the channel."""
        if not self._websocket:
            return
        
        try:
            async for raw_message in self._websocket:
                try:
                    message = ChannelMessage.from_json(raw_message)
                    await self._handle_message(message)
                except Exception as e:
                    self._logger.error(f"Error handling message: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            self._logger.info(f"Connection closed with {self.remote_node_id}")
        except Exception as e:
            self._logger.error(f"Error in message listener: {e}")
    
    async def _handle_message(self, message: ChannelMessage):
        """Handle incoming message."""
        # Check if this is a response to a pending request
        if message.message_id in self._pending_responses:
            future = self._pending_responses[message.message_id]
            if not future.done():
                future.set_result(message)
            return
        
        # Handle different message types
        if message.message_type in self._message_handlers:
            try:
                response = await self._message_handlers[message.message_type](message)
                if response:
                    await self._websocket.send(response.to_json())
            except Exception as e:
                self._logger.error(f"Error in message handler: {e}")
        else:
            self._logger.warning(f"Unhandled message type: {message.message_type}")
    
    @property
    def is_authenticated(self) -> bool:
        """Check if channel is authenticated."""
        return self._is_authenticated
    
    @property
    def is_active(self) -> bool:
        """Check if channel is active."""
        return self._is_active
