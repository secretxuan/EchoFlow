"""
Planner - 规划器
"""
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json
import re


class PlanStatus(str, Enum):
    """计划状态"""
    PENDING = "pending"         # 待执行
    IN_PROGRESS = "in_progress" # 执行中
    COMPLETED = "completed"     # 已完成
    FAILED = "failed"           # 失败
    SKIPPED = "skipped"         # 跳过
    BLOCKED = "blocked"         # 阻塞


@dataclass
class PlanStep:
    """计划步骤"""
    step_id: str
    description: str
    action: str                             # 动作类型或工具名
    parameters: Dict[str, Any] = field(default_factory=dict)
    status: PlanStatus = PlanStatus.PENDING
    
    # 依赖关系
    dependencies: List[str] = field(default_factory=list)  # 依赖的步骤ID
    
    # 执行结果
    result: Optional[Any] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # 元数据
    priority: int = 0                       # 优先级 (越高越先)
    estimated_time: float = 0.0             # 预估时间(秒)
    retry_count: int = 0
    max_retries: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id,
            "description": self.description,
            "action": self.action,
            "parameters": self.parameters,
            "status": self.status.value,
            "dependencies": self.dependencies,
            "result": self.result,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "priority": self.priority,
            "estimated_time": self.estimated_time,
            "retry_count": self.retry_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlanStep":
        return cls(
            step_id=data["step_id"],
            description=data["description"],
            action=data["action"],
            parameters=data.get("parameters", {}),
            status=PlanStatus(data.get("status", "pending")),
            dependencies=data.get("dependencies", []),
            result=data.get("result"),
            error=data.get("error"),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            priority=data.get("priority", 0),
            estimated_time=data.get("estimated_time", 0.0),
            retry_count=data.get("retry_count", 0)
        )
    
    def is_ready(self, completed_steps: set) -> bool:
        """检查是否可以执行(依赖已满足)"""
        return all(dep in completed_steps for dep in self.dependencies)
    
    def mark_started(self) -> None:
        """标记开始执行"""
        self.status = PlanStatus.IN_PROGRESS
        self.started_at = datetime.utcnow()
    
    def mark_completed(self, result: Any = None) -> None:
        """标记完成"""
        self.status = PlanStatus.COMPLETED
        self.result = result
        self.completed_at = datetime.utcnow()
    
    def mark_failed(self, error: str) -> None:
        """标记失败"""
        self.status = PlanStatus.FAILED
        self.error = error
        self.completed_at = datetime.utcnow()


