# Generate a topology by specifying the number of qubits. The qubits layout will aim to form a square.
from api.design import Design

design = Design()
# Calculate the gener
design.generate_topology(qubits_num=144)

# Generate a topology by specifying the number of qubits and the number of columns.
design.generate_topology(qubits_num=50, topo_col=10)

# Generate a topology by specifying the number of rows and columns.
design.generate_topology(topo_col=13, topo_row=12)
design.generate_topology1(num_cols=13, num_rows=12)

# Generate a customized topology structure based on a quantum circuit algorithm.
design.generate_topology(qasm_path="./qasm_files/dj_indep_qiskit_8.qasm")

# Generate a customized topology structure with specified rows and columns.
design.generate_topology(qasm_path="./qasm_files/dj_indep_qiskit_8.qasm", row=3, col=3)

# Generate a regular hexagonal topology structure.
design.generate_topology(num=7, shape="hex")

# Add a topology edge.
design.topology.add_edge(q0_name="q0", q1_name="q2")

# Remove a topology edge.
design.topology.remove_edge(edge=["q0", "q2"])

# Add multiple topology edges in batch.
design.topology.add_edges(edges=[["q0", "q1"], ["q0", "q9"], ["q1", "q2"]])

# Randomly generate topology edges.
design.topology.generate_random_edges(edges_num=100)

# Generate all topology edges
design.topology.generate_full_edges()

# Generate topology edges for a specific row.
design.topology.batch_add_edges(y=4)

# Generate topology edges for a specific column.
design.topology.batch_add_edges(x=4)

# Generate topology edges for specific rows/columns.
design.topology.batch_add_edges_list(y=[0, 1, 2, 3])
design.topology.batch_add_edges_list(x=[1, 2])
design.topology.batch_add_edges_list(y=[0, 1, 2, 3], x=[1, 2])

# Generate all edges for a hexagonal structure.
design.topology.generate_hex_full_edges()

# Find the name of a qubit based on its coordinates.
design.topology.find_qname(pos=[1, 2])

# Check if a specific edge exists in the current topology structure.
design.topology.if_edge(edge=["q0", "q3"])

# Display the current topology structure image.
design.topology.show_image()

# Save the current topology structure image.
design.topology.save_image(path="./image/topo.png")

# Display topology structure parameters.
design.topology.show_options(topology=True)