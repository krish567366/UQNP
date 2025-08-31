"""
Quantum transport protocols for reliable quantum state delivery
"""
import asyncio
import uuid
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from enum import Enum
import time

from ..core.state import QuantumState
from ..utils.errors import ProtocolError, QuantumNetworkError
from ..utils.logger import get_logger


class TransportProtocol(Enum):
    """Types of quantum transport protocols."""
    UNRELIABLE = "unreliable"
    RELIABLE = "reliable"
    ORDERED = "ordered"
    ERROR_CORRECTED = "error_corrected"


@dataclass
class QuantumPacket:
    """Quantum packet for transport layer."""
    
    packet_id: str
    source: str
    destination: str
    sequence_number: int
    state_id: str
    payload_type: str
    timestamp: float
    timeout: float
    retransmit_count: int = 0
    acknowledged: bool = False
    
    def is_expired(self) -> bool:
        """Check if packet has expired."""
        return time.time() > self.timestamp + self.timeout


@dataclass
class TransportSession:
    """Transport session between two nodes."""
    
    session_id: str
    local_node: str
    remote_node: str
    protocol: TransportProtocol
    state: str = "CLOSED"
    sequence_number: int = 0
    expected_sequence: int = 0
    window_size: int = 10
    timeout: float = 5.0
    max_retransmits: int = 3


