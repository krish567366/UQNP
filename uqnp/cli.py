"""
Command line interface for UQNP
"""
import asyncio
import json
from typing import Optional, List
import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from .core.node import QuantumNode
from .core.network import QuantumNetwork
from .core.cluster import QuantumCluster
from .application.qkd_service import QKDService
from .application.distributed_computing import DistributedQuantumComputing
from .config import NodeConfig, NetworkConfig
from .utils.logger import get_logger

app = typer.Typer(help="Universal Quantum Network Protocols CLI")
console = Console()

# Global state for CLI
_current_node: Optional[QuantumNode] = None
_current_network: Optional[QuantumNetwork] = None
_qkd_service: Optional[QKDService] = None
_compute_service: Optional[DistributedQuantumComputing] = None

@app.command()
def node_start(
    node_id: str = typer.Argument(..., help="Node identifier"),
    host: str = typer.Option("localhost", help="Host address to bind to"),
    port: int = typer.Option(8080, help="Port to listen on"),
    config_file: Optional[str] = typer.Option(None, help="Configuration file path")
):
    """Start a quantum network node."""
    global _current_node
    
    async def _start_node():
        global _current_node
        
        with console.status(f"Starting quantum node {node_id}..."):
            # Load configuration
            config = NodeConfig(node_id=node_id, host=host, port=port)
            if config_file:
                # Would load from file
                pass
            
            # Create and start node
            _current_node = QuantumNode(node_id, host, port, config)
            await _current_node.start()
        
        console.print(f"✅ Quantum node {node_id} started on {host}:{port}")
        console.print(f"Node capabilities: {', '.join(_current_node._get_node_capabilities())}")
    
    asyncio.run(_start_node())

@app.command()
def node_stop():
    """Stop the current quantum node."""
    global _current_node
    
    if not _current_node:
        console.print("❌ No node is currently running")
        return
    
    async def _stop_node():
        with console.status("Stopping quantum node..."):
            await _current_node.stop()
    
    node_id = _current_node.node_id
    asyncio.run(_stop_node())
    _current_node = None
    
    console.print(f"✅ Quantum node {node_id} stopped")

@app.command()
def node_connect(
    remote_node_id: str = typer.Argument(..., help="Remote node ID"),
    remote_host: str = typer.Argument(..., help="Remote host address"),
    remote_port: int = typer.Argument(..., help="Remote port")
):
    """Connect to a remote quantum node."""
    if not _current_node:
        console.print("❌ No node is running. Start a node first.")
        return
    
    async def _connect():
        with console.status(f"Connecting to {remote_node_id}..."):
            try:
                channel = await _current_node.connect(remote_node_id, remote_host, remote_port)
                console.print(f"✅ Connected to {remote_node_id} at {remote_host}:{remote_port}")
                
                if channel.is_authenticated:
                    console.print("🔒 Channel authenticated successfully")
                
            except Exception as e:
                console.print(f"❌ Connection failed: {e}")
    
    asyncio.run(_connect())

@app.command()
def node_status():
    """Show status of the current node."""
    if not _current_node:
        console.print("❌ No node is running")
        return
    
    table = Table(title="Quantum Node Status")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Node ID", _current_node.node_id)
    table.add_row("Host:Port", f"{_current_node.host}:{_current_node.port}")
    table.add_row("Running", "✅ Yes" if _current_node.is_running else "❌ No")
    table.add_row("Connected Nodes", str(len(_current_node.list_connected_nodes())))
    table.add_row("Authenticated Nodes", str(len(_current_node._authenticated_nodes)))
    
    console.print(table)
    
    # Show connected nodes
    connected = _current_node.list_connected_nodes()
    if connected:
        console.print("\n📡 Connected Nodes:")
        for node_id in connected:
            console.print(f"  • {node_id}")

@app.command() 
def qkd_start():
    """Start QKD service on the current node."""
    global _qkd_service
    
    if not _current_node:
        console.print("❌ No node is running. Start a node first.")
        return
    
    async def _start_qkd():
        global _qkd_service
        
        with console.status("Starting QKD service..."):
            _qkd_service = QKDService(_current_node)
            await _qkd_service.start_service()
        
        console.print("✅ QKD service started")
    
    asyncio.run(_start_qkd())

