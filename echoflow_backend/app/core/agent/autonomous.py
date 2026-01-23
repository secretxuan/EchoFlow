"""
Autonomous Agent - 自主智能体实现
"""
from typing import Any, AsyncIterator, Dict, List, Optional, Callable
from dataclasses import dataclass, field
import json
import asyncio

from .base import BaseAgent, AgentConfig, AgentContext, AgentState
from .output_parser import OutputParser, AutoParser, FunctionCallParser
from ..schema import Action, ActionType, Message, MessageRole, Observation
from ..tools import ToolRegistry, ToolResult


@dataclass
class AutonomousAgentConfig(AgentConfig):
    """自主智能体配置"""
    name: str = "AutonomousAgent"
    description: str = "A self-directing autonomous agent"
    
    # ReAct配置
    use_react_format: bool = True       # 使用ReAct格式
    use_function_calling: bool = False  # 使用Function Calling
    
    # 自主性配置
    auto_retry: bool = True             # 自动重试失败
    max_retries: int = 3                # 最大重试次数
    
    # 流式输出
    stream_thoughts: bool = False       # 是否流式输出思考过程


class AutonomousAgent(BaseAgent):
    """
    自主智能体 - 实现ReAct/OODA循环
    
    特点:
    1. 自主决策下一步动作
    2. 支持多种输出格式(ReAct, JSON, Function Calling)
    3. 流式响应
    4. 错误自动重试
    """
    
    def __init__(
        self,
        config: Optional[AutonomousAgentConfig] = None,
        tool_registry: Optional[ToolRegistry] = None,
        llm_caller: Optional[Callable] = None,
        output_parser: Optional[OutputParser] = None
    ):
        super().__init__(config or AutonomousAgentConfig(), tool_registry)
        self.llm_caller = llm_caller
        self.output_parser = output_parser or AutoParser()
        self.function_parser = FunctionCallParser()
        
        # 系统提示词
        self._system_prompt: Optional[str] = None
    
    @property
    def autonomous_config(self) -> AutonomousAgentConfig:
        return self.config
    
    def set_system_prompt(self, prompt: str) -> None:
        """设置系统提示词"""
        self._system_prompt = prompt
    
    def set_llm_caller(self, caller: Callable) -> None:
        """设置LLM调用器"""
        self.llm_caller = caller
    
    async def _think(self, task: str, **kwargs) -> Action:
        """
        思考 - 调用LLM决定下一步动作
        """
        if not self.llm_caller:
            raise ValueError("LLM caller not set")
        
        # 构建消息
        messages = self._build_messages(task)
        
        # 准备工具定义
        tools = None
        if self.config.enable_tools and self.autonomous_config.use_function_calling:
            tools = self.tools.to_function_schemas()
        
        # 调用LLM
        response = await self._call_llm(messages, tools=tools, **kwargs)
        
        # 解析响应
        action = self._parse_response(response)
        
        # 记录到消息历史
        if action.thought:
            self._context.messages.append(Message.assistant(
                f"Thought: {action.thought}"
            ))
        
        return action
    
    def _build_messages(self, task: str) -> List[Dict[str, Any]]:
        """构建LLM消息"""
        messages = []
        
        # 系统提示
        system_prompt = self._build_system_prompt()
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # 用户任务
        messages.append({"role": "user", "content": task})
        
        # 历史消息
        for msg in self._context.messages:
            messages.append(msg.to_llm_format())
        
        return messages
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        parts = []
        
        # 自定义系统提示
        if self._system_prompt:
            parts.append(self._system_prompt)
        
        # 工具描述
        if self.config.enable_tools and not self.autonomous_config.use_function_calling:
            tools_desc = self.tools.to_prompt_description()
            if tools_desc:
                parts.append(f"\n## 可用工具\n{tools_desc}")
        
        # ReAct格式说明
        if self.autonomous_config.use_react_format and not self.autonomous_config.use_function_calling:
            parts.append("""
## 响应格式

请使用以下格式响应：

如果需要使用工具：
```
Thought: 分析当前情况，思考需要做什么
Action: 工具名称
Action Input: {"参数名": "参数值"}
```

如果已准备好给出最终答案：
```
Thought: 总结我的分析
Final Answer: 你的最终答案
```

重要：每次只执行一个动作，等待观察结果后再决定下一步。
""")
        
        return "\n".join(parts)
    
    async def _call_llm(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """调用LLM"""
        # 调用配置的LLM caller
        response = await self.llm_caller(
            messages=messages,
            tools=tools,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            **kwargs
        )
        return response
    
    def _parse_response(self, response: Dict[str, Any]) -> Action:
        """解析LLM响应"""
        # 检查是否有tool_calls (Function Calling格式)
        if "tool_calls" in response and response["tool_calls"]:
            return self.function_parser.parse_tool_calls(response["tool_calls"])
        
        # 检查是否有function_call (旧版格式)
        if "function_call" in response and response["function_call"]:
            return self.function_parser.parse_function_call(response["function_call"])
        
        # 获取文本内容
        content = response.get("content", "")
        if not content:
            # 尝试从choices中获取
            choices = response.get("choices", [])
            if choices:
                message = choices[0].get("message", {})
                content = message.get("content", "")
                
                # 检查message中的tool_calls
                if "tool_calls" in message and message["tool_calls"]:
                    return self.function_parser.parse_tool_calls(message["tool_calls"])
        
        # 使用配置的解析器
        return self.output_parser.parse(content)
    
    async def _act(self, action: Action, **kwargs) -> Observation:
        """执行动作"""
        if action.action_type == ActionType.TOOL_CALL and action.tool_calls:
            tool_call = action.tool_calls[0]
            
            # 执行工具
            result = await self.tools.execute(
                tool_call.tool_name,
                **tool_call.arguments
            )
            
            observation = Observation(
                tool_name=tool_call.tool_name,
                call_id=tool_call.call_id,
                result=result.data if result.success else None,
                success=result.success,
                error=result.error,
                execution_time=result.execution_time
            )
            
            # 自动重试
            if not result.success and self.autonomous_config.auto_retry:
                for retry in range(self.autonomous_config.max_retries):
                    if self.config.verbose:
                        print(f"Retry {retry + 1}/{self.autonomous_config.max_retries}")
                    
                    result = await self.tools.execute(
                        tool_call.tool_name,
                        **tool_call.arguments
                    )
                    
                    if result.success:
                        observation = Observation(
                            tool_name=tool_call.tool_name,
                            call_id=tool_call.call_id,
                            result=result.data,
                            success=True,
                            execution_time=result.execution_time
                        )
                        break
            
            return observation
        
        return await super()._act(action, **kwargs)
    
    async def _stream_response(self, action: Action, **kwargs) -> AsyncIterator[str]:
        """流式输出响应"""
        content = action.content
        
        # 如果配置了流式输出思考过程
        if self.autonomous_config.stream_thoughts and action.thought:
            yield f"💭 {action.thought}\n\n"
        
        # 输出最终内容
        yield content
    
    async def run_with_callback(
        self,
        task: str,
        on_thought: Optional[Callable[[str], None]] = None,
        on_action: Optional[Callable[[Action], None]] = None,
        on_observation: Optional[Callable[[Observation], None]] = None,
        **kwargs
    ) -> str:
        """
        带回调的执行
        
        Args:
            task: 任务
            on_thought: 思考回调
            on_action: 动作回调
            on_observation: 观察回调
        """
        self._context = AgentContext()
        self._context.task = task
        self._set_state(AgentState.THINKING)
        
        result = ""
        iteration = 0
        
        try:
            while iteration < self.config.max_iterations:
                iteration += 1
                self._context.iteration = iteration
                
                # Think
                self._set_state(AgentState.THINKING)
                action = await self._think(task, **kwargs)
                self._context.actions.append(action)
                
                if on_thought and action.thought:
                    on_thought(action.thought)
                
                if on_action:
                    on_action(action)
                
                if action.is_terminal():
                    result = action.content
                    break
                
                # Act
                self._set_state(AgentState.EXECUTING)
                observation = await self._act(action, **kwargs)
                self._context.observations.append(observation)
                
                if on_observation:
                    on_observation(observation)
                
                # 添加到消息历史
                self._context.messages.append(Message.tool_result(
                    tool_name=observation.tool_name,
                    call_id=observation.call_id,
                    result=observation.result,
                    success=observation.success,
                    error=observation.error
                ))
            
            self._set_state(AgentState.COMPLETED)
            
        except Exception as e:
            self._set_state(AgentState.ERROR)
            raise
        
        return result
