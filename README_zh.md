# QEDA 项目说明

QEDA 是一套面向量子芯片设计的桌面 EDA 平台，当前重点覆盖超导量子芯片的版图导入、器件模板建模、GDS 导出、样例资源库管理，以及真实版图浏览与对比分析。

本仓库同时包含历史 EDA-Q 代码与新的 `qeda/` 应用主线。当前建议优先关注 `qeda/` 路径及其配套文档。

## 当前能力概览

- PySide6 桌面主界面
- FastAPI 本地 Sidecar
- 样例资源库与本地设计样例浏览
- 外部设计导入：
  - `json`
  - companion `layout_*.py`
- 多层几何模板：
  - Transmon
  - Tee
  - Tunable Coupler
  - Launchpad
  - Connector
- 分层 GDS / OASIS 导出
- 真实工艺层映射 profile
- 只读 GDS 浏览
- GDS 并排对比、差异摘要、差异层过滤、报告与截图导出

## 仓库结构

- `qeda/`
  - 当前 QEDA 桌面平台主代码
- `docs/`
  - 设计文档、发布说明、架构参考
- `scripts/`
  - 文档生成、分析脚本等工具
- `aetherq/`
  - AetherQ 相关服务与工具
- `library/`, `components/`, `routing/`, `simulation/`
  - 历史或支撑性量子芯片设计逻辑
- `0_demo/`
  - 早期 demo 与 notebook

## 如何启动

安装依赖后，执行：

```bash
python -m qeda
```

Windows 下也可以直接运行：

```bat
run_qeda.bat
```

## 主要工作流

### 1. 打开桌面主界面

QEDA 主窗口包含：

- 项目浏览器
- 元件库
- 设计样例库
- 属性面板
- 控制台
- AetherQ 聊天面板

### 2. 使用设计样例库

左侧 `设计样例库` 会扫描本地样例目录，支持：

- 双击导入 `json / .qeda.json`
- 双击打开 `layout_*.py / .ipynb`
- 右键查看 `GDS` 摘要
- 右键进入只读版图浏览
- 右键与当前设计导出结果做并排对比

### 3. 版图浏览与对比

GDS 浏览页支持：

- 图层开关
- 缩放和平移
- 版图摘要

GDS 对比页支持：

- 左右并排浏览
- 同步缩放/同步平移
- 差异摘要栏
- 高亮差异层
- 差异层列表
- 对比报告导出
- 对比截图导出

## 文档入口

- 英文首页：`README.md`
- 中文首页：`README_zh.md`
- 文档导航：`docs/index.md`
- 发布说明：`docs/RELEASE_NOTES_v7.0.0-alpha.1.md`
- 详细设计方案：`docs/QEDA详细设计方案.docx`
- AetherQ 架构参考：`docs/AetherQ_AI中台_基于OpenClaw架构设计方案.md`

## 当前状态

QEDA 当前已经具备以下工程基础：

- 真实样例驱动的导入验证
- 组件级模板与层级化导出
- 工艺层映射
- GDS 结构分析与版图对比

但它仍处于持续迭代阶段，尚未达到真实 105 比特工业版图的完整复杂度。当前版本更适合作为架构验证平台、功能研发平台和对标分析平台。

## 后续方向

- 扩展更多器件模板与工艺对象
- 增强真实工艺层规则
- 提升大规模版图导出与浏览性能
- 加强真实 GDS 反向分析与差异定位能力
