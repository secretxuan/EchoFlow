"""
Base Agent - 智能体基类
"""
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import uuid

from ..schema import Action, ActionType, Message, MessageRole, Observation
from ..tools import ToolRegistry, ToolResult


class AgentState(str, Enum):
    """智能体状态"""
    IDLE = "idle"              # 空闲
    THINKING = "thinking"      # 思考中
    EXECUTING = "executing"    # 执行中
    WAITING = "waiting"        # 等待输入
    COMPLETED = "completed"    # 已完成
    ERROR = "error"            # 错误


@dataclass
class AgentConfig:
    """智能体配置"""
    name: str = "Agent"
    description: str = "A base agent"
    max_iterations: int = 10        # 最大迭代次数
    max_tokens: int = 4096          # 最大输出token
    temperature: float = 0.7        # 温度
    timeout: float = 300.0          # 超时时间(秒)
    verbose: bool = False           # 是否输出详细日志
    
    # 工具相关
    enable_tools: bool = True       # 是否启用工具
    tool_choice: str = "auto"       # 工具选择策略: auto, none, required
    
    # 记忆相关
    enable_memory: bool = True      # 是否启用记忆
    memory_window: int = 20         # 短期记忆窗口大小
    
    # 规划相关
    enable_planning: bool = False   # 是否启用规划
    enable_reflection: bool = False # 是否启用反思


@dataclass
class AgentContext:
    """智能体执行上下文"""
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
    task: str = ""
    started_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # 执行状态
    iteration: int = 0
    state: AgentState = AgentState.IDLE
    
    # 历史记录
    messages: List[Message] = field(default_factory=list)
    actions: List[Action] = field(default_factory=list)
    observations: List[Observation] = field(default_factory=list)


class BaseAgent(ABC):
    """
    智能体基类
    
    核心职责:
    1. 管理对话历史和状态
    2. 协调工具调用
    3. 提供执行框架
    
    子类需要实现:
    - _think(): 思考/决策逻辑
    - _act(): 执行动作
    """
    
    def __init__(
        self,
        config: Optional[AgentConfig] = None,
        tool_registry: Optional[ToolRegistry] = None
    ):
        self.config = config or AgentConfig()
        self.tools = tool_registry or ToolRegistry()
        self._state = AgentState.IDLE
        self._context: Optional[AgentContext] = None
    
    @property
    def state(self) -> AgentState:
        return self._state
    
    @property
    def context(self) -> Optional[AgentContext]:
        return self._context
    
    def _set_state(self, state: AgentState) -> None:
        """设置状态"""
        self._state = state
        if self._context:
            self._context.state = state
    
    async def run(
        self,
        task: str,
        context: Optional[AgentContext] = None,
        **kwargs
    ) -> str:
        """
        执行任务 (非流式)
        
        Args:
            task: 任务描述
            context: 执行上下文
            **kwargs: 额外参数
            
        Returns:
            最终响应
        """
        result = ""
        async for chunk in self.run_stream(task, context, **kwargs):
            result += chunk
        return result
    
    async def run_stream(
        self,
        task: str,
        context: Optional[AgentContext] = None,
        **kwargs
    ) -> AsyncIterator[str]:
        """
        执行任务 (流式)
        
        Args:
            task: 任务描述
            context: 执行上下文
            **kwargs: 额外参数
            
        Yields:
            响应片段
        """
        # 初始化上下文
        self._context = context or AgentContext()
        self._context.task = task
        self._set_state(AgentState.THINKING)
        
        try:
            # 执行主循环
            async for chunk in self._execute_loop(task, **kwargs):
                yield chunk
            
            self._set_state(AgentState.COMPLETED)
            
        except Exception as e:
            self._set_state(AgentState.ERROR)
            raise
    
    async def _execute_loop(self, task: str, **kwargs) -> AsyncIterator[str]:
        """
        执行循环 - 核心ReAct循环
        
        流程:
        1. Think: 思考下一步动作
        2. Act: 执行动作
        3. Observe: 观察结果
        4. 重复直到完成或达到最大迭代
        """
        iteration = 0
        
        while iteration < self.config.max_iterations:
            iteration += 1
            self._context.iteration = iteration
            
            if self.config.verbose:
                print(f"\n=== Iteration {iteration} ===")
            
            # Think: 决定下一步动作
            self._set_state(AgentState.THINKING)
            action = await self._think(task, **kwargs)
            self._context.actions.append(action)
            
            if self.config.verbose:
                print(f"Action: {action.action_type.value}")
                if action.thought:
                    print(f"Thought: {action.thought}")
            
            # 检查是否为终止动作
            if action.is_terminal():
                # 流式输出最终响应
                async for chunk in self._stream_response(action, **kwargs):
                    yield chunk
                break
            
            # Act: 执行动作
            self._set_state(AgentState.EXECUTING)
            observation = await self._act(action, **kwargs)
            self._context.observations.append(observation)
            
            if self.config.verbose:
                print(f"Observation: {observation.result if observation.success else observation.error}")
            
            # 将观察结果添加到消息历史
            obs_message = Message.tool_result(
                tool_name=observation.tool_name,
                call_id=observation.call_id,
                result=observation.result,
                success=observation.success,
                error=observation.error
            )
            self._context.messages.append(obs_message)
        
        else:
            # 达到最大迭代次数
            yield "\n[达到最大迭代次数，任务可能未完全完成]"
    
    @abstractmethod
    async def _think(self, task: str, **kwargs) -> Action:
        """
        思考 - 决定下一步动作
        
        Args:
            task: 当前任务
            **kwargs: 额外参数
            
        Returns:
            Action: 下一步动作
        """
        pass
    
    async def _act(self, action: Action, **kwargs) -> Observation:
        """
        执行动作
        
        Args:
            action: 要执行的动作
            **kwargs: 额外参数
            
        Returns:
            Observation: 执行结果
        """
        if action.action_type == ActionType.TOOL_CALL and action.tool_calls:
            # 执行工具调用
            tool_call = action.tool_calls[0]  # 暂时只处理第一个
            result = await self.tools.execute(
                tool_call.tool_name,
                **tool_call.arguments
            )
            
            return Observation(
                tool_name=tool_call.tool_name,
                call_id=tool_call.call_id,
                result=result.data if result.success else None,
                success=result.success,
                error=result.error,
                execution_time=result.execution_time
            )
        
        # 非工具动作返回空观察
        return Observation(
            tool_name="none",
            call_id="",
            result=action.content,
            success=True
        )
    
    async def _stream_response(self, action: Action, **kwargs) -> AsyncIterator[str]:
        """
        流式输出响应
        
        默认实现直接输出内容，子类可以覆盖实现真正的流式输出
        """
        yield action.content
    
    def add_message(self, message: Message) -> None:
        """添加消息到历史"""
        if self._context:
            self._context.messages.append(message)
    
    def get_messages(self, limit: Optional[int] = None) -> List[Message]:
        """获取消息历史"""
        if not self._context:
            return []
        
        messages = self._context.messages
        if limit:
            messages = messages[-limit:]
        return messages
    
    def clear_messages(self) -> None:
        """清空消息历史"""
        if self._context:
            self._context.messages.clear()
    
    def register_tool(self, tool: Any, category: str = "default") -> None:
        """注册工具"""
        self.tools.register(tool, category)
    
    def get_available_tools(self) -> List[str]:
        """获取可用工具列表"""
        return self.tools.list_names()