@dataclass
class Plan:
    """执行计划"""
    plan_id: str
    goal: str                               # 目标描述
    steps: List[PlanStep] = field(default_factory=list)
    
    # 状态
    status: PlanStatus = PlanStatus.PENDING
    current_step_index: int = 0
    
    # 元数据
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "goal": self.goal,
            "steps": [step.to_dict() for step in self.steps],
            "status": self.status.value,
            "current_step_index": self.current_step_index,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Plan":
        return cls(
            plan_id=data["plan_id"],
            goal=data["goal"],
            steps=[PlanStep.from_dict(s) for s in data.get("steps", [])],
            status=PlanStatus(data.get("status", "pending")),
            current_step_index=data.get("current_step_index", 0),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            metadata=data.get("metadata", {})
        )
    
    def add_step(self, step: PlanStep) -> None:
        """添加步骤"""
        self.steps.append(step)
        self.updated_at = datetime.utcnow()
    
    def get_step(self, step_id: str) -> Optional[PlanStep]:
        """获取步骤"""
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None
    
    def get_next_step(self) -> Optional[PlanStep]:
        """获取下一个可执行步骤"""
        completed = {s.step_id for s in self.steps if s.status == PlanStatus.COMPLETED}
        
        # 按优先级排序，找到第一个就绪的步骤
        ready_steps = [
            s for s in self.steps
            if s.status == PlanStatus.PENDING and s.is_ready(completed)
        ]
        
        if ready_steps:
            ready_steps.sort(key=lambda x: x.priority, reverse=True)
            return ready_steps[0]
        
        return None
    
    def get_progress(self) -> Dict[str, Any]:
        """获取进度"""
        total = len(self.steps)
        completed = sum(1 for s in self.steps if s.status == PlanStatus.COMPLETED)
        failed = sum(1 for s in self.steps if s.status == PlanStatus.FAILED)
        in_progress = sum(1 for s in self.steps if s.status == PlanStatus.IN_PROGRESS)
        
        return {
            "total": total,
            "completed": completed,
            "failed": failed,
            "in_progress": in_progress,
            "pending": total - completed - failed - in_progress,
            "progress_pct": (completed / total * 100) if total > 0 else 0
        }
    
    def is_complete(self) -> bool:
        """检查计划是否完成"""
        return all(
            s.status in (PlanStatus.COMPLETED, PlanStatus.SKIPPED)
            for s in self.steps
        )
    
    def has_failed(self) -> bool:
        """检查是否有失败"""
        return any(s.status == PlanStatus.FAILED for s in self.steps)
    
    def format_for_prompt(self) -> str:
        """格式化为Prompt"""
        lines = [f"## 执行计划: {self.goal}"]
        
        progress = self.get_progress()
        lines.append(f"进度: {progress['completed']}/{progress['total']} ({progress['progress_pct']:.0f}%)")
        lines.append("")
        
        for i, step in enumerate(self.steps, 1):
            status_icon = {
                PlanStatus.PENDING: "⏳",
                PlanStatus.IN_PROGRESS: "🔄",
                PlanStatus.COMPLETED: "✅",
                PlanStatus.FAILED: "❌",
                PlanStatus.SKIPPED: "⏭️",
                PlanStatus.BLOCKED: "🚫"
            }
            icon = status_icon.get(step.status, "")
            lines.append(f"{i}. {icon} {step.description}")
            
            if step.status == PlanStatus.FAILED and step.error:
                lines.append(f"   错误: {step.error}")
        
        return "\n".join(lines)


