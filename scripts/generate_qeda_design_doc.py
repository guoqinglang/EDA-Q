from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt


OUT_PATH = Path(r"E:\work\EDA-Q-main\docs\QEDA详细设计方案.docx")


def add_title(doc: Document, text: str, subtitle: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(20)

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(subtitle)
    r2.italic = True
    r2.font.size = Pt(10)


def add_para(doc: Document, text: str) -> None:
    doc.add_paragraph(text)


def add_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def add_numbered(doc: Document, items: list[str]) -> None:
    for item in items:
        doc.add_paragraph(item, style="List Number")


def add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, header in enumerate(headers):
        hdr[i].text = header
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = value


def build_document() -> Document:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    style.font.size = Pt(10.5)

    add_title(
        doc,
        "QEDA 详细设计方案",
        "Q-EDA Quantum Chip EDA Platform Detailed Design Specification",
    )

    add_para(
        doc,
        "本文档面向 QEDA 工程研发、架构设计、功能实现与后续规模化演进，描述当前系统的总体架构、核心模块设计、数据模型、导入导出链路、几何内核、GDS 浏览与对比能力，以及面向 105 比特/1000 比特量子芯片设计平台的演进路线。",
    )

    doc.add_heading("1. 文档目标与范围", level=1)
    add_bullets(
        doc,
        [
            "定义 QEDA 当前版本的软件总体设计、模块边界与技术实现方案。",
            "说明 UI、Sidecar、核心几何内核、AetherQ 协同链路、样例库、GDS 浏览/对比工具等能力。",
            "形成后续 20 比特、105 比特乃至 1000 比特量子芯片设计平台的可扩展工程基线。",
        ],
    )

    doc.add_heading("2. 系统定位", level=1)
    add_para(
        doc,
        "QEDA 是一套面向量子芯片设计的工业级桌面软件平台，目标是统一承载量子芯片从拓扑构思、器件布局、布线生成、GDS 导出、版图比对、样例库管理到 AI 协同设计的完整流程。当前版本重点完成了超导量子芯片设计中的版图导入、层级化 GDS 导出、真实工艺层映射、样例资源库、只读版图浏览和并排对比等关键能力。",
    )

    doc.add_heading("3. 总体架构", level=1)
    add_para(
        doc,
        "QEDA 采用五层架构：UI 层、应用服务层、核心引擎层、AetherQ 协同层、基础设施层。UI 层基于 PySide6，Sidecar 基于 FastAPI，本地几何内核基于 gdstk，并通过可扩展的几何模板、层映射 profile、层级 cell 导出与样例库机制，支持真实工程版图的组织与比较。",
    )
    add_table(
        doc,
        ["层级", "职责", "核心实现"],
        [
            ["UI 层", "主窗口、画布、资源库、版图浏览与对比", "qeda/ui/main_window.py, qeda/ui/views/**/*"],
            ["应用服务层", "REST API、设计服务、组件服务、仿真服务", "qeda/application/**/*"],
            ["核心引擎层", "几何、路由、事件、同步、导出", "qeda/core/**/*"],
            ["AetherQ 协同层", "Gateway 连接、工具注册、AI 聊天", "qeda/aetherq/**/*"],
            ["基础设施层", "配置、日志、数据目录、项目管理", "qeda/config.py, qeda/utils/logging.py"],
        ],
    )

    doc.add_heading("4. 启动流程设计", level=1)
    add_numbered(
        doc,
        [
            "应用入口为 `qeda.app:main()`。",
            "加载 YAML/环境变量配置，初始化日志系统。",
            "注册仿真适配器与核心服务。",
            "后台线程启动 FastAPI Sidecar，监听 127.0.0.1:18800。",
            "轮询 `/api/v1/health`，确认 Sidecar ready。",
            "主线程创建 PySide6 应用与 `QEDAMainWindow`。",
            "AetherQ 连接在 Sidecar ready 后后台异步尝试，不再阻塞 UI 启动。",
        ],
    )

    doc.add_heading("5. UI 层详细设计", level=1)
    add_bullets(
        doc,
        [
            "主窗口采用 `QMainWindow + Dock + Central Tabs` 结构，支持欢迎页、多设计页签、属性面板、控制台、AetherQ 面板。",
            "左侧资源区包含：项目浏览器、元件库、设计样例库。",
            "中央区支持三类页面：欢迎页、设计编辑页（画布 + 代码同步）、GDS 只读浏览页、GDS 并排对比页。",
            "右侧包含属性面板与 AetherQ 聊天面板。",
            "底部控制台输出 Sidecar API、导入导出日志、GDS 摘要和对比过程信息。",
        ],
    )

    doc.add_heading("5.1 设计画布", level=2)
    add_bullets(
        doc,
        [
            "设计画布基于 `QGraphicsView/QGraphicsScene` 实现，坐标单位采用场景 um / 模型 m 的双表示。",
            "组件图形项已升级为多多边形路径，支持真实器件轮廓而非统一矩形占位。",
            "路由图形项按 routing segment 的 waypoints 绘制，支持导入后布线可视化。",
            "画布支持缩放、平移、选择、拖拽移动，并将位置变化回写到设计模型。",
        ],
    )

    doc.add_heading("5.2 样例资源库", level=2)
    add_bullets(
        doc,
        [
            "资源库扫描根目录为 `project.sample_library_root`，默认配置为 `E:\\work\\Quantumchipdesin`。",
            "自动识别 `.json`、`.qeda.json`、`.gds`、`.oas`、`layout_*.py`、`.ipynb` 等文件。",
            "支持双击打开，以及右键菜单：导入/打开、查看 GDS 摘要、只读版图浏览、与当前设计导出对比、打开所在目录。",
        ],
    )

    doc.add_heading("5.3 GDS 浏览与对比", level=2)
    add_bullets(
        doc,
        [
            "GDSViewerPanel 支持只读浏览、图层开关、缩放/平移、适应窗口、摘要统计。",
            "GDSComparePanel 支持左右并排对比、同步缩放/同步平移、高亮差异层、差异层列表、BBox 对齐、中心对齐。",
            "对比页支持导出文本对比报告与左右截图。",
            "差异摘要栏显示 polygons、refs、bbox、layer count delta、polygon ratio、ref ratio 以及层集合差异。",
        ],
    )

    doc.add_heading("6. 应用服务层设计", level=1)
    add_para(
        doc,
        "应用服务层由本地 Sidecar 提供 REST 服务，核心职责是承接 UI 与核心引擎之间的通信，统一对设计对象、导入导出、组件库、仿真、AetherQ 交互进行封装。Sidecar 启动后优先初始化本地组件库，然后异步尝试连接 AetherQ。即使外部 Gateway 不可用，也不会阻塞桌面主界面启动。",
    )
    add_table(
        doc,
        ["接口分组", "作用", "路径前缀"],
        [
            ["system", "健康检查与系统状态", "/api/v1"],
            ["design", "设计创建、导入、组件与路由操作", "/api/v1/designs"],
            ["components", "元件库读取", "/api/v1/components"],
            ["simulation", "仿真任务调度", "/api/v1/simulations"],
            ["export", "GDS/OASIS 导出", "/api/v1/export"],
            ["aetherq", "AetherQ 聊天接口", "/api/v1/aetherq"],
        ],
    )

    doc.add_heading("7. 设计数据模型", level=1)
    add_para(
        doc,
        "核心数据模型基于 Pydantic 定义，`Design` 是顶层对象，包含 metadata、topology、components、routing_segments、layers、simulation_setups、simulation_results、export_config 与 project_config 等子结构。",
    )
    add_bullets(
        doc,
        [
            "`ComponentInstance`：记录 definition_id、name、position、rotation、mirror、parameters、metadata。",
            "`RoutingSegment`：记录 source/target 端点、waypoints、layer、width_um、gap_um、routing_type、metadata。",
            "`LayerDefinition`：记录工艺层名、gds layer/datatype、材料、颜色、可见性。",
            "`DesignMetadata`：记录芯片尺寸、描述、版本、工艺目标等。",
        ],
    )

    doc.add_heading("8. 外部设计导入设计", level=1)
    add_para(
        doc,
        "QEDA 已实现针对 Qiskit Metal 风格外部项目的导入器，支持读取 `output/*.json` 与 companion `layout_*.py`。导入流程会自动识别元件、路由、单位、布局脚本语义，并将其转换为统一的 `Design` 模型。",
    )
    add_numbered(
        doc,
        [
            "识别外部 JSON 是否为组件/路由字典格式。",
            "解析组件坐标、方向、参数，转换为 `ComponentInstance`。",
            "解析路由端点、线宽、间隙与类型，构造 `RoutingSegment`。",
            "扫描并解析 `layout_*.py`，提取 RouteMeander、RoutePathfinder、LaunchpadWirebond、Transmon、Tee 等语义。",
            "根据导入包围盒推断芯片尺寸，并将报告写入 `design.project_config`。",
        ],
    )

    doc.add_heading("9. 几何内核设计", level=1)
    add_para(
        doc,
        "几何内核基于 `GeometryResult`、`Polygon`、`PathSegment` 抽象，并由 `gdstk` 作为主要后端实现。当前几何内核支持真实器件模板、多层几何、ground cutout、层级 cell 复用、工艺层 profile 映射和布尔 subtract 规则。",
    )
    add_bullets(
        doc,
        [
            "组件模板规范化：将 Transmon、Tee、Tunable Coupler、Launchpad、Connector 等映射到统一参数模板。",
            "局部几何缓存：按模板参数生成局部 GeometryResult 并复用，支持大规模重复器件设计。",
            "组件级模板库：输出语义化模板 cell，例如 `tpl_transmon_*`、`tpl_tee_*`、`tpl_launchpad_*`。",
            "布尔构造：将 ground plane 与器件 cutout、CPW gap 做 `boolean not`，形成真实地平面。",
        ],
    )

    doc.add_heading("9.1 已实现的器件模板", level=2)
    add_table(
        doc,
        ["器件", "已实现细节"],
        [
            ["Transmon", "主岛、claw、电容爪 gap、junction pad、junction etch、fake junction 标记"],
            ["CoupledLineTee", "横向主线、纵向耦合支路、coupling region、coupling gap"],
            ["Tunable Coupler", "主体、左右耦合臂、控制 stem、flux stub、中心 gap"],
            ["Launchpad", "pad、taper、lead、ground cutout"],
            ["Connector", "landing、taper、neck"],
            ["OpenToGround", "开放端头与连接柄"],
        ],
    )

    doc.add_heading("9.2 工艺层映射", level=2)
    add_para(
        doc,
        "系统当前支持 `default` 与 `ft105` 两套 layer profile。`ft105` profile 已经映射到接近真实 105 比特版图的层集，例如 ground_plane→24、metal→13、junction→14、etch→21、readout→11、bandage→12、marker/chip_edge→26、fake_junction→20、text→10。",
    )

    doc.add_heading("10. GDS/OASIS 导出设计", level=1)
    add_para(
        doc,
        "导出器采用 gdstk 实现，支持层级 cell、reference、ground 布尔差集、工艺层 profile 映射。导出时先生成顶层 chip edge、marker、text，再为组件创建模板 cell 或直接扁平化写出，最后生成路由与地平面 subtract 结果。",
    )
    add_numbered(
        doc,
        [
            "根据配置选择 process layer profile。",
            "创建 top cell 与 chip edge。",
            "生成对齐 marker 与文本标记。",
            "按组件模板生成层级 cell 并通过 reference 实例化。",
            "按 routing_segments 输出金属路径与 gap subtract 轮廓。",
            "执行 ground plane boolean 差集。",
            "写出 GDS 或 OASIS 文件。",
        ],
    )

    doc.add_heading("11. GDS 分析与比对能力", level=1)
    add_para(
        doc,
        "QEDA 已支持对真实 GDS 做结构化分析，并在界面中提供只读浏览与并排对比能力。系统可输出 cell 数、top cell、polygons、refs、bbox、layer distribution、差异层列表、ratio 指标和对比报告，从而支持真实 105 比特版图与当前模板导出结果的工程级对标。",
    )

    doc.add_heading("12. 当前实现状态", level=1)
    add_bullets(
        doc,
        [
            "已完成 UI 主窗口、样例库、设计画布、代码同步、属性与控制台面板。",
            "已完成 Sidecar 与基础 API 链路。",
            "已完成外部 JSON/layout 脚本导入。",
            "已完成多层几何模板、布尔地平面、层级化导出与工艺层映射。",
            "已完成 GDS 摘要、只读浏览、并排对比、图层开关、差异层过滤、对比报告与截图导出。",
        ],
    )

    doc.add_heading("13. 与真实 105 比特版图的差距", level=1)
    add_bullets(
        doc,
        [
            "当前 QEDA 已具备层级 cell、真实工艺层映射和辅助层生成能力，但图元规模仍明显小于真实 105 比特 GDS。",
            "真实版图中 FakeJunction、TEXT、辅助工艺层和多层细节密度更高，模板家族仍需继续扩展。",
            "当前对比能力主要是结构级与层级级对比，尚未实现几何差异热区自动识别与版图级误差分割。",
        ],
    )

    doc.add_heading("14. 面向 1000 比特的演进路线", level=1)
    add_numbered(
        doc,
        [
            "继续扩展组件模板家族与真实工艺对象生成规则，包括 dummy、alignment、text family、fake junction family。",
            "增强参数族归并与模板复用，提高 reference 复用率与导出性能。",
            "增加 GDS 反向解析与结构对齐分析，支撑真实项目基准回归。",
            "完善只读版图浏览与差异高亮，形成工程化评审工具链。",
            "在更高比特数设计中引入分块渲染、按层裁剪、延迟加载和更细粒度缓存机制。",
        ],
    )

    doc.add_heading("15. 结论", level=1)
    add_para(
        doc,
        "QEDA 当前已经从概念型桌面工具演进为具备导入真实设计、建立器件几何模板、映射真实工艺层、输出层级化 GDS、提供样例资源库与版图对比分析能力的工程化平台。虽然与真实 105 比特工业版图在图元规模和工艺完备度上仍有差距，但当前架构路线已经能够支撑后续继续迭代到更高比特数设计平台。",
    )

    return doc


def main() -> int:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = build_document()
    doc.save(str(OUT_PATH))
    print(OUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
