"""
Output Parser - 解析LLM输出
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union
import re
import json

from ..schema import Action, ActionType, ToolCall


class OutputParser(ABC):
    """输出解析器基类"""
    
    @abstractmethod
    def parse(self, output: str) -> Action:
        """
        解析LLM输出
        
        Args:
            output: LLM原始输出
            
        Returns:
            Action: 解析后的动作
        """
        pass
    
    def parse_safe(self, output: str) -> Tuple[Action, Optional[str]]:
        """
        安全解析，返回解析结果和错误信息
        """
        try:
            action = self.parse(output)
            return action, None
        except Exception as e:
            # 解析失败时返回原始响应
            return Action.respond(output), str(e)


class ReActParser(OutputParser):
    """
    ReAct格式解析器
    
    期望格式:
    ```
    Thought: 我的思考过程...
    Action: tool_name
    Action Input: {"param": "value"}
    ```
    
    或终止格式:
    ```
    Thought: 我已经有足够的信息了
    Final Answer: 最终答案...
    ```
    """
    
    # 正则模式
    THOUGHT_PATTERN = re.compile(r"Thought:\s*(.+?)(?=Action:|Final Answer:|$)", re.DOTALL | re.IGNORECASE)
    ACTION_PATTERN = re.compile(r"Action:\s*(.+?)(?=Action Input:|$)", re.DOTALL | re.IGNORECASE)
    ACTION_INPUT_PATTERN = re.compile(r"Action Input:\s*(.+?)(?=Thought:|Final Answer:|$)", re.DOTALL | re.IGNORECASE)
    FINAL_ANSWER_PATTERN = re.compile(r"Final Answer:\s*(.+?)$", re.DOTALL | re.IGNORECASE)
    
    def parse(self, output: str) -> Action:
        """解析ReAct格式输出"""
        output = output.strip()
        
        # 提取Thought
        thought = None
        thought_match = self.THOUGHT_PATTERN.search(output)
        if thought_match:
            thought = thought_match.group(1).strip()
        
        # 检查是否为最终答案
        final_match = self.FINAL_ANSWER_PATTERN.search(output)
        if final_match:
            answer = final_match.group(1).strip()
            return Action.respond(answer)
        
        # 检查是否为工具调用
        action_match = self.ACTION_PATTERN.search(output)
        if action_match:
            tool_name = action_match.group(1).strip()
            
            # 提取Action Input
            arguments = {}
            input_match = self.ACTION_INPUT_PATTERN.search(output)
            if input_match:
                input_str = input_match.group(1).strip()
                try:
                    # 尝试解析JSON
                    arguments = json.loads(input_str)
                except json.JSONDecodeError:
                    # 如果不是JSON，作为字符串参数
                    arguments = {"input": input_str}
            
            return Action.tool(tool_name, arguments, thought=thought)
        
        # 无法识别的格式，作为直接响应
        return Action.respond(output)


class JSONParser(OutputParser):
    """
    JSON格式解析器
    
    期望格式:
    ```json
    {
        "thought": "思考过程",
        "action": "tool_name" | "respond",
        "action_input": {...} | "响应内容"
    }
    ```
    """
    
    def parse(self, output: str) -> Action:
        """解析JSON格式输出"""
        output = output.strip()
        
        # 提取JSON块
        json_match = re.search(r"```json\s*(.*?)\s*```", output, re.DOTALL)
        if json_match:
            output = json_match.group(1)
        
        # 尝试找到JSON对象
        json_match = re.search(r"\{.*\}", output, re.DOTALL)
        if not json_match:
            return Action.respond(output)
        
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            return Action.respond(output)
        
        thought = data.get("thought", "")
        action = data.get("action", "respond")
        action_input = data.get("action_input", {})
        
        if action == "respond" or action == "final_answer":
            content = action_input if isinstance(action_input, str) else json.dumps(action_input, ensure_ascii=False)
            return Action.respond(content)
        
        # 工具调用
        arguments = action_input if isinstance(action_input, dict) else {"input": action_input}
        return Action.tool(action, arguments, thought=thought)


class FunctionCallParser(OutputParser):
    """
    OpenAI Function Call格式解析器
    
    解析OpenAI API返回的function_call格式
    """
    
    def parse(self, output: str) -> Action:
        """直接响应"""
        return Action.respond(output)
    
    def parse_function_call(self, function_call: Dict[str, Any]) -> Action:
        """
        解析function_call对象
        
        Args:
            function_call: OpenAI API返回的function_call对象
                {
                    "name": "tool_name",
                    "arguments": "{\"param\": \"value\"}"
                }
        """
        tool_name = function_call.get("name", "")
        arguments_str = function_call.get("arguments", "{}")
        
        try:
            arguments = json.loads(arguments_str)
        except json.JSONDecodeError:
            arguments = {"raw": arguments_str}
        
        return Action.tool(tool_name, arguments)
    
    def parse_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> Action:
        """
        解析tool_calls数组 (新版API格式)
        
        Args:
            tool_calls: 工具调用数组
                [
                    {
                        "id": "call_xxx",
                        "type": "function",
                        "function": {"name": "...", "arguments": "..."}
                    }
                ]
        """
        parsed_calls = []
        
        for tc in tool_calls:
            if tc.get("type") == "function":
                func = tc.get("function", {})
                tool_name = func.get("name", "")
                try:
                    arguments = json.loads(func.get("arguments", "{}"))
                except json.JSONDecodeError:
                    arguments = {}
                
                parsed_calls.append(ToolCall(
                    tool_name=tool_name,
                    arguments=arguments,
                    call_id=tc.get("id", "")
                ))
        
        if parsed_calls:
            return Action(
                action_type=ActionType.TOOL_CALL,
                tool_calls=parsed_calls
            )
        
        return Action.respond("")


class AutoParser(OutputParser):
    """
    自动解析器 - 自动检测并使用合适的解析器
    """
    
    def __init__(self):
        self.react_parser = ReActParser()
        self.json_parser = JSONParser()
    
    def parse(self, output: str) -> Action:
        """自动检测格式并解析"""
        output = output.strip()
        
        # 检查是否为JSON格式
        if output.startswith("{") or "```json" in output:
            action, error = self.json_parser.parse_safe(output)
            if not error:
                return action
        
        # 检查是否为ReAct格式
        if any(keyword in output.lower() for keyword in ["thought:", "action:", "final answer:"]):
            return self.react_parser.parse(output)
        
        # 默认作为直接响应
        return Action.respond(output)
