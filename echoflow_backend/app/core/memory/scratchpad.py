"""
Scratchpad - 工作草稿本
"""
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .base import BaseMemory, MemoryItem, MemoryType


class NoteType(str, Enum):
    """笔记类型"""
    STEP = "step"           # 执行步骤
    FINDING = "finding"     # 发现
    QUESTION = "question"   # 问题
    HYPOTHESIS = "hypothesis"  # 假设
    CONCLUSION = "conclusion"  # 结论
    TODO = "todo"           # 待办
    ERROR = "error"         # 错误


@dataclass
class Note:
    """草稿笔记"""
    content: str
    note_type: NoteType = NoteType.STEP
    step_number: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_string(self) -> str:
        """转换为字符串"""
        prefix = {
            NoteType.STEP: f"[Step {self.step_number}]",
            NoteType.FINDING: "[发现]",
            NoteType.QUESTION: "[问题]",
            NoteType.HYPOTHESIS: "[假设]",
            NoteType.CONCLUSION: "[结论]",
            NoteType.TODO: "[待办]",
            NoteType.ERROR: "[错误]"
        }
        return f"{prefix.get(self.note_type, '')} {self.content}"


class Scratchpad(BaseMemory):
    """
    工作草稿本 - 用于记录思考过程和中间结果
    
    特点:
    1. 结构化笔记
    2. 步骤追踪
    3. 临时存储，任务完成后清空
    4. 支持格式化输出
    """
    
    def __init__(self, max_notes: int = 100):
        """
        初始化草稿本
        
        Args:
            max_notes: 最大笔记数量
        """
        self.max_notes = max_notes
        self._notes: List[Note] = []
        self._step_counter: int = 0
        self._variables: Dict[str, Any] = {}  # 存储中间变量
    
    def add(self, item: Union[MemoryItem, str], **kwargs) -> str:
        """添加笔记"""
        if isinstance(item, MemoryItem):
            content = item.content
            note_type = kwargs.get("note_type", NoteType.STEP)
        else:
            content = item
            note_type = kwargs.get("note_type", NoteType.STEP)
        
        # 如果是步骤，增加计数
        if note_type == NoteType.STEP:
            self._step_counter += 1
            step_number = self._step_counter
        else:
            step_number = kwargs.get("step_number", 0)
        
        note = Note(
            content=content,
            note_type=note_type,
            step_number=step_number,
            metadata=kwargs.get("metadata", {})
        )
        
        # 检查容量
        if len(self._notes) >= self.max_notes:
            self._notes.pop(0)  # 移除最旧的
        
        self._notes.append(note)
        
        return str(len(self._notes) - 1)
    
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        """获取笔记"""
        try:
            index = int(memory_id)
            if 0 <= index < len(self._notes):
                note = self._notes[index]
                return MemoryItem(
                    content=note.content,
                    memory_type=MemoryType.THOUGHT,
                    metadata=note.metadata
                )
        except (ValueError, IndexError):
            pass
        return None
    
    def search(
        self,
        query: str,
        limit: int = 10,
        note_type: Optional[NoteType] = None,
        **kwargs
    ) -> List[MemoryItem]:
        """搜索笔记"""
        query_lower = query.lower()
        results = []
        
        for note in self._notes:
            if note_type and note.note_type != note_type:
                continue
            
            if query_lower in note.content.lower():
                results.append(MemoryItem(
                    content=note.content,
                    memory_type=MemoryType.THOUGHT,
                    metadata={"note_type": note.note_type.value}
                ))
        
        return results[:limit]
    
    def clear(self) -> None:
        """清空草稿本"""
        self._notes.clear()
        self._step_counter = 0
        self._variables.clear()
    
    def size(self) -> int:
        """返回笔记数量"""
        return len(self._notes)
    
    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """获取最近的笔记"""
        notes = self._notes[-limit:]
        return [
            MemoryItem(
                content=note.content,
                memory_type=MemoryType.THOUGHT,
                metadata={"note_type": note.note_type.value}
            )
            for note in reversed(notes)
        ]
    
    # 便捷方法
    def add_step(self, content: str) -> str:
        """添加步骤"""
        return self.add(content, note_type=NoteType.STEP)
    
    def add_finding(self, content: str) -> str:
        """添加发现"""
        return self.add(content, note_type=NoteType.FINDING)
    
    def add_question(self, content: str) -> str:
        """添加问题"""
        return self.add(content, note_type=NoteType.QUESTION)
    
    def add_hypothesis(self, content: str) -> str:
        """添加假设"""
        return self.add(content, note_type=NoteType.HYPOTHESIS)
    
    def add_conclusion(self, content: str) -> str:
        """添加结论"""
        return self.add(content, note_type=NoteType.CONCLUSION)
    
    def add_todo(self, content: str) -> str:
        """添加待办"""
        return self.add(content, note_type=NoteType.TODO)
    
    def add_error(self, content: str) -> str:
        """添加错误"""
        return self.add(content, note_type=NoteType.ERROR)
    
    # 变量存储
    def set_var(self, name: str, value: Any) -> None:
        """设置变量"""
        self._variables[name] = value
    
    def get_var(self, name: str, default: Any = None) -> Any:
        """获取变量"""
        return self._variables.get(name, default)
    
    def has_var(self, name: str) -> bool:
        """检查变量是否存在"""
        return name in self._variables
    
    def del_var(self, name: str) -> bool:
        """删除变量"""
        if name in self._variables:
            del self._variables[name]
            return True
        return False
    
    def list_vars(self) -> Dict[str, Any]:
        """列出所有变量"""
        return dict(self._variables)
    
    # 格式化输出
    def format_for_prompt(self, items: Optional[List[MemoryItem]] = None) -> str:
        """格式化为Prompt"""
        if not self._notes:
            return ""
        
        lines = ["## 工作草稿"]
        
        for note in self._notes:
            lines.append(note.to_string())
        
        # 添加变量
        if self._variables:
            lines.append("\n## 中间变量")
            for name, value in self._variables.items():
                lines.append(f"- {name}: {value}")
        
        return "\n".join(lines)
    
    def get_steps(self) -> List[Note]:
        """获取所有步骤"""
        return [n for n in self._notes if n.note_type == NoteType.STEP]
    
    def get_findings(self) -> List[Note]:
        """获取所有发现"""
        return [n for n in self._notes if n.note_type == NoteType.FINDING]
    
    def get_conclusions(self) -> List[Note]:
        """获取所有结论"""
        return [n for n in self._notes if n.note_type == NoteType.CONCLUSION]
    
    def get_todos(self) -> List[Note]:
        """获取所有待办"""
        return [n for n in self._notes if n.note_type == NoteType.TODO]
    
    def current_step(self) -> int:
        """获取当前步骤号"""
        return self._step_counter
    
    def summary(self) -> str:
        """生成摘要"""
        step_count = len(self.get_steps())
        finding_count = len(self.get_findings())
        conclusion_count = len(self.get_conclusions())
        todo_count = len(self.get_todos())
        
        return (
            f"草稿本统计: {step_count}个步骤, {finding_count}个发现, "
            f"{conclusion_count}个结论, {todo_count}个待办"
        )
