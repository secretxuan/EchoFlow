"""
Long-Term Memory - 长期记忆
"""
from typing import Any, Dict, List, Optional, Union, Callable
from datetime import datetime
import json
import hashlib

from .base import BaseMemory, MemoryItem, MemoryType


class LongTermMemory(BaseMemory):
    """
    长期记忆 - 持久化存储的记忆
    
    特点:
    1. 持久化存储
    2. 支持向量检索 (需要embedding函数)
    3. 支持摘要压缩
    4. 用于存储用户偏好、历史事实等
    """
    
    def __init__(
        self,
        storage_backend: Optional[Any] = None,
        embedding_func: Optional[Callable[[str], List[float]]] = None,
        max_size: int = 10000
    ):
        """
        初始化长期记忆
        
        Args:
            storage_backend: 持久化存储后端
            embedding_func: 文本向量化函数
            max_size: 最大存储数量
        """
        self.storage = storage_backend
        self.embedding_func = embedding_func
        self.max_size = max_size
        
        # 内存存储 (作为缓存或无持久化时的存储)
        self._items: Dict[str, MemoryItem] = {}
        self._embeddings: Dict[str, List[float]] = {}
        
        # 索引
        self._by_type: Dict[MemoryType, List[str]] = {}
        self._by_tag: Dict[str, List[str]] = {}
    
    def add(self, item: Union[MemoryItem, str], **kwargs) -> str:
        """添加记忆"""
        if isinstance(item, str):
            item = MemoryItem(
                content=item,
                memory_type=kwargs.get("memory_type", MemoryType.FACT),
                importance=kwargs.get("importance", 0.5),
                metadata=kwargs.get("metadata", {}),
                tags=kwargs.get("tags", []),
                source=kwargs.get("source")
            )
        
        # 检查容量
        if len(self._items) >= self.max_size:
            self._evict_least_important()
        
        # 存储
        self._items[item.memory_id] = item
        
        # 生成embedding
        if self.embedding_func:
            try:
                embedding = self.embedding_func(item.content)
                self._embeddings[item.memory_id] = embedding
            except Exception:
                pass  # embedding失败不影响存储
        
        # 更新索引
        self._index_item(item)
        
        # 持久化
        if self.storage:
            self._persist_item(item)
        
        return item.memory_id
    
    def _index_item(self, item: MemoryItem) -> None:
        """索引记忆项"""
        # 类型索引
        if item.memory_type not in self._by_type:
            self._by_type[item.memory_type] = []
        self._by_type[item.memory_type].append(item.memory_id)
        
        # 标签索引
        for tag in item.tags:
            if tag not in self._by_tag:
                self._by_tag[tag] = []
            self._by_tag[tag].append(item.memory_id)
    
    def _unindex_item(self, item: MemoryItem) -> None:
        """移除索引"""
        if item.memory_type in self._by_type:
            if item.memory_id in self._by_type[item.memory_type]:
                self._by_type[item.memory_type].remove(item.memory_id)
        
        for tag in item.tags:
            if tag in self._by_tag:
                if item.memory_id in self._by_tag[tag]:
                    self._by_tag[tag].remove(item.memory_id)
    
    def _evict_least_important(self) -> None:
        """淘汰最不重要的记忆"""
        if not self._items:
            return
        
        # 找到最不重要且最少访问的
        least = min(
            self._items.values(),
            key=lambda x: (x.importance, x.access_count, x.timestamp)
        )
        
        self.remove(least.memory_id)
    
    def _persist_item(self, item: MemoryItem) -> None:
        """持久化记忆"""
        if self.storage and hasattr(self.storage, 'save'):
            data = item.to_dict()
            if item.memory_id in self._embeddings:
                data['embedding'] = self._embeddings[item.memory_id]
            self.storage.save(item.memory_id, data)
    
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        """获取记忆"""
        item = self._items.get(memory_id)
        
        # 尝试从持久化存储加载
        if not item and self.storage and hasattr(self.storage, 'load'):
            data = self.storage.load(memory_id)
            if data:
                item = MemoryItem.from_dict(data)
                self._items[memory_id] = item
                if 'embedding' in data:
                    self._embeddings[memory_id] = data['embedding']
        
        if item:
            item.access()
        
        return item
    
    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[MemoryType] = None,
        tags: Optional[List[str]] = None,
        use_semantic: bool = True,
        **kwargs
    ) -> List[MemoryItem]:
        """
        搜索记忆
        
        Args:
            query: 搜索查询
            limit: 返回数量限制
            memory_type: 类型过滤
            tags: 标签过滤
            use_semantic: 是否使用语义搜索
        """
        candidates = list(self._items.values())
        
        # 类型过滤
        if memory_type:
            type_ids = set(self._by_type.get(memory_type, []))
            candidates = [item for item in candidates if item.memory_id in type_ids]
        
        # 标签过滤
        if tags:
            tag_ids = set()
            for tag in tags:
                tag_ids.update(self._by_tag.get(tag, []))
            candidates = [item for item in candidates if item.memory_id in tag_ids]
        
        # 语义搜索
        if use_semantic and self.embedding_func and self._embeddings:
            try:
                query_embedding = self.embedding_func(query)
                scored = []
                
                for item in candidates:
                    if item.memory_id in self._embeddings:
                        score = self._cosine_similarity(
                            query_embedding,
                            self._embeddings[item.memory_id]
                        )
                        scored.append((item, score))
                
                scored.sort(key=lambda x: x[1], reverse=True)
                return [item for item, _ in scored[:limit]]
            except Exception:
                pass  # 语义搜索失败，回退到关键词搜索
        
        # 关键词搜索
        query_lower = query.lower()
        scored = []
        
        for item in candidates:
            score = 0
            if query_lower in item.content.lower():
                score += 1
            for tag in item.tags:
                if tag.lower() in query_lower:
                    score += 0.5
            if score > 0:
                scored.append((item, score + item.importance))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        return [item for item, _ in scored[:limit]]
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """计算余弦相似度"""
        dot = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a * a for a in vec1) ** 0.5
        norm2 = sum(b * b for b in vec2) ** 0.5
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)
    
    def clear(self) -> None:
        """清空记忆"""
        self._items.clear()
        self._embeddings.clear()
        self._by_type.clear()
        self._by_tag.clear()
        
        if self.storage and hasattr(self.storage, 'clear'):
            self.storage.clear()
    
    def size(self) -> int:
        """返回记忆数量"""
        return len(self._items)
    
    def remove(self, memory_id: str) -> bool:
        """删除记忆"""
        item = self._items.get(memory_id)
        if not item:
            return False
        
        self._unindex_item(item)
        del self._items[memory_id]
        
        if memory_id in self._embeddings:
            del self._embeddings[memory_id]
        
        if self.storage and hasattr(self.storage, 'delete'):
            self.storage.delete(memory_id)
        
        return True
    
    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """获取最近的记忆"""
        items = list(self._items.values())
        items.sort(key=lambda x: x.timestamp, reverse=True)
        return items[:limit]
    
    def get_by_type(self, memory_type: MemoryType, limit: int = 10) -> List[MemoryItem]:
        """按类型获取记忆"""
        ids = self._by_type.get(memory_type, [])
        items = [self._items[id] for id in ids if id in self._items]
        items.sort(key=lambda x: x.timestamp, reverse=True)
        return items[:limit]
    
    def get_by_tags(self, tags: List[str], limit: int = 10) -> List[MemoryItem]:
        """按标签获取记忆"""
        ids = set()
        for tag in tags:
            ids.update(self._by_tag.get(tag, []))
        
        items = [self._items[id] for id in ids if id in self._items]
        items.sort(key=lambda x: (x.importance, x.timestamp), reverse=True)
        return items[:limit]
    
    def summarize(
        self,
        items: List[MemoryItem],
        summarizer: Optional[Callable[[str], str]] = None
    ) -> Optional[MemoryItem]:
        """
        摘要压缩多条记忆为一条
        
        Args:
            items: 要压缩的记忆列表
            summarizer: 摘要函数
            
        Returns:
            摘要记忆项
        """
        if not items:
            return None
        
        # 合并内容
        contents = [item.content for item in items]
        combined = "\n".join(contents)
        
        # 生成摘要
        if summarizer:
            summary_content = summarizer(combined)
        else:
            # 简单截断
            summary_content = combined[:500] + "..." if len(combined) > 500 else combined
        
        # 合并标签
        all_tags = set()
        for item in items:
            all_tags.update(item.tags)
        
        # 创建摘要记忆
        summary = MemoryItem(
            content=summary_content,
            memory_type=MemoryType.SUMMARY,
            importance=max(item.importance for item in items),
            tags=list(all_tags),
            metadata={
                "source_count": len(items),
                "source_ids": [item.memory_id for item in items]
            }
        )
        
        return summary
    
    def compact(self, threshold: int = 100, summarizer: Optional[Callable] = None) -> int:
        """
        压缩记忆 - 当记忆过多时进行摘要压缩
        
        Returns:
            压缩后减少的记忆数量
        """
        if len(self._items) < threshold:
            return 0
        
        # 按类型分组压缩
        compressed_count = 0
        
        for memory_type in list(self._by_type.keys()):
            ids = self._by_type.get(memory_type, [])
            if len(ids) > threshold // len(MemoryType):
                # 获取最旧的记忆进行压缩
                items = [self._items[id] for id in ids if id in self._items]
                items.sort(key=lambda x: x.timestamp)
                
                to_compress = items[:len(items) // 2]  # 压缩一半
                
                summary = self.summarize(to_compress, summarizer)
                if summary:
                    # 删除原记忆
                    for item in to_compress:
                        self.remove(item.memory_id)
                        compressed_count += 1
                    
                    # 添加摘要
                    self.add(summary)
        
        return compressed_count