@app.command()
def qkd_generate_key(
    remote_node_id: str = typer.Argument(..., help="Remote node ID"),
    key_length: int = typer.Option(256, help="Key length in bits"),
    protocol: str = typer.Option("bb84", help="QKD protocol (bb84, e91)")
):
    """Generate a shared quantum key."""
    if not _qkd_service:
        console.print("❌ QKD service not running. Start QKD service first.")
        return
    
    async def _generate_key():
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Generating {key_length}-bit key with {remote_node_id}...", total=None)
            
            try:
                from .protocols.qkd import QKDProtocolType
                protocol_type = QKDProtocolType.BB84 if protocol.lower() == "bb84" else QKDProtocolType.E91
                
                key_id = await _qkd_service.generate_shared_key(
                    remote_node_id, 
                    key_length, 
                    protocol_type
                )
                
                progress.update(task, completed=True)
                console.print(f"✅ Generated key: {key_id}")
                
                # Show key info
                key_info = _qkd_service.get_key_info(key_id)
                if key_info:
                    console.print(f"📊 Key Length: {key_info['key_length']} bits")
                    console.print(f"🔒 Protocol: {protocol.upper()}")
                
            except Exception as e:
                progress.update(task, completed=True)
                console.print(f"❌ Key generation failed: {e}")
    
    asyncio.run(_generate_key())

@app.command()
def qkd_status():
    """Show QKD service status."""
    if not _qkd_service:
        console.print("❌ QKD service not running")
        return
    
    stats = _qkd_service.get_service_statistics()
    
    table = Table(title="QKD Service Status")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Status", stats["status"].title())
    table.add_row("Active Sessions", str(stats["active_sessions"]))
    table.add_row("Total Keys", str(stats["total_keys"]))
    table.add_row("Valid Keys", str(stats["valid_keys"]))
    table.add_row("Expired Keys", str(stats["expired_keys"]))
    
    console.print(table)
    
    # Show key stores
    if stats["key_stores"]:
        console.print("\n🔑 Key Stores:")
        for node_id, key_count in stats["key_stores"].items():
            console.print(f"  • {node_id}: {key_count} keys")

@app.command()
def cluster_create(
    nodes: List[str] = typer.Option([], help="Node specifications (node_id:host:port)")
):
    """Create a quantum computing cluster."""
    global _compute_service
    
    if not nodes:
        console.print("❌ No nodes specified. Use --nodes option.")
        return
    
    async def _create_cluster():
        global _compute_service
        
        with console.status("Creating quantum cluster..."):
            cluster = QuantumCluster()
            
            # Parse node specifications
            node_configs = []
            for node_spec in nodes:
                parts = node_spec.split(":")
                if len(parts) != 3:
                    console.print(f"❌ Invalid node specification: {node_spec}")
                    return
                
                node_id, host, port = parts
                node_configs.append((node_id, host, int(port)))
            
            # Add nodes to cluster
            await cluster.add_nodes(node_configs)
            
            # Create compute service
            _compute_service = DistributedQuantumComputing(cluster)
            await _compute_service.start_service()
        
        console.print("✅ Quantum cluster created and compute service started")
        
        # Show cluster status
        status = _compute_service.get_job_statistics()
        console.print(f"📊 Cluster nodes: {status['cluster_status']['total_nodes']}")
        console.print(f"🔬 Total qubits: {status['cluster_status']['total_qubits']}")
    
    asyncio.run(_create_cluster())

@app.command()
def compute_shor(n: int = typer.Argument(..., help="Number to factorize")):
    """Run Shor's factorization algorithm."""
    if not _compute_service:
        console.print("❌ No compute cluster available. Create a cluster first.")
        return
    
    async def _run_shor():
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Factorizing {n} using Shor's algorithm...", total=None)
            
            try:
                result = await _compute_service.run_shor_factorization(n)
                progress.update(task, completed=True)
                
                console.print(f"✅ Factorization complete!")
                console.print(f"📊 Input: {result['input']}")
                console.print(f"🔢 Factors: {result['factors']}")
                console.print(f"✓ Success: {result['success']}")
                console.print(f"🖥️  Nodes used: {', '.join(result['nodes_used'])}")
                
            except Exception as e:
                progress.update(task, completed=True)
                console.print(f"❌ Shor's algorithm failed: {e}")
    
    asyncio.run(_run_shor())

