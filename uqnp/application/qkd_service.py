"""
High-level QKD service for UQNP applications
"""
import asyncio
import uuid
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from enum import Enum

from ..protocols.qkd import QKDSession, QKDProtocolType, QKDParameters
from ..core.node import QuantumNode
from ..core.channel import QuantumChannel
from ..utils.errors import QuantumNetworkError, CryptographicError
from ..utils.crypto import QuantumCrypto
from ..utils.logger import get_logger


class QKDServiceStatus(Enum):
    """QKD service status."""
    IDLE = "idle"
    ESTABLISHING = "establishing"
    ACTIVE = "active"
    KEY_GENERATION = "key_generation"
    ERROR = "error"


@dataclass
class QKDKeystore:
    """Secure keystore for QKD keys."""
    
    key_id: str
    remote_node: str
    key_data: bytes
    key_length: int
    generation_time: float
    expiry_time: Optional[float] = None
    usage_count: int = 0
    max_usage: Optional[int] = None
    
    def is_expired(self) -> bool:
        """Check if key has expired."""
        if self.expiry_time:
            return asyncio.get_event_loop().time() > self.expiry_time
        if self.max_usage:
            return self.usage_count >= self.max_usage
        return False
    
    def use_key(self) -> bytes:
        """Use the key and increment usage counter."""
        if self.is_expired():
            raise CryptographicError("Key has expired")
        
        self.usage_count += 1
        return self.key_data


@dataclass
class QKDServiceConfig:
    """Configuration for QKD service."""
    
    auto_key_generation: bool = True
    key_refresh_interval: float = 3600.0  # 1 hour
    min_key_pool_size: int = 5
    max_key_pool_size: int = 50
    default_key_length: int = 256
    key_expiry_time: float = 7200.0  # 2 hours
    max_key_usage: int = 100
    enable_key_authentication: bool = True


