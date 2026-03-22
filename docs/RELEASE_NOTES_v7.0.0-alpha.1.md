# QEDA Release Notes

## Version

`v7.0.0-alpha.1`

## Overview

This release establishes the first repository-grade delivery of the QEDA desktop platform path. It introduces a usable desktop workflow for quantum-chip layout exploration, sample-driven import, layered geometry generation, hierarchical GDS export, and engineering-oriented GDS viewing/comparison.

This is an alpha release intended for architecture validation, workflow integration, and iterative engineering development rather than production deployment.

## Included In This Release

### Desktop Platform Foundation

- PySide6 desktop application entry via `python -m qeda`
- Main window with:
  - project explorer
  - component library
  - sample design library
  - properties panel
  - console
  - AetherQ chat panel
- Improved window lifecycle handling and visible-window recovery on Windows

### Local Sidecar Service

- FastAPI-based local sidecar on `127.0.0.1:18800`
- Health endpoint and startup readiness gating
- Design, component, simulation, export, and AetherQ API groups
- Non-blocking AetherQ startup behavior so UI launch is not blocked by Gateway unavailability

### External Design Import

- Import of Qiskit Metal style external JSON projects
- Companion `layout_*.py` parsing for route semantics
- Support for:
  - component extraction
  - route extraction
  - route class inference
  - chip size estimation
  - layout metadata propagation

### Geometry Kernel

- Layered local geometry templates for:
  - transmon
  - tee
  - tunable coupler
  - launchpad
  - connector
  - open-to-ground
- Geometry caching for repeated component families
- Parameter template normalization for export and reuse
- Support for:
  - claw gap
  - junction etch
  - coupler gap
  - fake junction helper geometry

### GDS / OASIS Export

- Hierarchical cell/reference export
- Semantic component template cells
- Process-layer profile support
- Ground-plane boolean subtraction
- Alignment markers
- Chip boundary output
- Text layer output

### Sample Design Library

- Integrated local sample library panel
- Automatic browsing of local design assets
- Open/import behavior for:
  - QEDA JSON
  - external JSON
  - GDS/OASIS
  - layout scripts
  - notebooks

### GDS Viewer and Comparison Tooling

- Read-only GDS/OASIS viewer
- Layer toggles
- Summary statistics display
- Side-by-side compare panel
- Synchronized zoom/pan
- Diff summary
- Difference-layer filtering
- Compare report export
- Compare screenshot export

## Validation Completed

### External Design Import Validation

- 2-qubit sample import coverage: `100%` components / `100%` routes
- CT20 sample import coverage: `100%` components / `100%` routes

### Real GDS Structural Benchmarking

Real 105-qubit GDS baseline was analyzed and compared structurally against current QEDA template export results.

The current platform now aligns with the correct engineering direction in:

- hierarchical references
- process-layer mapping
- semantic component template reuse
- helper layers such as marker/text/fake-junction

## Known Limitations

- QEDA is not yet geometrically equivalent to the real 105-qubit industrial GDS baseline
- Real process-layer richness still exceeds current template output
- Current compare workflow is structural and visual, not full geometric-difference segmentation
- Some historical repository content remains broad and heterogeneous
- GitHub HTTPS access may depend on local network environment; SSH push is recommended where HTTPS is unstable

## Recommended Usage

- Use the `qeda/` application path as the main forward-development target
- Use the sample library to validate import/export workflows against real assets
- Use GDS comparison for engineering review rather than signoff-level verification
- Prefer SSH Git pushes if GitHub HTTPS is unreliable in the current network environment

## Suggested Next Steps

- Expand semantic component template families
- Add more real process helper layers and rules
- Improve layout-difference reporting
- Add larger-scale performance optimization for 105+ qubit layouts
- Continue convergence toward production-style multi-hundred and thousand-qubit design workflows