@app.command()
def compute_grover(
    database_size: int = typer.Argument(..., help="Size of search database"),
    target: int = typer.Option(42, help="Target item to search for")
):
    """Run Grover's search algorithm."""
    if not _compute_service:
        console.print("❌ No compute cluster available. Create a cluster first.")
        return
    
    async def _run_grover():
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Searching database of size {database_size}...", total=None)
            
            try:
                result = await _compute_service.run_grovers_search(database_size, target)
                progress.update(task, completed=True)
                
                console.print(f"✅ Search complete!")
                console.print(f"📊 Database size: {result['database_size']}")
                console.print(f"🎯 Target: {result['target_item']}")
                console.print(f"🔍 Found: {result['found_item']}")
                console.print(f"⚡ Iterations: {result['iterations']}")
                console.print(f"✓ Success probability: {result['success_probability']:.2%}")
                
            except Exception as e:
                progress.update(task, completed=True)
                console.print(f"❌ Grover's search failed: {e}")
    
    asyncio.run(_run_grover())

@app.command()
def network_simulate(
    num_nodes: int = typer.Option(5, help="Number of nodes to simulate"),
    topology: str = typer.Option("mesh", help="Network topology (mesh, star, ring)"),
    output_file: Optional[str] = typer.Option(None, help="Save results to JSON file")
):
    """Simulate a quantum network."""
    async def _simulate():
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Simulating {num_nodes}-node quantum network...", total=None)
            
            try:
                # Create network simulation
                network = QuantumNetwork()
                
                # Add simulated nodes
                for i in range(num_nodes):
                    node = QuantumNode(f"node_{i}", "localhost", 8080 + i)
                    await network.add_node(node)
                    await node.start()
                
                # Start network
                await network.start_network()
                
                # Connect nodes based on topology
                if topology == "mesh":
                    # Full mesh - connect all nodes to each other
                    for i in range(num_nodes):
                        for j in range(i + 1, num_nodes):
                            await network.connect_nodes(f"node_{i}", f"node_{j}")
                
                elif topology == "star":
                    # Star topology - connect all nodes to node_0
                    for i in range(1, num_nodes):
                        await network.connect_nodes("node_0", f"node_{i}")
                
                elif topology == "ring":
                    # Ring topology
                    for i in range(num_nodes):
                        next_node = (i + 1) % num_nodes
                        await network.connect_nodes(f"node_{i}", f"node_{next_node}")
                
                # Get network statistics
                stats = network.get_network_statistics()
                
                progress.update(task, completed=True)
                
                console.print(f"✅ Network simulation complete!")
                console.print(f"📊 Nodes: {stats['num_nodes']}")
                console.print(f"🔗 Edges: {stats['num_edges']}")
                console.print(f"🌐 Topology: {topology}")
                console.print(f"📏 Diameter: {stats.get('network_diameter', 'N/A')}")
                console.print(f"🔗 Connected components: {stats['connected_components']}")
                
                if output_file:
                    results = {
                        "simulation_parameters": {
                            "num_nodes": num_nodes,
                            "topology": topology
                        },
                        "network_statistics": stats,
                        "node_list": network.list_nodes()
                    }
                    
                    with open(output_file, 'w') as f:
                        json.dump(results, f, indent=2)
                    
                    console.print(f"📄 Results saved to {output_file}")
                
                # Clean up
                await network.stop_network()
                
            except Exception as e:
                progress.update(task, completed=True)
                console.print(f"❌ Network simulation failed: {e}")
    
    asyncio.run(_simulate())

@app.command()
def version():
    """Show UQNP version information."""
    from . import __version__
    
    console.print(f"🌐 Universal Quantum Network Protocols (UQNP)")
    console.print(f"📦 Version: {__version__}")
    console.print(f"🚀 The foundation for quantum internet")

def main():
    """Main CLI entry point."""
    app()

if __name__ == "__main__":
    main()
