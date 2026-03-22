# QEDA API Overview

This document summarizes the current local API surface exposed by the QEDA sidecar service.

## Base Information

- Base URL: `http://127.0.0.1:18800`
- API docs: `http://127.0.0.1:18800/docs`
- Framework: FastAPI
- Runtime role: local desktop sidecar for the PySide6 application

## API Groups

### 1. System

Prefix: `/api/v1`

- `GET /health`
  - Health probe
  - Returns application name and version

- `GET /status`
  - Returns:
    - current version
    - open design count
    - active design name
    - component library count
    - active simulation count

### 2. Designs

Prefix: `/api/v1/designs`

- `POST /api/v1/designs`
  - Create a new design
  - Supports topology type, qubit count, grid size, chip size, and description

- `GET /api/v1/designs`
  - List all open designs

- `GET /api/v1/designs/{design_id}`
  - Fetch a full design payload

- `POST /api/v1/designs/import`
  - Import design JSON
  - Supports:
    - native QEDA design JSON
    - external Qiskit Metal style JSON payloads

- `DELETE /api/v1/designs/{design_id}`
  - Close an open design

- `POST /api/v1/designs/{design_id}/components`
  - Add a component instance

- `PATCH /api/v1/designs/{design_id}/components/{instance_id}`
  - Update component position, rotation, or parameters

- `DELETE /api/v1/designs/{design_id}/components/{instance_id}`
  - Remove a component

- `POST /api/v1/designs/{design_id}/routes`
  - Add a routing segment

- `GET /api/v1/designs/{design_id}/topology`
  - Get design topology

- `POST /api/v1/designs/{design_id}/save`
  - Save a design to disk

## 3. Components

Prefix: `/api/v1/components`

- `GET /api/v1/components`
  - Return all component definitions available to the UI

- `GET /api/v1/components/{component_id}`
  - Return a single component definition

## 4. Export

Prefix: `/api/v1/export`

- `POST /api/v1/export/gds`
  - Export a design to GDS
  - Uses the geometry/export pipeline based on gdstk

- `GET /api/v1/export/formats`
  - Return supported export formats

Current format list includes:

- GDSII
- OASIS
- Gerber
- SVG
- DXF

## 5. Simulation

Prefix: `/api/v1/simulations`

- `POST /api/v1/simulations/run`
  - Start a simulation job
  - Supported modes depend on `SimulationType`

- `GET /api/v1/simulations/jobs`
  - List simulation jobs

- `GET /api/v1/simulations/jobs/{job_id}`
  - Fetch job details

- `POST /api/v1/simulations/jobs/{job_id}/cancel`
  - Cancel a job

## 6. AetherQ

Prefix: `/api/v1/aetherq`

- `POST /api/v1/aetherq/chat`
  - Forward a chat request to AetherQ Gateway
  - If Gateway is unavailable, returns a graceful message instead of blocking UI startup

- `GET /api/v1/aetherq/status`
  - Return AetherQ connection status

## Import/Export Workflow Notes

- External JSON import is normalized into QEDA `Design` objects.
- Companion `layout_*.py` files can be parsed to recover route semantics.
- GDS export supports:
  - hierarchical component cells
  - process-layer profiles
  - ground-plane boolean subtraction
  - helper layers such as text, marker, and fake-junction

## Intended Usage

The sidecar API is primarily intended for:

- the local QEDA desktop UI
- integration testing
- workflow automation
- future external tool orchestration

It is not currently presented as a hardened public multi-user service.
