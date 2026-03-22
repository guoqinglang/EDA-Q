"""
GJ-QEDA - Launch with 1-Bit Transmon Chip Design
===================================================
Launches the GJ-QEDA GUI and automatically generates and
displays a comprehensive 1-bit Transmon quantum chip design.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

import logging
logging.basicConfig(level=logging.INFO)

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont
from PyQt5.QtCore import QTimer

from api.design import Design
from addict import Dict
import copy
import func_modules
from GUI.testcode.old_main import MyMainWindow
from GUI.gui_modules.Global.global_state import global_state


def generate_1bit_design():
    """Generate a comprehensive 1-bit Transmon quantum chip design"""
    design = Design()

    # 1. Topology + Qubit
    design.generate_topology(qubits_num=1)
    design.generate_qubits_from_topo1(
        qubits_type="Transmon", chip_name="chip0", dist=2000
    )
    q0 = design.gds.qubits.options.q0

    # 2. Chip substrate 8mm x 8mm
    design.add_chip(
        chip_name="chip0", chip_type="RecChip",
        geometric_ops=Dict({"width": 8000, "height": 8000})
    )

    # 3. Readout resonator
    try:
        design.generate_readout_lines(
            qubits=True, rdls_type="ReadoutCavityPlus", chip_name="chip0"
        )
    except:
        design.generate_readout_lines(
            qubits=True, rdls_type="ReadoutArrow", chip_name="chip0"
        )

    # 4. Launch pads
    gds_ops = design.gds.options
    pins_ops = Dict()
    for pn, pd in {
        "pin_rdl_out":{"pos":[-300,3600],"orientation":0},
        "pin_rdl_in":{"pos":[300,3600],"orientation":0},
        "pin_xy_1":{"pos":[-3600,200],"orientation":90},
        "pin_xy_2":{"pos":[-3600,-200],"orientation":90},
        "pin_z_1":{"pos":[3600,200],"orientation":270},
        "pin_z_2":{"pos":[3600,-200],"orientation":270},
        "pin_gnd_1":{"pos":[-800,-3600],"orientation":180},
        "pin_gnd_2":{"pos":[800,-3600],"orientation":180},
    }.items():
        pins_ops[pn]=Dict({"name":pn,"type":"LaunchPad","chip":"chip0",
                           "pos":pd["pos"],"orientation":pd["orientation"]})
    pins_ops=func_modules.pins.set_chips(pins_ops,"chip0")
    pins_ops=func_modules.pins.set_types(pins_ops,"LaunchPad")
    pins_ops=func_modules.pins.soak_pins(pins_ops)
    gds_ops.pins=copy.deepcopy(pins_ops)

    # 5. Control lines (XY + Z)
    ctls = Dict()
    for cn, cd in {
        "ctl_xy_1": [[-3200,200],[-1500,200],[-1500,115],[-500,115]],
        "ctl_xy_2": [[-3200,-200],[-1500,-200],[-1500,-115],[-500,-115]],
        "ctl_z_1":  [[3200,200],[1500,200],[1500,115],[500,115]],
        "ctl_z_2":  [[3200,-200],[1500,-200],[1500,-115],[500,-115]],
    }.items():
        ctls[cn]=Dict({"name":cn,"type":"ChargeLine","chip":"chip0","pos":cd,
                       "width":10,"gap":6,"pad_width":15,"pad_height":25,
                       "distance":50,"corner_radius":80,"outline":[]})
    gds_ops.control_lines=copy.deepcopy(ctls)

    # 6. Transmission lines
    tmls = Dict()
    for tn, td in {
        "tml_rdl_out": [[-300,3200],[-300,1600]],
        "tml_rdl_in":  [[300,3200],[300,1600]],
        "tml_gnd_1":   [[-800,-3200],[-800,-1200],[-500,-500]],
        "tml_gnd_2":   [[800,-3200],[800,-1200],[500,-500]],
    }.items():
        tmls[tn]=Dict({"name":tn,"type":"TransmissionPath","chip":"chip0",
                       "pos":td,"width":10,"gap":6,"corner_radius":90,"outline":[]})
    gds_ops.transmission_lines=copy.deepcopy(tmls)

    design.gds.inject_options(gds_ops)
    return design


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    window = MyMainWindow()
    window.show()

    def load_design():
        try:
            print("Generating 1-bit Transmon chip design...")
            design = generate_1bit_design()

            design_name = "1-Bit Transmon Chip"
            if not global_state.design_exists(design_name):
                global_state.create_design(design_name)
            global_state.update_design(design_name, design)
            global_state.update_current_design_name(design_name)

            print("Design loaded: 1 qubit + 1 readout + 4 ctrl lines + 4 tml + 8 pads")
            window.statusBar().showMessage(
                "GJ-QEDA: 1-Bit Transmon Chip loaded!", 8000
            )
        except Exception as e:
            logging.error(f"Failed: {e}")
            import traceback; traceback.print_exc()

    QTimer.singleShot(500, load_design)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
