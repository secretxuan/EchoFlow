"""
Message Schema - 定义消息和观察结构
"""
from enum import Enum
from typing import Any, Dict, Optional, List, Union
from dataclasses import dataclass, field
from datetime import datetime


class MessageRole(str, Enum):
    """消息角色"""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    OBSERVATION = "observation"


@dataclass
class Observation:
    """
    观察结果 - 工具执行后的返回结果
    """
    tool_name: str
    call_id: str
    result: Any
    success: bool = True
    error: Optional[str] = None
    execution_time: float = 0.0  # 执行时间(秒)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "call_id": self.call_id,
            "result": self.result,
            "success": self.success,
            "error": self.error,
            "execution_time": self.execution_time,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Observation":
        return cls(
            tool_name=data["tool_name"],
            call_id=data["call_id"],
            result=data.get("result"),
            success=data.get("success", True),
            error=data.get("error"),
            execution_time=data.get("execution_time", 0.0),
            metadata=data.get("metadata", {}),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow()
        )
    
    def format_for_llm(self) -> str:
        """格式化为LLM可读的字符串"""
        if self.success:
            if isinstance(self.result, dict):
                import json
                result_str = json.dumps(self.result, ensure_ascii=False, indent=2)
            else:
                result_str = str(self.result)
            return f"[Tool: {self.tool_name}] 执行成功\n结果:\n{result_str}"
        else:
            return f"[Tool: {self.tool_name}] 执行失败\n错误: {self.error}"


@dataclass
class Message:
    """
    消息结构 - 用于Agent对话历史
    """
    role: MessageRole
    content: str
    name: Optional[str] = None  # 工具名称或发送者名称
    tool_call_id: Optional[str] = None
    observations: List[Observation] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def __post_init__(self):
        if isinstance(self.role, str):
            self.role = MessageRole(self.role)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role.value,
            "content": self.content,
            "name": self.name,
            "tool_call_id": self.tool_call_id,
            "observations": [obs.to_dict() for obs in self.observations],
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }
    
    def to_llm_format(self) -> Dict[str, Any]:
        """转换为LLM API格式"""
        msg = {
            "role": self.role.value if self.role != MessageRole.OBSERVATION else "assistant",
            "content": self.content
        }
        if self.name:
            msg["name"] = self.name
        if self.tool_call_id:
            msg["tool_call_id"] = self.tool_call_id
        return msg
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        return cls(
            role=MessageRole(data["role"]),
            content=data.get("content", ""),
            name=data.get("name"),
            tool_call_id=data.get("tool_call_id"),
            observations=[Observation.from_dict(obs) for obs in data.get("observations", [])],
            metadata=data.get("metadata", {}),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow()
        )
    
    @classmethod
    def system(cls, content: str) -> "Message":
        """创建系统消息"""
        return cls(role=MessageRole.SYSTEM, content=content)
    
    @classmethod
    def user(cls, content: str) -> "Message":
        """创建用户消息"""
        return cls(role=MessageRole.USER, content=content)
    
    @classmethod
    def assistant(cls, content: str) -> "Message":
        """创建助手消息"""
        return cls(role=MessageRole.ASSISTANT, content=content)
    
    @classmethod
    def tool_result(cls, tool_name: str, call_id: str, result: Any, success: bool = True, error: Optional[str] = None) -> "Message":
        """创建工具结果消息"""
        obs = Observation(
            tool_name=tool_name,
            call_id=call_id,
            result=result,
            success=success,
            error=error
        )
        return cls(
            role=MessageRole.TOOL,
            content=obs.format_for_llm(),
            name=tool_name,
            tool_call_id=call_id,
            observations=[obs]
        )
