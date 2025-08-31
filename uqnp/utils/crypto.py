"""
Cryptographic utilities for UQNP
"""
import secrets
import hashlib
from typing import List, Tuple, Optional
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import numpy as np


class QuantumCrypto:
    """Cryptographic utilities for quantum network protocols."""
    
    @staticmethod
    def generate_random_key(length: int) -> bytes:
        """Generate a cryptographically secure random key."""
        return secrets.token_bytes(length)
    
    @staticmethod
    def hash_data(data: bytes, algorithm: str = "sha256") -> bytes:
        """Hash data using specified algorithm."""
        if algorithm.lower() == "sha256":
            return hashlib.sha256(data).digest()
        elif algorithm.lower() == "sha512":
            return hashlib.sha512(data).digest()
        else:
            raise ValueError(f"Unsupported hash algorithm: {algorithm}")
    
    @staticmethod
    def derive_key(shared_secret: bytes, salt: bytes, length: int = 32) -> bytes:
        """Derive a key from shared secret using HKDF."""
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=length,
            salt=salt,
            info=b'UQNP-key-derivation',
        )
        return hkdf.derive(shared_secret)
    
    @staticmethod
    def aes_encrypt(data: bytes, key: bytes) -> Tuple[bytes, bytes]:
        """Encrypt data using AES-GCM."""
        iv = secrets.token_bytes(12)  # 96-bit IV for GCM
        cipher = Cipher(algorithms.AES(key), modes.GCM(iv))
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(data) + encryptor.finalize()
        return ciphertext + encryptor.tag, iv
    
    @staticmethod
    def aes_decrypt(ciphertext_with_tag: bytes, key: bytes, iv: bytes) -> bytes:
        """Decrypt data using AES-GCM."""
        ciphertext = ciphertext_with_tag[:-16]
        tag = ciphertext_with_tag[-16:]
        cipher = Cipher(algorithms.AES(key), modes.GCM(iv, tag))
        decryptor = cipher.decryptor()
        return decryptor.update(ciphertext) + decryptor.finalize()
    
    @staticmethod
    def generate_rsa_keys(key_size: int = 2048) -> Tuple[bytes, bytes]:
        """Generate RSA public/private key pair."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
        )
        
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        public_key = private_key.public_key()
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        return public_pem, private_pem
    
    @staticmethod
    def xor_arrays(a: List[int], b: List[int]) -> List[int]:
        """XOR two arrays element-wise."""
        if len(a) != len(b):
            raise ValueError("Arrays must have the same length")
        return [x ^ y for x, y in zip(a, b)]
    
    @staticmethod
    def calculate_quantum_ber(sent_bits: List[int], received_bits: List[int]) -> float:
        """Calculate quantum bit error rate between sent and received bits."""
        if len(sent_bits) != len(received_bits):
            raise ValueError("Bit arrays must have the same length")
        
        errors = sum(1 for s, r in zip(sent_bits, received_bits) if s != r)
        return errors / len(sent_bits) if sent_bits else 0.0
    
    @staticmethod
    def privacy_amplification(raw_key: List[int], error_rate: float) -> List[int]:
        """
        Perform privacy amplification on raw key material.
        This is a simplified implementation for demonstration.
        """
        if error_rate <= 0:
            return raw_key
        
        # Calculate how much key material to extract based on error rate
        # Using Shannon's entropy bound
        key_length = len(raw_key)
        secure_length = max(1, int(key_length * (1 - 2 * error_rate)))
        
        # Simple hash-based extraction (in practice, use universal hash families)
        raw_bytes = bytes(raw_key)
        hash_output = hashlib.sha256(raw_bytes).digest()
        
        # Convert to bits and truncate
        secure_bits = []
        for byte in hash_output[:secure_length // 8 + 1]:
            for i in range(8):
                if len(secure_bits) < secure_length:
                    secure_bits.append((byte >> i) & 1)
        
        return secure_bits[:secure_length]
