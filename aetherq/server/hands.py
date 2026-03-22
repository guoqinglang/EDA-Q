# QuantumHands — 工具执行层（六大平台 API 占位 + 通用工具）

from typing import Any, Callable, Dict, List, Optional

# 工具注册表：name -> (description, callable)
TOOL_REGISTRY: Dict[str, tuple] = {}


def register_tool(name: str, description: str, func: Callable[..., Any]) -> None:
    TOOL_REGISTRY[name] = (description, func)


def list_tools() -> List[Dict[str, str]]:
    return [{"name": k, "description": v[0]} for k, v in TOOL_REGISTRY.items()]


async def run_tool(name: str, **kwargs: Any) -> Any:
    if name not in TOOL_REGISTRY:
        return {"error": f"Unknown tool: {name}"}
    _, func = TOOL_REGISTRY[name]
    import asyncio
    if asyncio.iscoroutinefunction(func):
        return await func(**kwargs)
    return func(**kwargs)


# ——— 内置通用工具（Phase 1） ———
def _tool_echo(text: str) -> Dict[str, str]:
    return {"result": text}


def _tool_search_knowledge(query: str) -> Dict[str, Any]:
    """占位：后续接向量检索 / 知识图谱"""
    return {"query": query, "results": [], "message": "Knowledge base not connected."}


register_tool("echo", "Echo back the input text.", _tool_echo)
register_tool("search_knowledge", "Search AetherQ knowledge base.", _tool_search_knowledge)
