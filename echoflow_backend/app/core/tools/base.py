"""
Base Tool - 工具基类定义
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import traceback


class ParameterType(str, Enum):
    """参数类型"""
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"


@dataclass
class ToolParameter:
    """工具参数定义"""
    name: str
    description: str
    param_type: ParameterType = ParameterType.STRING
    required: bool = True
    default: Any = None
    enum: Optional[List[Any]] = None  # 枚举值
    
    def to_json_schema(self) -> Dict[str, Any]:
        """转换为JSON Schema格式"""
        schema = {
            "type": self.param_type.value,
            "description": self.description
        }
        if self.enum:
            schema["enum"] = self.enum
        if self.default is not None:
            schema["default"] = self.default
        return schema


@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    data: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "execution_time": self.execution_time,
            "metadata": self.metadata
        }
    
    @classmethod
    def ok(cls, data: Any, metadata: Optional[Dict[str, Any]] = None) -> "ToolResult":
        """创建成功结果"""
        return cls(success=True, data=data, metadata=metadata or {})
    
    @classmethod
    def fail(cls, error: str, metadata: Optional[Dict[str, Any]] = None) -> "ToolResult":
        """创建失败结果"""
        return cls(success=False, error=error, metadata=metadata or {})


class BaseTool(ABC):
    """
    工具基类 - 所有工具必须继承此类
    
    使用方式:
    1. 继承BaseTool
    2. 实现name, description, parameters属性
    3. 实现execute方法
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """工具名称 - 用于LLM调用"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """工具描述 - 告诉LLM这个工具的用途"""
        pass
    
    @property
    def parameters(self) -> List[ToolParameter]:
        """工具参数列表"""
        return []
    
    @property
    def required_params(self) -> List[str]:
        """必需参数名列表"""
        return [p.name for p in self.parameters if p.required]
    
    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """
        执行工具 - 子类必须实现
        
        Args:
            **kwargs: 工具参数
            
        Returns:
            ToolResult: 执行结果
        """
        pass
    
    async def run(self, **kwargs) -> ToolResult:
        """
        运行工具 - 带有错误处理和计时
        """
        start_time = time.time()
        try:
            # 验证必需参数
            missing = [p for p in self.required_params if p not in kwargs]
            if missing:
                return ToolResult.fail(f"缺少必需参数: {', '.join(missing)}")
            
            # 执行工具
            result = await self.execute(**kwargs)
            result.execution_time = time.time() - start_time
            return result
            
        except Exception as e:
            error_msg = f"工具执行错误: {str(e)}\n{traceback.format_exc()}"
            return ToolResult.fail(error_msg)
    
    def to_function_schema(self) -> Dict[str, Any]:
        """
        转换为OpenAI Function Calling格式
        """
        properties = {}
        required = []
        
        for param in self.parameters:
            properties[param.name] = param.to_json_schema()
            if param.required:
                required.append(param.name)
        
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
        }
    
    def to_prompt_description(self) -> str:
        """
        转换为Prompt描述格式 (用于非Function Calling模型)
        """
        lines = [f"工具名称: {self.name}", f"描述: {self.description}"]
        
        if self.parameters:
            lines.append("参数:")
            for param in self.parameters:
                req = "(必需)" if param.required else "(可选)"
                lines.append(f"  - {param.name} {req}: {param.description}")
                if param.enum:
                    lines.append(f"    可选值: {', '.join(str(v) for v in param.enum)}")
        
        return "\n".join(lines)


class FunctionTool(BaseTool):
    """
    函数工具 - 将普通函数包装为工具
    """
    
    def __init__(
        self,
        func: Callable,
        name: str,
        description: str,
        parameters: Optional[List[ToolParameter]] = None
    ):
        self._func = func
        self._name = name
        self._description = description
        self._parameters = parameters or []
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def description(self) -> str:
        return self._description
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return self._parameters
    
    async def execute(self, **kwargs) -> ToolResult:
        try:
            if asyncio.iscoroutinefunction(self._func):
                result = await self._func(**kwargs)
            else:
                result = self._func(**kwargs)
            return ToolResult.ok(result)
        except Exception as e:
            return ToolResult.fail(str(e))
