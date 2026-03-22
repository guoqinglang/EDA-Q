# QEDA

QEDA is a desktop quantum-chip EDA platform focused on superconducting qubit layout design, GDS generation, sample library management, and engineering-grade layout comparison workflows.

The current repository contains both the historical EDA-Q codebase and the newer `qeda/` application track, which introduces:

- a PySide6 desktop UI
- a local FastAPI sidecar
- external design import from Qiskit Metal style JSON/layout scripts
- hierarchical GDS/OASIS export with process-layer mapping
- sample design library integration
- read-only GDS browsing and side-by-side layout comparison

## Highlights

- Desktop application entry: `python -m qeda`
- Local sidecar API: `http://127.0.0.1:18800/docs`
- Built-in sample library panel for browsing local design assets
- External design import for `json + layout_*.py`
- Layered geometry templates for transmon, tee, coupler, launchpad, and connector
- Hierarchical GDS export with reusable component cells
- GDS viewer with layer toggles
- GDS compare workflow with diff summary, report export, and screenshot export

## Repository Structure

- `qeda/`
  - Current QEDA desktop platform source code
- `docs/`
  - Design and supporting documentation
- `scripts/`
  - Utility scripts such as document generation
- `aetherq/`
  - AetherQ related server/client/tooling modules
- `library/`, `components/`, `routing/`, `simulation/`
  - Historical or supporting design logic and component libraries
- `0_demo/`
  - Example notebooks and historical demos

## Run QEDA

### Environment

Recommended Python version: `3.11`

Install dependencies:

```bash
pip install -e .
```

Or use the provided environment file:

```bash
conda env create -f environment.yml
conda activate qeda_env
```

### Launch

```bash
python -m qeda
```

On Windows you can also use:

```bat
run_qeda.bat
```

## Core Capabilities

### 1. Desktop Design Workspace

- Multi-panel desktop UI
- Welcome page and tabbed design work area
- Design canvas with drag/drop components
- Code editor linkage and synchronization hooks

### 2. Sample Design Library

- Auto-scans a local sample root directory
- Supports `json`, `gds`, `oas`, `py`, and `ipynb`
- Right-click actions:
  - import/open
  - view GDS summary
  - open read-only GDS viewer
  - compare against current design export
  - open containing folder

### 3. External Design Import

QEDA can import Qiskit Metal style project assets by combining:

- external `output/*.json`
- companion `layout_*.py`

The importer reconstructs:

- component instances
- routing segments
- route classes such as meander/pathfinder/straight
- chip size estimates
- layout semantic metadata

### 4. Geometry Kernel and Export

Implemented geometry/template support includes:

- transmon
- coupled line tee
- tunable coupler
- launchpad
- connector
- open-to-ground

Export features include:

- hierarchical reusable component cells
- process-layer mapping profiles
- ground plane boolean subtraction
- marker/text/fake-junction helper layers
- GDSII and OASIS output

### 5. GDS Browse and Compare

Read-only GDS features:

- zoom / pan
- layer toggles
- summary statistics

Compare features:

- side-by-side read-only viewers
- synchronized zoom and pan
- diff summary
- layer difference highlighting
- compare report export
- compare screenshot export

## Documentation

- Documentation index: `docs/index.md`
- Chinese overview: `README_zh.md`
- Word design document: `docs/QEDA详细设计方案.docx`
- Release notes: `docs/RELEASE_NOTES_v7.0.0-alpha.1.md`
- AetherQ design document: `docs/AetherQ_AI中台_基于OpenClaw架构设计方案.md`

## Current Status

This repository is an actively evolving engineering codebase rather than a stabilized public SDK. It already supports:

- sample-backed workflow validation against real chip assets
- 2-qubit / 20-qubit design import and export validation
- structure-level comparison against a real 105-qubit GDS baseline

The next engineering focus is continued convergence toward larger-scale, production-style chip layout workflows.

## Contributing

If you plan to extend the current QEDA path, prioritize work inside:

- `qeda/`
- `docs/`
- `scripts/`

Recommended contributions:

- geometry template expansion
- process-layer refinement
- layout diff tooling
- large-scale performance optimization

## License

See `License` and `COPYRIGHT.md`.