class QKDService:
    """
    High-level Quantum Key Distribution service.
    
    Provides convenient API for quantum key generation, management,
    and secure communication using QKD protocols.
    """
    
    def __init__(self, 
                 node: QuantumNode,
                 config: Optional[QKDServiceConfig] = None):
        """
        Initialize QKD service.
        
        Args:
            node: Quantum node to use for QKD
            config: Service configuration
        """
        self.node = node
        self.config = config or QKDServiceConfig()
        
        # Service state
        self._status = QKDServiceStatus.IDLE
        self._active_sessions: Dict[str, QKDSession] = {}
        self._key_stores: Dict[str, List[QKDKeystore]] = {}
        self._service_callbacks: Dict[str, List[Callable]] = {}
        
        # Background tasks
        self._background_tasks: List[asyncio.Task] = []
        self._is_running = False
        
        self._logger = get_logger(f"QKDService-{node.node_id}")
    
    async def start_service(self):
        """Start the QKD service."""
        if self._is_running:
            return
        
        self._is_running = True
        self._status = QKDServiceStatus.IDLE
        
        # Start background tasks
        if self.config.auto_key_generation:
            task = asyncio.create_task(self._auto_key_generation_loop())
            self._background_tasks.append(task)
        
        task = asyncio.create_task(self._key_maintenance_loop())
        self._background_tasks.append(task)
        
        self._logger.info("QKD service started")
    
    async def stop_service(self):
        """Stop the QKD service."""
        if not self._is_running:
            return
        
        self._is_running = False
        
        # Cancel background tasks
        for task in self._background_tasks:
            task.cancel()
        
        if self._background_tasks:
            await asyncio.gather(*self._background_tasks, return_exceptions=True)
        
        self._background_tasks.clear()
        
        # Close active sessions
        for session in list(self._active_sessions.values()):
            # Sessions don't have a close method in our implementation
            pass
        self._active_sessions.clear()
        
        self._status = QKDServiceStatus.IDLE
        self._logger.info("QKD service stopped")
    
    async def generate_shared_key(self, 
                                remote_node_id: str,
                                key_length: int = 256,
                                protocol: QKDProtocolType = QKDProtocolType.BB84) -> str:
        """
        Generate shared secret key with remote node.
        
        Args:
            remote_node_id: ID of remote node
            key_length: Desired key length in bits
            protocol: QKD protocol to use
            
        Returns:
            Key ID for accessing the generated key
        """
        if remote_node_id not in self.node.list_connected_nodes():
            raise QuantumNetworkError(f"Not connected to {remote_node_id}")
        
        self._status = QKDServiceStatus.ESTABLISHING
        
        try:
            # Get quantum channel
            channel = self.node.get_channel(remote_node_id)
            if not channel:
                raise QuantumNetworkError(f"No quantum channel to {remote_node_id}")
            
            # Create QKD session
            session = QKDSession(
                local_node_id=self.node.node_id,
                remote_node_id=remote_node_id,
                channel=channel,
                protocol_type=protocol,
                parameters=QKDParameters(key_length=key_length)
            )
            
            self._active_sessions[f"{remote_node_id}_{session.session_id}"] = session
            self._status = QKDServiceStatus.KEY_GENERATION
            
            # Generate key
            key_data = await session.generate_key(key_length)
            
            # Create keystore entry
            key_id = str(uuid.uuid4())
            keystore = QKDKeystore(
                key_id=key_id,
                remote_node=remote_node_id,
                key_data=key_data,
                key_length=len(key_data) * 8,
                generation_time=asyncio.get_event_loop().time(),
                expiry_time=asyncio.get_event_loop().time() + self.config.key_expiry_time,
                max_usage=self.config.max_key_usage
            )
            
            # Store key
            if remote_node_id not in self._key_stores:
                self._key_stores[remote_node_id] = []
            self._key_stores[remote_node_id].append(keystore)
            
            self._status = QKDServiceStatus.ACTIVE
            self._logger.info(f"Generated {key_length}-bit key {key_id} with {remote_node_id}")
            
            # Trigger callbacks
            await self._trigger_callbacks("key_generated", {
                "key_id": key_id,
                "remote_node": remote_node_id,
                "key_length": key_length,
                "protocol": protocol.value
            })
            
            return key_id
            
        except Exception as e:
            self._status = QKDServiceStatus.ERROR
            self._logger.error(f"Key generation failed: {e}")
            raise CryptographicError(f"Key generation failed: {e}")
    
    async def get_shared_key(self, remote_node_id: str, key_length: Optional[int] = None) -> Optional[str]:
        """
        Get existing shared key or generate new one.
        
        Args:
            remote_node_id: ID of remote node
            key_length: Required key length (optional)
            
        Returns:
            Key ID or None if no suitable key available
        """
        # Check existing keys
        if remote_node_id in self._key_stores:
            for keystore in self._key_stores[remote_node_id]:
                if not keystore.is_expired():
                    if not key_length or keystore.key_length >= key_length:
                        return keystore.key_id
        
        # Generate new key if auto-generation is enabled
        if self.config.auto_key_generation:
            target_length = key_length or self.config.default_key_length
            return await self.generate_shared_key(remote_node_id, target_length)
        
        return None
    
    def use_key(self, key_id: str) -> bytes:
        """
        Use a shared key for encryption/decryption.
        
        Args:
            key_id: Key identifier
            
        Returns:
            Key data
        """
        # Find key in all stores
        for node_keys in self._key_stores.values():
            for keystore in node_keys:
                if keystore.key_id == key_id:
                    return keystore.use_key()
        
        raise CryptographicError(f"Key {key_id} not found")
    
    def get_key_info(self, key_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a key."""
        for node_keys in self._key_stores.values():
            for keystore in node_keys:
                if keystore.key_id == key_id:
                    return {
                        "key_id": keystore.key_id,
                        "remote_node": keystore.remote_node,
                        "key_length": keystore.key_length,
                        "generation_time": keystore.generation_time,
                        "expiry_time": keystore.expiry_time,
                        "usage_count": keystore.usage_count,
                        "max_usage": keystore.max_usage,
                        "is_expired": keystore.is_expired()
                    }
        return None
    
    async def encrypt_message(self, message: bytes, remote_node_id: str) -> Dict[str, Any]:
        """
        Encrypt message using QKD key.
        
        Args:
            message: Message to encrypt
            remote_node_id: Recipient node ID
            
        Returns:
            Encrypted message package
        """
        key_id = await self.get_shared_key(remote_node_id)
        if not key_id:
            raise CryptographicError(f"No shared key available for {remote_node_id}")
        
        key_data = self.use_key(key_id)
        
        # Encrypt using AES-GCM with QKD key
        ciphertext, iv = QuantumCrypto.aes_encrypt(message, key_data[:32])  # Use first 32 bytes
        
        return {
            "ciphertext": ciphertext,
            "iv": iv,
            "key_id": key_id,
            "sender": self.node.node_id,
            "recipient": remote_node_id
        }
    
    async def decrypt_message(self, encrypted_package: Dict[str, Any]) -> bytes:
        """
        Decrypt message using QKD key.
        
        Args:
            encrypted_package: Encrypted message package
            
        Returns:
            Decrypted message
        """
        key_id = encrypted_package["key_id"]
        key_data = self.use_key(key_id)
        
        # Decrypt using AES-GCM
        plaintext = QuantumCrypto.aes_decrypt(
            encrypted_package["ciphertext"],
            key_data[:32],  # Use first 32 bytes
            encrypted_package["iv"]
        )
        
        return plaintext
    
    def register_callback(self, event_type: str, callback: Callable):
        """Register callback for service events."""
        if event_type not in self._service_callbacks:
            self._service_callbacks[event_type] = []
        self._service_callbacks[event_type].append(callback)
    
    async def _trigger_callbacks(self, event_type: str, data: Any):
        """Trigger callbacks for an event."""
        if event_type in self._service_callbacks:
            for callback in self._service_callbacks[event_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(data)
                    else:
                        callback(data)
                except Exception as e:
                    self._logger.error(f"Callback error: {e}")
    
    async def _auto_key_generation_loop(self):
        """Background task for automatic key generation."""
        while self._is_running:
            try:
                # Check key pools for connected nodes
                connected_nodes = self.node.list_connected_nodes()
                
                for remote_node_id in connected_nodes:
                    if remote_node_id not in self._key_stores:
                        self._key_stores[remote_node_id] = []
                    
                    # Count valid keys
                    valid_keys = [
                        k for k in self._key_stores[remote_node_id]
                        if not k.is_expired()
                    ]
                    
                    # Generate more keys if needed
                    if len(valid_keys) < self.config.min_key_pool_size:
                        keys_to_generate = self.config.min_key_pool_size - len(valid_keys)
                        
                        for _ in range(keys_to_generate):
                            try:
                                await self.generate_shared_key(
                                    remote_node_id,
                                    self.config.default_key_length
                                )
                                # Space out key generation
                                await asyncio.sleep(1.0)
                            except Exception as e:
                                self._logger.warning(f"Auto key generation failed for {remote_node_id}: {e}")
                                break
                
                # Wait before next check
                await asyncio.sleep(self.config.key_refresh_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error(f"Error in auto key generation: {e}")
                await asyncio.sleep(30)  # Wait before retrying
    
    async def _key_maintenance_loop(self):
        """Background task for key maintenance."""
        while self._is_running:
            try:
                # Clean up expired keys
                for remote_node_id in list(self._key_stores.keys()):
                    valid_keys = []
                    expired_count = 0
                    
                    for keystore in self._key_stores[remote_node_id]:
                        if keystore.is_expired():
                            expired_count += 1
                        else:
                            valid_keys.append(keystore)
                    
                    self._key_stores[remote_node_id] = valid_keys
                    
                    if expired_count > 0:
                        self._logger.info(f"Cleaned up {expired_count} expired keys for {remote_node_id}")
                    
                    # Limit key pool size
                    if len(valid_keys) > self.config.max_key_pool_size:
                        # Remove oldest keys
                        valid_keys.sort(key=lambda k: k.generation_time)
                        excess = len(valid_keys) - self.config.max_key_pool_size
                        self._key_stores[remote_node_id] = valid_keys[excess:]
                
                # Wait before next maintenance cycle
                await asyncio.sleep(300)  # 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error(f"Error in key maintenance: {e}")
                await asyncio.sleep(60)
    
    def get_service_statistics(self) -> Dict[str, Any]:
        """Get QKD service statistics."""
        total_keys = sum(len(keys) for keys in self._key_stores.values())
        valid_keys = sum(
            len([k for k in keys if not k.is_expired()])
            for keys in self._key_stores.values()
        )
        
        return {
            "status": self._status.value,
            "active_sessions": len(self._active_sessions),
            "connected_nodes": len(self._key_stores),
            "total_keys": total_keys,
            "valid_keys": valid_keys,
            "expired_keys": total_keys - valid_keys,
            "key_stores": {
                node: len([k for k in keys if not k.is_expired()])
                for node, keys in self._key_stores.items()
            }
        }
    
    @property
    def status(self) -> QKDServiceStatus:
        """Get current service status."""
        return self._status
