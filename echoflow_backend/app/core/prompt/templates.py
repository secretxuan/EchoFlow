"""
Prompt Templates - 提示词模板
"""
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field
import re
import string


@dataclass
class PromptTemplate:
    """
    提示词模板
    
    支持变量替换和条件渲染
    """
    template: str
    name: str = ""
    description: str = ""
    required_vars: List[str] = field(default_factory=list)
    default_vars: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.required_vars:
            # 自动检测变量
            self.required_vars = self._extract_variables()
    
    def _extract_variables(self) -> List[str]:
        """提取模板中的变量"""
        # 匹配 {var} 和 {{var}} 格式
        pattern = r"\{(\w+)\}"
        matches = re.findall(pattern, self.template)
        return list(set(matches))
    
    def render(self, **kwargs) -> str:
        """
        渲染模板
        
        Args:
            **kwargs: 变量值
            
        Returns:
            渲染后的字符串
        """
        # 合并默认值和传入值
        variables = {**self.default_vars, **kwargs}
        
        # 检查必需变量
        missing = [v for v in self.required_vars if v not in variables and v not in self.default_vars]
        if missing:
            raise ValueError(f"缺少必需变量: {', '.join(missing)}")
        
        # 渲染
        result = self.template
        for key, value in variables.items():
            # 处理列表
            if isinstance(value, list):
                value = "\n".join(str(v) for v in value)
            # 处理字典
            elif isinstance(value, dict):
                import json
                value = json.dumps(value, ensure_ascii=False, indent=2)
            
            result = result.replace(f"{{{key}}}", str(value))
        
        # 处理条件块 {?var}...{/var}
        result = self._render_conditionals(result, variables)
        
        return result
    
    def _render_conditionals(self, text: str, variables: Dict[str, Any]) -> str:
        """渲染条件块"""
        # 匹配 {?var}content{/var}
        pattern = r"\{\?(\w+)\}(.*?)\{/\1\}"
        
        def replacer(match):
            var_name = match.group(1)
            content = match.group(2)
            
            if var_name in variables and variables[var_name]:
                return content
            return ""
        
        return re.sub(pattern, replacer, text, flags=re.DOTALL)
    
    def format(self, **kwargs) -> str:
        """render的别名"""
        return self.render(**kwargs)
    
    def __str__(self) -> str:
        return self.template
    
    @classmethod
    def from_string(cls, template: str, name: str = "") -> "PromptTemplate":
        """从字符串创建模板"""
        return cls(template=template, name=name)


class PromptBuilder:
    """
    提示词构建器 - 链式构建复杂提示词
    """
    
    def __init__(self):
        self._sections: List[str] = []
        self._variables: Dict[str, Any] = {}
    
    def add_section(self, title: str, content: str) -> "PromptBuilder":
        """添加章节"""
        self._sections.append(f"## {title}\n{content}")
        return self
    
    def add_text(self, text: str) -> "PromptBuilder":
        """添加文本"""
        self._sections.append(text)
        return self
    
    def add_list(self, title: str, items: List[str], ordered: bool = False) -> "PromptBuilder":
        """添加列表"""
        if ordered:
            list_text = "\n".join(f"{i+1}. {item}" for i, item in enumerate(items))
        else:
            list_text = "\n".join(f"- {item}" for item in items)
        
        self._sections.append(f"## {title}\n{list_text}")
        return self
    
    def add_code(self, code: str, language: str = "") -> "PromptBuilder":
        """添加代码块"""
        self._sections.append(f"```{language}\n{code}\n```")
        return self
    
    def add_example(self, input_text: str, output_text: str) -> "PromptBuilder":
        """添加示例"""
        self._sections.append(f"输入: {input_text}\n输出: {output_text}")
        return self
    
    def add_variable(self, name: str, value: Any) -> "PromptBuilder":
        """添加变量"""
        self._variables[name] = value
        return self
    
    def add_role(self, role: str) -> "PromptBuilder":
        """添加角色定义"""
        self._sections.insert(0, f"你是{role}。")
        return self
    
    def add_task(self, task: str) -> "PromptBuilder":
        """添加任务说明"""
        self._sections.append(f"## 任务\n{task}")
        return self
    
    def add_constraints(self, constraints: List[str]) -> "PromptBuilder":
        """添加约束条件"""
        return self.add_list("约束条件", constraints)
    
    def add_output_format(self, format_desc: str) -> "PromptBuilder":
        """添加输出格式说明"""
        self._sections.append(f"## 输出格式\n{format_desc}")
        return self
    
    def build(self) -> str:
        """构建最终提示词"""
        result = "\n\n".join(self._sections)
        
        # 替换变量
        for key, value in self._variables.items():
            if isinstance(value, list):
                value = "\n".join(str(v) for v in value)
            elif isinstance(value, dict):
                import json
                value = json.dumps(value, ensure_ascii=False, indent=2)
            result = result.replace(f"{{{key}}}", str(value))
        
        return result
    
    def to_template(self, name: str = "") -> PromptTemplate:
        """转换为模板"""
        return PromptTemplate(
            template=self.build(),
            name=name,
            default_vars=dict(self._variables)
        )
    
    def clear(self) -> "PromptBuilder":
        """清空"""
        self._sections.clear()
        self._variables.clear()
        return self


# 预定义模板
REACT_TEMPLATE = PromptTemplate(
    name="react",
    template="""你是一个智能助手，能够使用工具来完成任务。

## 可用工具
{tools}

## 响应格式

使用工具时:
```
Thought: 分析当前情况
Action: 工具名称
Action Input: {{"参数": "值"}}
```

给出最终答案时:
```
Thought: 总结分析
Final Answer: 最终答案
```

## 任务
{task}

{?context}
## 上下文
{context}
{/context}

请开始执行任务。
""",
    required_vars=["tools", "task"]
)

ANALYSIS_TEMPLATE = PromptTemplate(
    name="analysis",
    template="""你是一个数据分析专家。

## 数据
{data}

## 分析要求
{requirements}

{?format}
## 输出格式
{format}
{/format}

请进行分析并给出结论。
""",
    required_vars=["data", "requirements"]
)

SUMMARY_TEMPLATE = PromptTemplate(
    name="summary",
    template="""请对以下内容进行摘要：

{content}

要求：
- 保留关键信息
- 语言简洁
- 长度控制在{max_length}字以内

摘要：
""",
    required_vars=["content"],
    default_vars={"max_length": "200"}
)
