"""
Example: Basic Quantum Key Distribution

This example demonstrates how to set up two quantum nodes
and perform QKD to generate shared secret keys.
"""
import asyncio
import uqnp

async def main():
    """Run QKD example."""
    print("🌐 UQNP Basic QKD Example")
    print("=" * 40)
    
    # Create two quantum nodes
    print("Creating quantum nodes...")
    alice = uqnp.QuantumNode("alice", "localhost", 8080)
    bob = uqnp.QuantumNode("bob", "localhost", 8081)
    
    try:
        # Start both nodes
        print("Starting nodes...")
        await alice.start()
        await bob.start()
        
        # Connect the nodes
        print("Connecting Alice to Bob...")
        await alice.connect("bob", "localhost", 8081)
        
        # Create QKD session
        print("Creating QKD session...")
        qkd_session = await alice.create_qkd_session("bob")
        
        # Generate shared key
        print("Generating 256-bit shared key using BB84...")
        shared_key = await qkd_session.generate_key(256)
        
        print(f"✅ Key generation successful!")
        print(f"🔑 Key length: {len(shared_key) * 8} bits")
        print(f"📊 QBER: {qkd_session.quantum_bit_error_rate:.4f}")
        print(f"🔒 Key (hex): {shared_key.hex()[:32]}...")
        
        print("\n🎉 QKD completed successfully!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    
    finally:
        # Clean up
        print("Stopping nodes...")
        await alice.stop()
        await bob.stop()

if __name__ == "__main__":
    asyncio.run(main())
