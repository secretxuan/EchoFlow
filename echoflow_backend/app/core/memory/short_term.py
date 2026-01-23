"""
Short-Term Memory - 短期记忆 (工作记忆)
"""
from typing import Any, Dict, List, Optional, Union
from collections import deque
from datetime import datetime, timedelta

from .base import BaseMemory, MemoryItem, MemoryType


class ShortTermMemory(BaseMemory):
    """
    短期记忆 - 用于当前会话的工作记忆
    
    特点:
    1. 容量有限 (滑动窗口)
    2. FIFO淘汰策略
    3. 支持重要性标记防止淘汰
    4. 用于存储当前对话上下文
    """
    
    def __init__(
        self,
        capacity: int = 50,
        ttl_minutes: int = 60,
        preserve_important: bool = True
    ):
        """
        初始化短期记忆
        
        Args:
            capacity: 最大容量
            ttl_minutes: 记忆生存时间(分钟)
            preserve_important: 是否保留重要记忆
        """
        self.capacity = capacity
        self.ttl = timedelta(minutes=ttl_minutes)
        self.preserve_important = preserve_important
        
        self._items: deque[MemoryItem] = deque(maxlen=capacity)
        self._index: Dict[str, MemoryItem] = {}  # memory_id -> item
        self._important: Dict[str, MemoryItem] = {}  # 重要记忆不受容量限制
    
    def add(self, item: Union[MemoryItem, str], **kwargs) -> str:
        """添加记忆"""
        if isinstance(item, str):
            item = MemoryItem(
                content=item,
                memory_type=kwargs.get("memory_type", MemoryType.MESSAGE),
                importance=kwargs.get("importance", 0.5),
                metadata=kwargs.get("metadata", {}),
                tags=kwargs.get("tags", [])
            )
        
        # 如果是重要记忆，存入important池
        if item.importance >= 0.8 and self.preserve_important:
            self._important[item.memory_id] = item
        else:
            # 检查是否需要淘汰
            if len(self._items) >= self.capacity:
                old_item = self._items[0]
                if old_item.memory_id in self._index:
                    del self._index[old_item.memory_id]
            
            self._items.append(item)
            self._index[item.memory_id] = item
        
        return item.memory_id
    
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        """获取记忆"""
        item = self._index.get(memory_id) or self._important.get(memory_id)
        if item:
            item.access()
        return item
    
    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[MemoryType] = None,
        min_importance: float = 0.0,
        **kwargs
    ) -> List[MemoryItem]:
        """
        搜索记忆 - 简单关键词匹配
        """
        query_lower = query.lower()
        results = []
        
        # 合并普通记忆和重要记忆
        all_items = list(self._items) + list(self._important.values())
        
        for item in all_items:
            # 类型过滤
            if memory_type and item.memory_type != memory_type:
                continue
            
            # 重要性过滤
            if item.importance < min_importance:
                continue
            
            # 关键词匹配
            if query_lower in item.content.lower():
                results.append(item)
            elif any(tag.lower() in query_lower for tag in item.tags):
                results.append(item)
        
        # 按重要性和时间排序
        results.sort(key=lambda x: (x.importance, x.timestamp), reverse=True)
        
        return results[:limit]
    
    def clear(self) -> None:
        """清空记忆"""
        self._items.clear()
        self._index.clear()
        # 不清空重要记忆
    
    def clear_all(self) -> None:
        """清空所有记忆包括重要记忆"""
        self._items.clear()
        self._index.clear()
        self._important.clear()
    
    def size(self) -> int:
        """返回记忆数量"""
        return len(self._items) + len(self._important)
    
    def remove(self, memory_id: str) -> bool:
        """删除记忆"""
        if memory_id in self._important:
            del self._important[memory_id]
            return True
        
        if memory_id in self._index:
            item = self._index[memory_id]
            self._items.remove(item)
            del self._index[memory_id]
            return True
        
        return False
    
    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """获取最近的记忆"""
        items = list(self._items)[-limit:]
        items.reverse()  # 最新的在前
        return items
    
    def get_by_type(self, memory_type: MemoryType, limit: int = 10) -> List[MemoryItem]:
        """按类型获取记忆"""
        all_items = list(self._items) + list(self._important.values())
        filtered = [item for item in all_items if item.memory_type == memory_type]
        filtered.sort(key=lambda x: x.timestamp, reverse=True)
        return filtered[:limit]
    
    def mark_important(self, memory_id: str, importance: float = 0.9) -> bool:
        """标记记忆为重要"""
        item = self._index.get(memory_id)
        if item:
            item.importance = importance
            if importance >= 0.8 and self.preserve_important:
                # 移动到重要池
                self._items.remove(item)
                del self._index[memory_id]
                self._important[memory_id] = item
            return True
        return False
    
    def cleanup_expired(self) -> int:
        """清理过期记忆"""
        now = datetime.utcnow()
        expired_count = 0
        
        # 只清理普通记忆，不清理重要记忆
        items_to_remove = []
        for item in self._items:
            if now - item.timestamp > self.ttl:
                items_to_remove.append(item)
        
        for item in items_to_remove:
            self._items.remove(item)
            if item.memory_id in self._index:
                del self._index[item.memory_id]
            expired_count += 1
        
        return expired_count
    
    def get_context_window(self, window_size: int = 10) -> List[MemoryItem]:
        """
        获取上下文窗口 - 用于构建LLM上下文
        
        返回最近的记忆和重要记忆的组合
        """
        # 获取最近记忆
        recent = list(self._items)[-window_size:]
        
        # 添加重要记忆(如果不在recent中)
        recent_ids = {item.memory_id for item in recent}
        important = [
            item for item in self._important.values()
            if item.memory_id not in recent_ids
        ]
        
        # 合并并排序
        combined = recent + important
        combined.sort(key=lambda x: x.timestamp)
        
        return combined
    
    def to_messages(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        转换为消息格式 (用于LLM)
        """
        items = self.get_context_window(limit or self.capacity)
        messages = []
        
        for item in items:
            role = "user" if item.memory_type == MemoryType.MESSAGE else "assistant"
            if item.memory_type == MemoryType.OBSERVATION:
                role = "assistant"
            
            messages.append({
                "role": role,
                "content": item.content
            })
        
        return messages
