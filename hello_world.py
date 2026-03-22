from api.design import Design

design = Design()
design.generate_topology(topo_col=2, topo_row=2)
# 量子比特位置关系
design.topology.show_image()
# 量子比特连线
design.topology.generate_full_edges()  # 自动连线
design.topology.show_image()
# 等效电路
design.generate_equivalent_circuit()  # LC震荡电路
design.equivalent_circuit.show_image()
# 量子比特
design.generate_qubits(topology=True, dist=2000, qubits_type="Transmon", chip_name="chip0")
design.gds.show_svg()