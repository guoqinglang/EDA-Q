# QEDA User Guide

This guide describes the current end-user workflow for QEDA.

## 1. Start QEDA

Use one of the following:

```bash
python -m qeda
```

or on Windows:

```bat
run_qeda.bat
```

After startup:

- the FastAPI sidecar starts locally on port `18800`
- the desktop main window opens
- AetherQ connection is attempted in the background and does not block the UI

## 2. Main Window Layout

The default QEDA desktop layout includes:

- `项目浏览器`
- `元件库`
- `设计样例库`
- central work area
- `属性面板`
- `AetherQ 量智大脑`
- `控制台`

## 3. Create a New Design

Use:

- `文件 -> 新建设计`

Choose a topology type and fill in:

- design name
- topology type
- qubit count or grid size
- chip dimensions

After creation:

- a new design tab is opened
- the design canvas becomes active
- the code editor panel is attached to the same design tab

## 4. Open a Design

Use:

- `文件 -> 打开设计`

Supported behaviors:

- native `.qeda.json` designs are opened directly
- external Qiskit Metal style JSON can be imported into a QEDA design
- `.gds` / `.oas` files are opened in read-only layout browsing mode
- `.py` and `.ipynb` sample resources are opened via the local system

## 5. Use the Sample Design Library

The `设计样例库` panel scans the configured local sample root and groups project assets by folder.

Supported file categories include:

- QEDA design JSON
- external JSON
- GDS / OASIS
- layout scripts
- notebooks

### Double-click behavior

- `json / .qeda.json`
  - import or open as a design
- `gds / oas`
  - open read-only layout viewer
- `py / ipynb`
  - open in the system default application

### Right-click behavior

For sample files, the panel supports:

- `导入/打开`
- `查看GDS摘要`
- `只读版图浏览`
- `与当前设计导出对比`
- `打开所在目录`

## 6. Design Canvas Basics

The design canvas currently supports:

- panning
- zooming
- selection
- drag-and-drop from the component library
- moving placed components

The canvas uses:

- scene coordinates in `um`
- internal design model coordinates in `m`

## 7. Component Library Usage

The `元件库` panel loads component definitions from the sidecar API and supports:

- category browsing
- filtering by search
- drag-and-drop onto the design canvas

## 8. Save a Design

Use:

- `文件 -> 保存`

The current active design is serialized into JSON and written to the chosen path.

## 9. Export GDS / OASIS

Use:

- `文件 -> 导出 GDS...`

The export flow supports:

- GDSII
- OASIS

Current export capabilities include:

- layered component geometry
- hierarchical component template cells
- process-layer mapping profiles
- ground-plane boolean subtraction
- helper layers such as marker, text, and fake-junction

## 10. Read-Only GDS Viewer

Double-clicking a GDS file from the sample library or using browse actions opens a read-only viewer.

The viewer supports:

- zoom
- pan
- fit-to-view
- per-layer visibility toggles
- summary display:
  - cell count
  - top cell
  - polygon count
  - reference count
  - bounding box
  - main layers

## 11. GDS Compare Workflow

To compare a reference GDS against the current QEDA design:

1. Open or create a design in QEDA
2. In `设计样例库`, right-click a `.gds` or `.oas`
3. Choose `与当前设计导出对比`

QEDA will:

- export the current design to a temporary GDS
- open a side-by-side comparison page

### Compare page capabilities

- synchronized zoom and pan
- difference summary
- layer count delta
- polygon ratio
- reference ratio
- difference-layer filtering
- clickable difference-layer list
- center alignment
- bbox fit alignment
- compare report export
- compare screenshot export

## 12. AetherQ Panel

The AetherQ panel provides chat-style interaction with the AetherQ Gateway.

Behavior note:

- if AetherQ is unavailable, QEDA still starts normally
- the panel remains present, but chat functions may be unavailable

## 13. Common Troubleshooting

### QEDA window does not appear

- check whether another QEDA instance is already running
- verify that port `18800` is not occupied by an old sidecar process
- relaunch using `run_qeda.bat`

### AetherQ connection warning

- this does not block the desktop UI
- it only means chat features are currently unavailable

### GDS cannot be exported

- verify that `gdstk` is installed
- confirm the current design tab is active and contains a design

### Sample library looks empty

- verify the configured sample root path exists
- click `刷新`

## 14. Current Product Scope

QEDA currently serves as:

- a desktop design and inspection platform
- a real-sample-driven layout import and comparison environment
- an engineering iteration baseline for larger qubit-count workflows

It is still under active development and should be treated as an evolving alpha-stage engineering platform.
