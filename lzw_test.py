# Only the usage of manipulating qubits is listed here, other types of components are similar to use
from addict import Dict

from api.design import Design

design = Design()
# Calculate the general parameters of the component framework
design.gds.qubits.calc_general_ops()
# Move every components
design.gds.qubits.move(pos_name="gds_pos", dx=-200, dy=500)
# Modifies the value of a single option
design.gds.qubits.change_option(op_name="width", op_value="800")
# Modifies the values of multiple options
options = Dict(
    cpw_width=[15] * 6,
    cpw_extend=[80] * 6,
    width=600,
    height=300,
    gap=10,
)
design.gds.qubits.change_options(new_options=options)
# Add a new component
options = Dict(
    name="q0",
    type="Transmon",
    gds_pos=(0, 0),
    topo_pos=(0, 0),
    chip="chip0",
)
design.gds.qubits.add(options=options)
# Copy a specified component
design.gds.qubits.copy_component(old_name="q0", new_name="q1")
# Generate a row of components
design.gds.qubits.generate_row(start_pos=(0, 0),
                               dist=2000,
                               key="gds_pos",
                               num=10,
                               pre_name="qubits_row_",
                               type="Transmon",
                               geometric_options=None)
# Batch generate components
design.gds.qubits.batch_generate(pos_list=[(0, 0), (2000, 0)],
                                 key="gds_pos",
                                 pre_name="qubits_batch_",
                                 type="Transmon",
                                 geometric_options=None)
# Batch modify component options
design.gds.qubits.batch_change(name_list=["q0", "q1"],
                               op_name="type",
                               op_value="Xmon")
# Fast add components
op0 = Dict(
    name="q0",
    type="Transmon",
    gds_pos=(0, 0),
    topo_pos=(0, 0),
    chip="chip0",
)
op1 = Dict(
    name="q1",
    type="Transmon",
    gds_pos=(2000, 0),
    topo_pos=(1, 0),
    chip="chip0",
)
options_list = [op0, op1]
design.gds.qubits.batch_add(options_list=options_list)
design.gds.show_gds()
