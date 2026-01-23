"""
Base Memory - 记忆系统基类
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid


class MemoryType(str, Enum):
    """记忆类型"""
    MESSAGE = "message"           # 对话消息
    OBSERVATION = "observation"   # 工具观察
    THOUGHT = "thought"           # 思考过程
    FACT = "fact"                 # 事实信息
    SUMMARY = "summary"           # 摘要
    CONTEXT = "context"           # 上下文


@dataclass
class MemoryItem:
    """
    记忆项 - 记忆系统的基本单元
    """
    content: str
    memory_type: MemoryType = MemoryType.MESSAGE
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    memory_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    
    # 记忆属性
    importance: float = 0.5         # 重要性 0-1
    relevance: float = 0.5          # 相关性 0-1
    access_count: int = 0           # 访问次数
    last_accessed: Optional[datetime] = None
    
    # 关联
    source: Optional[str] = None    # 来源标识
    tags: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        if isinstance(self.memory_type, str):
            self.memory_type = MemoryType(self.memory_type)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory_id": self.memory_id,
            "content": self.content,
            "memory_type": self.memory_type.value,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "importance": self.importance,
            "relevance": self.relevance,
            "access_count": self.access_count,
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None,
            "source": self.source,
            "tags": self.tags
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryItem":
        return cls(
            memory_id=data.get("memory_id", ""),
            content=data["content"],
            memory_type=MemoryType(data.get("memory_type", "message")),
            metadata=data.get("metadata", {}),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
            importance=data.get("importance", 0.5),
            relevance=data.get("relevance", 0.5),
            access_count=data.get("access_count", 0),
            last_accessed=datetime.fromisoformat(data["last_accessed"]) if data.get("last_accessed") else None,
            source=data.get("source"),
            tags=data.get("tags", [])
        )
    
    def access(self) -> None:
        """记录访问"""
        self.access_count += 1
        self.last_accessed = datetime.utcnow()
    
    def format_for_context(self) -> str:
        """格式化为上下文字符串"""
        type_prefix = {
            MemoryType.MESSAGE: "💬",
            MemoryType.OBSERVATION: "👁️",
            MemoryType.THOUGHT: "💭",
            MemoryType.FACT: "📌",
            MemoryType.SUMMARY: "📋",
            MemoryType.CONTEXT: "📄"
        }
        prefix = type_prefix.get(self.memory_type, "")
        return f"{prefix} {self.content}"


class BaseMemory(ABC):
    """
    记忆基类
    
    定义记忆系统的基本接口
    """
    
    @abstractmethod
    def add(self, item: Union[MemoryItem, str], **kwargs) -> str:
        """
        添加记忆
        
        Args:
            item: 记忆项或字符串内容
            **kwargs: 额外属性
            
        Returns:
            memory_id: 记忆ID
        """
        pass
    
    @abstractmethod
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        """
        获取指定记忆
        
        Args:
            memory_id: 记忆ID
            
        Returns:
            MemoryItem or None
        """
        pass
    
    @abstractmethod
    def search(
        self,
        query: str,
        limit: int = 10,
        **kwargs
    ) -> List[MemoryItem]:
        """
        搜索记忆
        
        Args:
            query: 搜索查询
            limit: 返回数量限制
            **kwargs: 额外过滤条件
            
        Returns:
            匹配的记忆列表
        """
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """清空所有记忆"""
        pass
    
    @abstractmethod
    def size(self) -> int:
        """返回记忆数量"""
        pass
    
    def remove(self, memory_id: str) -> bool:
        """
        删除指定记忆
        
        Args:
            memory_id: 记忆ID
            
        Returns:
            是否删除成功
        """
        raise NotImplementedError
    
    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """
        获取最近的记忆
        
        Args:
            limit: 返回数量限制
            
        Returns:
            最近的记忆列表
        """
        raise NotImplementedError
    
    def get_by_type(self, memory_type: MemoryType, limit: int = 10) -> List[MemoryItem]:
        """
        按类型获取记忆
        
        Args:
            memory_type: 记忆类型
            limit: 返回数量限制
            
        Returns:
            指定类型的记忆列表
        """
        raise NotImplementedError
    
    def format_for_prompt(self, items: Optional[List[MemoryItem]] = None) -> str:
        """
        将记忆格式化为Prompt
        
        Args:
            items: 要格式化的记忆项，None表示全部
            
        Returns:
            格式化的字符串
        """
        if items is None:
            items = self.get_recent()
        
        if not items:
            return ""
        
        lines = ["## 相关记忆"]
        for item in items:
            lines.append(item.format_for_context())
        
        return "\n".join(lines)
