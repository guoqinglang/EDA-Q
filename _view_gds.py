"""Open the 20-qubit GDS in gdspy LayoutViewer."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import gdspy

gdspy.library.use_current_library = False
lib = gdspy.GdsLibrary()
lib.read_gds(os.path.join(os.path.dirname(__file__), "output", "20qubit_qiskit_metal_style.gds"))
print("Opening GDS LayoutViewer...")
gdspy.LayoutViewer(library=lib)
