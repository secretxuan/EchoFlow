"""
Action Schema - 定义智能体的动作结构
"""
from enum import Enum
from typing import Any, Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime


class ActionType(str, Enum):
    """动作类型枚举"""
    TOOL_CALL = "tool_call"      # 调用工具
    THINK = "think"              # 思考/推理
    OBSERVE = "observe"          # 观察结果
    RESPOND = "respond"          # 最终响应
    PLAN = "plan"                # 制定计划
    REFLECT = "reflect"          # 反思
    DELEGATE = "delegate"        # 委托子任务


@dataclass
class ToolCall:
    """工具调用结构"""
    tool_name: str
    arguments: Dict[str, Any]
    call_id: str = ""
    
    def __post_init__(self):
        if not self.call_id:
            import uuid
            self.call_id = str(uuid.uuid4())[:8]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "call_id": self.call_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ToolCall":
        return cls(
            tool_name=data["tool_name"],
            arguments=data.get("arguments", {}),
            call_id=data.get("call_id", "")
        )


@dataclass
class Action:
    """
    智能体动作 - 表示智能体执行的一个动作
    
    支持ReAct模式:
    - Thought: 推理过程
    - Action: 执行的动作
    - Observation: 观察结果
    """
    action_type: ActionType
    content: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    # ReAct相关字段
    thought: Optional[str] = None      # 思考过程
    reasoning: Optional[str] = None    # 推理依据
    confidence: float = 1.0            # 置信度 0-1
    
    def __post_init__(self):
        if isinstance(self.action_type, str):
            self.action_type = ActionType(self.action_type)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_type": self.action_type.value,
            "content": self.content,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "thought": self.thought,
            "reasoning": self.reasoning,
            "confidence": self.confidence
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Action":
        return cls(
            action_type=ActionType(data["action_type"]),
            content=data.get("content", ""),
            tool_calls=[ToolCall.from_dict(tc) for tc in data.get("tool_calls", [])],
            metadata=data.get("metadata", {}),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
            thought=data.get("thought"),
            reasoning=data.get("reasoning"),
            confidence=data.get("confidence", 1.0)
        )
    
    @classmethod
    def think(cls, thought: str, reasoning: Optional[str] = None) -> "Action":
        """创建思考动作"""
        return cls(
            action_type=ActionType.THINK,
            content=thought,
            thought=thought,
            reasoning=reasoning
        )
    
    @classmethod
    def tool(cls, tool_name: str, arguments: Dict[str, Any], thought: Optional[str] = None) -> "Action":
        """创建工具调用动作"""
        return cls(
            action_type=ActionType.TOOL_CALL,
            tool_calls=[ToolCall(tool_name=tool_name, arguments=arguments)],
            thought=thought
        )
    
    @classmethod
    def respond(cls, content: str, confidence: float = 1.0) -> "Action":
        """创建响应动作"""
        return cls(
            action_type=ActionType.RESPOND,
            content=content,
            confidence=confidence
        )
    
    @classmethod
    def plan(cls, plan_content: str, reasoning: Optional[str] = None) -> "Action":
        """创建计划动作"""
        return cls(
            action_type=ActionType.PLAN,
            content=plan_content,
            reasoning=reasoning
        )
    
    @classmethod
    def reflect(cls, reflection: str) -> "Action":
        """创建反思动作"""
        return cls(
            action_type=ActionType.REFLECT,
            content=reflection
        )
    
    def is_terminal(self) -> bool:
        """判断是否为终止动作"""
        return self.action_type == ActionType.RESPOND
