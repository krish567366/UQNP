"""
Example: Quantum Network Simulation

This example demonstrates how to create and simulate
a quantum network with multiple nodes.
"""
import asyncio
import uqnp

async def main():
    """Run quantum network simulation."""
    print("🌐 UQNP Network Simulation Example")
    print("=" * 50)
    
    # Create quantum network
    print("Creating quantum network...")
    network = uqnp.QuantumNetwork()
    
    # Create nodes
    nodes = []
    for i in range(5):
        node = uqnp.QuantumNode(f"node_{i}", "localhost", 8080 + i)
        nodes.append(node)
        await network.add_node(node)
    
    try:
        # Start network
        print("Starting quantum network...")
        await network.start_network()
        
        # Create mesh topology
        print("Creating mesh topology...")
        for i in range(5):
            for j in range(i + 1, 5):
                await network.connect_nodes(f"node_{i}", f"node_{j}")
        
        # Get network statistics
        stats = network.get_network_statistics()
        print(f"\n📊 Network Statistics:")
        print(f"   Nodes: {stats['num_nodes']}")
        print(f"   Edges: {stats['num_edges']}")
        print(f"   Diameter: {stats['network_diameter']}")
        print(f"   Clustering: {stats['average_clustering']:.3f}")
        
        # Test routing
        print("\n🔍 Testing quantum routing...")
        path = network.get_shortest_path("node_0", "node_4")
        print(f"   Shortest path (node_0 → node_4): {' → '.join(path)}")
        
        # Establish entanglement across the network
        print("\n⚡ Establishing network entanglement...")
        entanglement_id = await network.establish_network_entanglement("node_0", "node_4")
        print(f"   Entanglement established: {entanglement_id}")
        
        print("\n🎉 Network simulation completed successfully!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    
    finally:
        # Clean up
        print("Stopping network...")
        await network.stop_network()

if __name__ == "__main__":
    asyncio.run(main())
