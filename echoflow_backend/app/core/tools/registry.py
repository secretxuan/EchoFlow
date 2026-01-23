"""
Tool Registry - 工具注册表
"""
from typing import Any, Callable, Dict, List, Optional, Type, Union
from functools import wraps
import inspect
import asyncio

from .base import BaseTool, FunctionTool, ToolParameter, ParameterType, ToolResult


class ToolRegistry:
    """
    工具注册表 - 管理所有可用工具
    
    功能:
    1. 注册/注销工具
    2. 按名称查找工具
    3. 生成工具描述(用于LLM)
    4. 执行工具调用
    """
    
    _global_registry: Optional["ToolRegistry"] = None
    
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._categories: Dict[str, List[str]] = {}  # 类别 -> 工具名列表
    
    @classmethod
    def get_global(cls) -> "ToolRegistry":
        """获取全局注册表"""
        if cls._global_registry is None:
            cls._global_registry = cls()
        return cls._global_registry
    
    def register(self, tool: BaseTool, category: str = "default") -> None:
        """
        注册工具
        
        Args:
            tool: 工具实例
            category: 工具类别
        """
        if tool.name in self._tools:
            raise ValueError(f"工具 '{tool.name}' 已存在")
        
        self._tools[tool.name] = tool
        
        if category not in self._categories:
            self._categories[category] = []
        self._categories[category].append(tool.name)
    
    def register_function(
        self,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters: Optional[List[ToolParameter]] = None,
        category: str = "default"
    ) -> None:
        """
        将函数注册为工具
        
        Args:
            func: 要注册的函数
            name: 工具名称(默认使用函数名)
            description: 工具描述(默认使用函数docstring)
            parameters: 参数定义
            category: 工具类别
        """
        tool_name = name or func.__name__
        tool_desc = description or func.__doc__ or f"执行 {tool_name}"
        
        # 如果没有提供参数定义，尝试从函数签名推断
        if parameters is None:
            parameters = self._infer_parameters(func)
        
        tool = FunctionTool(
            func=func,
            name=tool_name,
            description=tool_desc,
            parameters=parameters
        )
        self.register(tool, category)
    
    def _infer_parameters(self, func: Callable) -> List[ToolParameter]:
        """从函数签名推断参数"""
        params = []
        sig = inspect.signature(func)
        
        for param_name, param in sig.parameters.items():
            if param_name in ('self', 'cls'):
                continue
            
            # 推断类型
            param_type = ParameterType.STRING
            if param.annotation != inspect.Parameter.empty:
                if param.annotation == int:
                    param_type = ParameterType.INTEGER
                elif param.annotation == float:
                    param_type = ParameterType.NUMBER
                elif param.annotation == bool:
                    param_type = ParameterType.BOOLEAN
                elif param.annotation == list:
                    param_type = ParameterType.ARRAY
                elif param.annotation == dict:
                    param_type = ParameterType.OBJECT
            
            # 判断是否必需
            required = param.default == inspect.Parameter.empty
            default = None if required else param.default
            
            params.append(ToolParameter(
                name=param_name,
                description=f"参数 {param_name}",
                param_type=param_type,
                required=required,
                default=default
            ))
        
        return params
    
    def unregister(self, name: str) -> None:
        """注销工具"""
        if name in self._tools:
            del self._tools[name]
            for category, tools in self._categories.items():
                if name in tools:
                    tools.remove(name)
    
    def get(self, name: str) -> Optional[BaseTool]:
        """获取工具"""
        return self._tools.get(name)
    
    def get_all(self) -> List[BaseTool]:
        """获取所有工具"""
        return list(self._tools.values())
    
    def get_by_category(self, category: str) -> List[BaseTool]:
        """按类别获取工具"""
        tool_names = self._categories.get(category, [])
        return [self._tools[name] for name in tool_names if name in self._tools]
    
    def list_names(self) -> List[str]:
        """列出所有工具名"""
        return list(self._tools.keys())
    
    def list_categories(self) -> List[str]:
        """列出所有类别"""
        return list(self._categories.keys())
    
    async def execute(self, tool_name: str, **kwargs) -> ToolResult:
        """
        执行工具
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
            
        Returns:
            ToolResult: 执行结果
        """
        tool = self.get(tool_name)
        if not tool:
            return ToolResult.fail(f"工具 '{tool_name}' 不存在")
        
        return await tool.run(**kwargs)
    
    def to_function_schemas(self, tool_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        生成OpenAI Function Calling格式的工具列表
        
        Args:
            tool_names: 指定工具名列表，None表示全部
            
        Returns:
            工具Schema列表
        """
        tools = self.get_all() if tool_names is None else [
            self._tools[name] for name in tool_names if name in self._tools
        ]
        return [tool.to_function_schema() for tool in tools]
    
    def to_prompt_description(self, tool_names: Optional[List[str]] = None) -> str:
        """
        生成Prompt描述格式的工具说明
        
        Args:
            tool_names: 指定工具名列表，None表示全部
            
        Returns:
            工具描述字符串
        """
        tools = self.get_all() if tool_names is None else [
            self._tools[name] for name in tool_names if name in self._tools
        ]
        
        descriptions = []
        for i, tool in enumerate(tools, 1):
            descriptions.append(f"[{i}] {tool.to_prompt_description()}")
        
        return "\n\n".join(descriptions)
    
    def __contains__(self, name: str) -> bool:
        return name in self._tools
    
    def __len__(self) -> int:
        return len(self._tools)


def tool(
    name: Optional[str] = None,
    description: Optional[str] = None,
    parameters: Optional[List[ToolParameter]] = None,
    category: str = "default",
    registry: Optional[ToolRegistry] = None
):
    """
    工具装饰器 - 将函数注册为工具
    
    使用方式:
    ```python
    @tool(name="search", description="搜索数据")
    async def search_data(query: str, limit: int = 10):
        ...
    ```
    """
    def decorator(func: Callable) -> Callable:
        reg = registry or ToolRegistry.get_global()
        reg.register_function(
            func=func,
            name=name,
            description=description,
            parameters=parameters,
            category=category
        )
        
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            return func(*args, **kwargs)
        
        return wrapper
    
    return decorator