class QuantumTransport:
    """
    Base quantum transport protocol providing end-to-end delivery
    of quantum states with various reliability guarantees.
    """
    
    def __init__(self, node_id: str):
        """
        Initialize quantum transport.
        
        Args:
            node_id: ID of the local node
        """
        self.node_id = node_id
        self._sessions: Dict[str, TransportSession] = {}
        self._pending_packets: Dict[str, QuantumPacket] = {}
        self._received_packets: Dict[str, QuantumPacket] = {}
        self._packet_handlers: Dict[str, Callable] = {}
        self._logger = get_logger(f"QuantumTransport-{node_id}")
        
        # Transport statistics
        self._packets_sent = 0
        self._packets_received = 0
        self._packets_lost = 0
        self._retransmissions = 0
    
    async def create_session(self, 
                           remote_node: str, 
                           protocol: TransportProtocol = TransportProtocol.RELIABLE) -> str:
        """
        Create transport session with remote node.
        
        Args:
            remote_node: Remote node ID
            protocol: Transport protocol type
            
        Returns:
            Session ID
        """
        session_id = f"session_{self.node_id}_{remote_node}_{uuid.uuid4().hex[:8]}"
        
        session = TransportSession(
            session_id=session_id,
            local_node=self.node_id,
            remote_node=remote_node,
            protocol=protocol,
            state="ESTABLISHING"
        )
        
        self._sessions[session_id] = session
        
        # Establish session (simplified handshake)
        await self._establish_session(session)
        
        self._logger.info(f"Created transport session {session_id} with {remote_node}")
        return session_id
    
    async def close_session(self, session_id: str):
        """Close transport session."""
        if session_id in self._sessions:
            session = self._sessions[session_id]
            session.state = "CLOSING"
            
            # Clean up pending packets for this session
            to_remove = [
                packet_id for packet_id, packet in self._pending_packets.items()
                if packet.source == session.local_node and packet.destination == session.remote_node
            ]
            
            for packet_id in to_remove:
                del self._pending_packets[packet_id]
            
            session.state = "CLOSED"
            del self._sessions[session_id]
            
            self._logger.info(f"Closed transport session {session_id}")
    
    async def send_quantum_state(self, 
                                session_id: str, 
                                state: QuantumState,
                                state_id: str) -> bool:
        """
        Send quantum state using transport protocol.
        
        Args:
            session_id: Transport session ID
            state: Quantum state to send
            state_id: State identifier
            
        Returns:
            True if successfully sent
        """
        if session_id not in self._sessions:
            raise ProtocolError(f"Session {session_id} not found")
        
        session = self._sessions[session_id]
        
        if session.state != "ESTABLISHED":
            raise ProtocolError(f"Session {session_id} not established")
        
        # Create quantum packet
        packet = QuantumPacket(
            packet_id=str(uuid.uuid4()),
            source=session.local_node,
            destination=session.remote_node,
            sequence_number=session.sequence_number,
            state_id=state_id,
            payload_type="quantum_state",
            timestamp=time.time(),
            timeout=session.timeout
        )
        
        session.sequence_number += 1
        
        # Send based on protocol type
        if session.protocol == TransportProtocol.UNRELIABLE:
            return await self._send_unreliable(packet, state)
        elif session.protocol == TransportProtocol.RELIABLE:
            return await self._send_reliable(packet, state)
        elif session.protocol == TransportProtocol.ORDERED:
            return await self._send_ordered(packet, state)
        else:
            raise ProtocolError(f"Unsupported transport protocol: {session.protocol}")
    
    async def receive_quantum_state(self, session_id: str, timeout: float = 10.0) -> QuantumState:
        """
        Receive quantum state from transport session.
        
        Args:
            session_id: Transport session ID
            timeout: Receive timeout
            
        Returns:
            Received quantum state
        """
        if session_id not in self._sessions:
            raise ProtocolError(f"Session {session_id} not found")
        
        session = self._sessions[session_id]
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            # Check for received packets
            for packet_id, packet in list(self._received_packets.items()):
                if (packet.destination == session.local_node and 
                    packet.source == session.remote_node):
                    
                    # Handle based on protocol
                    if session.protocol == TransportProtocol.ORDERED:
                        if packet.sequence_number == session.expected_sequence:
                            session.expected_sequence += 1
                            del self._received_packets[packet_id]
                            
                            # Retrieve quantum state (simulation)
                            state = QuantumState.random_qubit()  # Placeholder
                            return state
                    else:
                        del self._received_packets[packet_id]
                        
                        # Retrieve quantum state (simulation)
                        state = QuantumState.random_qubit()  # Placeholder
                        return state
            
            await asyncio.sleep(0.1)
        
        raise ProtocolError("Timeout waiting for quantum state")
    
    async def _establish_session(self, session: TransportSession):
        """Establish transport session with handshake."""
        # Simplified session establishment
        session.state = "ESTABLISHED"
    
    async def _send_unreliable(self, packet: QuantumPacket, state: QuantumState) -> bool:
        """Send packet with unreliable transport (fire and forget)."""
        # Simulate packet transmission
        self._packets_sent += 1
        
        # Simulate packet loss
        import random
        if random.random() < 0.05:  # 5% packet loss
            self._packets_lost += 1
            return False
        
        self._logger.info(f"Sent unreliable packet {packet.packet_id}")
        return True
    
    async def _send_reliable(self, packet: QuantumPacket, state: QuantumState) -> bool:
        """Send packet with reliable transport (acknowledgment based)."""
        self._pending_packets[packet.packet_id] = packet
        max_attempts = 3
        
        for attempt in range(max_attempts):
            # Send packet
            self._packets_sent += 1
            
            # Wait for acknowledgment
            ack_received = await self._wait_for_acknowledgment(packet.packet_id, packet.timeout)
            
            if ack_received:
                del self._pending_packets[packet.packet_id]
                self._logger.info(f"Reliable packet {packet.packet_id} acknowledged")
                return True
            else:
                self._retransmissions += 1
                packet.retransmit_count += 1
                self._logger.warning(f"Retransmitting packet {packet.packet_id} (attempt {attempt + 1})")
        
        # Failed after max attempts
        del self._pending_packets[packet.packet_id]
        self._logger.error(f"Failed to send reliable packet {packet.packet_id}")
        return False
    
    async def _send_ordered(self, packet: QuantumPacket, state: QuantumState) -> bool:
        """Send packet with ordered delivery guarantee."""
        # Implement ordered delivery using sequence numbers
        return await self._send_reliable(packet, state)
    
    async def _wait_for_acknowledgment(self, packet_id: str, timeout: float) -> bool:
        """Wait for packet acknowledgment."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if packet_id in self._pending_packets:
                packet = self._pending_packets[packet_id]
                if packet.acknowledged:
                    return True
            else:
                return True  # Packet was acknowledged and removed
            
            await asyncio.sleep(0.1)
        
        return False
    
    def process_acknowledgment(self, packet_id: str):
        """Process acknowledgment for sent packet."""
        if packet_id in self._pending_packets:
            self._pending_packets[packet_id].acknowledged = True
    
    def process_received_packet(self, packet: QuantumPacket):
        """Process received packet."""
        self._packets_received += 1
        self._received_packets[packet.packet_id] = packet
        
        # Send acknowledgment for reliable protocols
        session = None
        for s in self._sessions.values():
            if s.remote_node == packet.source and s.local_node == packet.destination:
                session = s
                break
        
        if session and session.protocol in [TransportProtocol.RELIABLE, TransportProtocol.ORDERED]:
            # Send ACK (simplified)
            self._logger.info(f"Sending ACK for packet {packet.packet_id}")
    
    def get_transport_statistics(self) -> Dict[str, Any]:
        """Get transport layer statistics."""
        return {
            "packets_sent": self._packets_sent,
            "packets_received": self._packets_received,
            "packets_lost": self._packets_lost,
            "retransmissions": self._retransmissions,
            "active_sessions": len([s for s in self._sessions.values() if s.state == "ESTABLISHED"]),
            "pending_packets": len(self._pending_packets),
            "packet_loss_rate": self._packets_lost / max(self._packets_sent, 1)
        }


class ReliableQuantumTransport(QuantumTransport):
    """
    Reliable quantum transport with error correction and flow control.
    
    Provides guaranteed delivery of quantum states with error detection
    and correction capabilities.
    """
    
    def __init__(self, node_id: str):
        super().__init__(node_id)
        self._congestion_window = 1
        self._ssthresh = 16
        self._duplicate_acks = {}
        self._rtt_measurements = []
        self._estimated_rtt = 1.0
        self._dev_rtt = 0.5
    
    async def send_quantum_state(self, 
                                session_id: str, 
                                state: QuantumState,
                                state_id: str) -> bool:
        """Send quantum state with congestion control."""
        # Implement congestion control
        await self._congestion_control()
        
        # Send using base implementation
        success = await super().send_quantum_state(session_id, state, state_id)
        
        if success:
            # Update congestion window (simplified congestion avoidance)
            if self._congestion_window < self._ssthresh:
                self._congestion_window += 1  # Slow start
            else:
                self._congestion_window += 1 / self._congestion_window  # Congestion avoidance
        else:
            # Packet loss detected - reduce congestion window
            self._ssthresh = max(self._congestion_window // 2, 1)
            self._congestion_window = 1
        
        return success
    
    async def _congestion_control(self):
        """Implement congestion control mechanism."""
        # Wait if congestion window is full
        while len(self._pending_packets) >= self._congestion_window:
            await asyncio.sleep(0.1)
    
    def update_rtt_measurement(self, rtt: float):
        """Update Round-Trip Time measurements."""
        self._rtt_measurements.append(rtt)
        
        # Keep only recent measurements
        if len(self._rtt_measurements) > 10:
            self._rtt_measurements.pop(0)
        
        # Update estimated RTT using exponential moving average
        alpha = 0.125
        self._estimated_rtt = (1 - alpha) * self._estimated_rtt + alpha * rtt
        
        # Update RTT deviation
        beta = 0.25
        self._dev_rtt = (1 - beta) * self._dev_rtt + beta * abs(rtt - self._estimated_rtt)
    
    def get_timeout_value(self) -> float:
        """Calculate adaptive timeout value."""
        return self._estimated_rtt + 4 * self._dev_rtt
    
    async def _send_reliable(self, packet: QuantumPacket, state: QuantumState) -> bool:
        """Enhanced reliable sending with adaptive timeout."""
        packet.timeout = self.get_timeout_value()
        return await super()._send_reliable(packet, state)