class Planner:
    """
    规划器 - 将任务分解为可执行步骤
    
    功能:
    1. 任务分解
    2. 步骤排序
    3. 依赖管理
    4. 动态调整
    """
    
    def __init__(
        self,
        llm_caller: Optional[Callable] = None,
        available_actions: Optional[List[str]] = None
    ):
        """
        初始化规划器
        
        Args:
            llm_caller: LLM调用函数
            available_actions: 可用动作列表
        """
        self.llm_caller = llm_caller
        self.available_actions = available_actions or []
        self._current_plan: Optional[Plan] = None
    
    @property
    def current_plan(self) -> Optional[Plan]:
        return self._current_plan
    
    async def create_plan(
        self,
        goal: str,
        context: Optional[str] = None,
        constraints: Optional[List[str]] = None
    ) -> Plan:
        """
        创建执行计划
        
        Args:
            goal: 目标描述
            context: 上下文信息
            constraints: 约束条件
        """
        if self.llm_caller:
            # 使用LLM生成计划
            plan = await self._generate_plan_with_llm(goal, context, constraints)
        else:
            # 创建简单计划
            plan = self._create_simple_plan(goal)
        
        self._current_plan = plan
        return plan
    
    async def _generate_plan_with_llm(
        self,
        goal: str,
        context: Optional[str],
        constraints: Optional[List[str]]
    ) -> Plan:
        """使用LLM生成计划"""
        prompt = self._build_planning_prompt(goal, context, constraints)
        
        messages = [
            {"role": "system", "content": "你是一个任务规划专家。请将用户的目标分解为具体的执行步骤。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await self.llm_caller(messages=messages, temperature=0.3)
        
        # 解析响应
        content = response.get("content", "")
        if not content:
            choices = response.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
        
        return self._parse_plan_response(goal, content)
    
    def _build_planning_prompt(
        self,
        goal: str,
        context: Optional[str],
        constraints: Optional[List[str]]
    ) -> str:
        """构建规划Prompt"""
        lines = [f"目标: {goal}"]
        
        if context:
            lines.append(f"\n背景信息:\n{context}")
        
        if self.available_actions:
            lines.append(f"\n可用动作: {', '.join(self.available_actions)}")
        
        if constraints:
            lines.append(f"\n约束条件:")
            for c in constraints:
                lines.append(f"- {c}")
        
        lines.append("""
请输出JSON格式的执行计划:
```json
{
    "steps": [
        {
            "step_id": "1",
            "description": "步骤描述",
            "action": "动作名称",
            "parameters": {},
            "dependencies": []
        }
    ]
}
```
""")
        
        return "\n".join(lines)
    
    def _parse_plan_response(self, goal: str, content: str) -> Plan:
        """解析LLM响应为计划"""
        import uuid
        
        plan = Plan(
            plan_id=str(uuid.uuid4())[:8],
            goal=goal
        )
        
        # 尝试提取JSON
        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                for step_data in data.get("steps", []):
                    step = PlanStep(
                        step_id=str(step_data.get("step_id", len(plan.steps) + 1)),
                        description=step_data.get("description", ""),
                        action=step_data.get("action", ""),
                        parameters=step_data.get("parameters", {}),
                        dependencies=step_data.get("dependencies", [])
                    )
                    plan.add_step(step)
                return plan
            except json.JSONDecodeError:
                pass
        
        # 回退: 解析文本格式
        lines = content.strip().split("\n")
        for i, line in enumerate(lines):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith("-")):
                # 移除序号
                desc = re.sub(r"^[\d\.\-\)\]]+\s*", "", line)
                if desc:
                    step = PlanStep(
                        step_id=str(i + 1),
                        description=desc,
                        action="execute"
                    )
                    plan.add_step(step)
        
        return plan
    
    def _create_simple_plan(self, goal: str) -> Plan:
        """创建简单计划"""
        import uuid
        
        plan = Plan(
            plan_id=str(uuid.uuid4())[:8],
            goal=goal
        )
        
        # 创建单步计划
        step = PlanStep(
            step_id="1",
            description=goal,
            action="execute"
        )
        plan.add_step(step)
        
        return plan
    
    async def update_plan(
        self,
        feedback: str,
        failed_step: Optional[str] = None
    ) -> Plan:
        """
        根据反馈更新计划
        
        Args:
            feedback: 反馈信息
            failed_step: 失败的步骤ID
        """
        if not self._current_plan:
            raise ValueError("No current plan to update")
        
        if failed_step:
            # 标记步骤失败
            step = self._current_plan.get_step(failed_step)
            if step:
                step.mark_failed(feedback)
                
                # 检查是否需要重试
                if step.retry_count < step.max_retries:
                    step.retry_count += 1
                    step.status = PlanStatus.PENDING
                    step.error = None
        
        # 如果有LLM，请求重新规划
        if self.llm_caller and self._current_plan.has_failed():
            await self._replan(feedback)
        
        return self._current_plan
    
    async def _replan(self, feedback: str) -> None:
        """重新规划"""
        if not self._current_plan:
            return
        
        prompt = f"""
当前计划执行遇到问题，请帮助调整：

原计划:
{self._current_plan.format_for_prompt()}

反馈: {feedback}

请输出调整后的计划（JSON格式）。
"""
        
        messages = [
            {"role": "system", "content": "你是一个任务规划专家。请根据反馈调整执行计划。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await self.llm_caller(messages=messages, temperature=0.3)
        content = response.get("content", "")
        
        if not content:
            choices = response.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
        
        # 解析并更新计划
        new_plan = self._parse_plan_response(self._current_plan.goal, content)
        new_plan.plan_id = self._current_plan.plan_id  # 保持ID
        self._current_plan = new_plan
    
    def get_next_action(self) -> Optional[PlanStep]:
        """获取下一个待执行步骤"""
        if self._current_plan:
            return self._current_plan.get_next_step()
        return None
    
    def mark_step_completed(self, step_id: str, result: Any = None) -> None:
        """标记步骤完成"""
        if self._current_plan:
            step = self._current_plan.get_step(step_id)
            if step:
                step.mark_completed(result)
    
    def mark_step_failed(self, step_id: str, error: str) -> None:
        """标记步骤失败"""
        if self._current_plan:
            step = self._current_plan.get_step(step_id)
            if step:
                step.mark_failed(error)
    
    def is_plan_complete(self) -> bool:
        """检查计划是否完成"""
        return self._current_plan.is_complete() if self._current_plan else True
