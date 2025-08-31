"""
Example: Distributed Quantum Computing

This example shows how to use UQNP for distributed
quantum algorithm execution across multiple nodes.
"""
import asyncio
import uqnp

async def main():
    """Run distributed quantum computing example."""
    print("🌐 UQNP Distributed Computing Example")  
    print("=" * 50)
    
    # Create quantum cluster
    print("Creating quantum computing cluster...")
    cluster = uqnp.QuantumCluster()
    
    # Add compute nodes
    node_configs = [
        ("compute_1", "localhost", 8080),
        ("compute_2", "localhost", 8081), 
        ("compute_3", "localhost", 8082),
    ]
    
    try:
        print("Adding nodes to cluster...")
        await cluster.add_nodes(node_configs)
        
        # Create distributed computing service
        print("Starting distributed computing service...")
        compute_service = uqnp.DistributedQuantumComputing(cluster)
        await compute_service.start_service()
        
        # Show cluster status
        status = compute_service.get_job_statistics()
        print(f"\n📊 Cluster Status:")
        print(f"   Total nodes: {status['cluster_status']['total_nodes']}")
        print(f"   Total qubits: {status['cluster_status']['total_qubits']}")
        print(f"   Available qubits: {status['cluster_status']['available_qubits']}")
        
        # Run Shor's algorithm
        print(f"\n🔢 Running Shor's factorization algorithm...")
        print(f"   Factorizing N = 15...")
        
        shor_result = await compute_service.run_shor_factorization(15)
        
        print(f"✅ Shor's algorithm completed!")
        print(f"   Input: {shor_result['input']}")
        print(f"   Factors: {shor_result['factors']}")
        print(f"   Success: {shor_result['success']}")
        print(f"   Nodes used: {', '.join(shor_result['nodes_used'])}")
        print(f"   Execution time: {shor_result['execution_time']:.2f}s")
        
        # Run Grover's search
        print(f"\n🔍 Running Grover's search algorithm...")
        print(f"   Searching database of size 1000...")
        
        grover_result = await compute_service.run_grovers_search(1000, 42)
        
        print(f"✅ Grover's search completed!")
        print(f"   Database size: {grover_result['database_size']}")
        print(f"   Target: {grover_result['target_item']}")
        print(f"   Found: {grover_result['found_item']}")
        print(f"   Iterations: {grover_result['iterations']}")
        print(f"   Success probability: {grover_result['success_probability']:.2%}")
        
        # Run quantum simulation
        print(f"\n⚗️  Running quantum simulation...")
        print(f"   Simulating 8-qubit system...")
        
        sim_result = await compute_service.run_quantum_simulation(8, "hamiltonian")
        
        print(f"✅ Quantum simulation completed!")
        print(f"   System size: {sim_result['system_size']} qubits")
        print(f"   Simulation type: {sim_result['simulation_type']}")
        print(f"   Energy levels: {sim_result['energy_levels'][:3]}...")
        print(f"   Fidelity: {sim_result['fidelity']:.3f}")
        print(f"   Simulation time: {sim_result['simulation_time']:.2f}s")
        
        print("\n🎉 Distributed quantum computing completed successfully!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    
    finally:
        # Clean up
        print("Stopping services...")
        await compute_service.stop_service()

if __name__ == "__main__":
    asyncio.run(main())
