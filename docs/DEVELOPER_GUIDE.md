# QEDA Developer Guide

This document describes the current engineering structure of QEDA and how to extend it safely.

## 1. Development Focus

This repository contains both historical EDA-Q code and the newer QEDA application track.

For current forward development, prioritize:

- `qeda/`
- `docs/`
- `scripts/`

The `qeda/` package is the main application path for the desktop platform, sidecar API, geometry/export pipeline, and GDS viewer/compare tooling.

## 2. Runtime Architecture

QEDA is organized around the following runtime model:

- desktop UI on PySide6
- local FastAPI sidecar service
- geometry/export backend based on gdstk
- optional AetherQ Gateway integration

### Startup sequence

1. load configuration
2. initialize logging
3. register core services and simulation adapters
4. start local sidecar in a background thread
5. wait for sidecar readiness
6. create and launch the desktop main window
7. connect to AetherQ in the background without blocking UI

Entry point:

- `qeda/app.py`

## 3. Important Packages

### `qeda/ui`

Desktop application layer.

Key files:

- `qeda/ui/main_window.py`
- `qeda/ui/views/canvas/design_canvas.py`
- `qeda/ui/views/panels/sample_library_panel.py`
- `qeda/ui/views/panels/gds_viewer_panel.py`
- `qeda/ui/views/panels/gds_compare_panel.py`

### `qeda/application`

Application service layer and REST API.

Key files:

- `qeda/application/sidecar.py`
- `qeda/application/services/design_service.py`
- `qeda/application/services/external_design_importer.py`
- `qeda/application/services/layout_script_parser.py`
- `qeda/application/api/*.py`

### `qeda/core`

Core engine and geometry logic.

Key files:

- `qeda/core/events.py`
- `qeda/core/codegen/synchronizer.py`
- `qeda/core/geometry/generators.py`
- `qeda/core/geometry/export_gds.py`
- `qeda/core/geometry/routing_geometry.py`
- `qeda/core/geometry/component_templates.py`
- `qeda/core/geometry/component_cell_library.py`
- `qeda/core/geometry/layer_profiles.py`
- `qeda/core/geometry/geometry_cache.py`

### `qeda/models`

Pydantic data model layer.

Important models:

- `Design`
- `ComponentInstance`
- `RoutingSegment`
- `Topology`
- `LayerDefinition`

## 4. Local Development Setup

### Python environment

Recommended:

```bash
pip install -e .
```

or

```bash
conda env create -f environment.yml
conda activate qeda_env
```

### Run the application

```bash
python -m qeda
```

### Run syntax checks

```bash
python -m py_compile qeda/app.py
```

### Run tests

Repository test status is mixed because the repository includes both historical and current code. Prefer focusing on:

- `tests/unit`
- `qeda/`-aligned validation flows

## 5. Design Model and Import Flow

External design import is handled by:

- `qeda/application/services/external_design_importer.py`

Companion layout script parsing is handled by:

- `qeda/application/services/layout_script_parser.py`

Current flow:

1. detect external JSON payload
2. create `ComponentInstance` objects
3. create `RoutingSegment` objects
4. enrich route metadata from layout scripts
5. build routing waypoints using route semantics

## 6. Geometry/Export Development Rules

### Geometry templates

Add or refine device geometry inside:

- `qeda/core/geometry/generators.py`
- `qeda/core/geometry/component_templates.py`

When extending geometry:

- keep local geometry centered near origin
- preserve unit consistency in `um`
- separate template normalization from actual polygon generation
- use layered `GeometryResult` where helper layers matter

### Ground/subtract behavior

Ground-plane and subtract logic is implemented in:

- `qeda/core/geometry/export_gds.py`

If you add new component cutout behavior:

- place subtract outlines into `geometry.metadata["ground_cutouts_um"]`
- let export perform the boolean subtraction centrally

### Layer profiles

Do not hardcode fabrication layers in random files.

Use:

- `qeda/core/geometry/layer_profiles.py`

If a new process mapping is required, add a new `ProcessLayerProfile`.

## 7. Hierarchical Export Rules

Hierarchical component template cells are managed by:

- `qeda/core/geometry/component_cell_library.py`

Guidelines:

- preserve semantic component families
- keep family grouping coarse enough for reuse
- keep per-instance geometry precise enough for correctness
- avoid reintroducing fully flat export as the default path

## 8. GDS Viewer / Compare Extension Points

### Single-file viewer

- `qeda/ui/views/panels/gds_viewer_panel.py`

Supports:

- read-only visualization
- layer toggles
- summary extraction
- screenshot export

### Compare panel

- `qeda/ui/views/panels/gds_compare_panel.py`

Supports:

- synchronized navigation
- difference summary
- difference-layer filtering
- report export
- screenshot export

Recommended future work:

- combined compare image export
- diff heatmap
- layer-by-layer quantitative geometry matching

## 9. UI Extension Guidelines

When adding new user-facing features:

- prefer isolated panels/widgets over enlarging `main_window.py` unnecessarily
- connect sample-library actions through signals instead of direct file handling inside widgets
- keep viewer widgets read-only if they are intended for inspection rather than editing

## 10. Documentation Expectations

Keep these documents aligned with code changes:

- `README.md`
- `README_zh.md`
- `docs/index.md`
- `docs/RELEASE_NOTES_v7.0.0-alpha.1.md`
- `docs/QEDA详细设计方案.docx`

If a major architectural feature lands, update at least:

- release notes
- one repository-facing overview document

## 11. Git / Repository Notes

The repository is now configured as a Git repository and pushed using SSH to GitHub.

Recommended push method:

```bash
git push -u origin main
```

If HTTPS is unstable, prefer SSH remotes.

## 12. Recommended Next Engineering Targets

- expand semantic component family reuse
- improve process helper layers
- add larger-scale layout performance optimization
- implement deeper real-GDS reverse comparison tooling
- continue convergence toward 105+ and 1000-qubit engineering workflows
