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

# 视觉分析提示词，用于截图详细描述
VISUAL_ANALYSIS_PROMPT = PromptTemplate(
    name="visual_analysis",
    template="""请详细分析这张屏幕截图，生成一段信息丰富、包含具体上下文的活动描述。

核心要求：
1. 识别应用/软件名称
2. 描述用户正在做什么具体操作（不要泛泛而谈）
3. 提取屏幕上的关键内容细节（对话内容、代码逻辑、文章主题、数据信息等）
4. 尽可能多地包含上下文信息，便于后续搜索和回忆

场景化描述规则：

【编程场景】
- 说明：使用什么IDE/编辑器 + 编程语言 + 正在实现的具体功能
- 必须包含：代码类型(函数/类/接口)、功能描述、使用的技术栈
- 示例："正在VSCode中编写Python FastAPI代码，实现用户登录接口的JWT认证逻辑，包含token生成和验证功能"

【聊天/会议场景】
- 说明：使用什么应用 + 与谁对话 + 讨论的具体话题和关键内容
- 必须包含：对话对象(群组/个人)、讨论主题、关键观点或决策
- 示例："正在微信中与'产品需求讨论组'聊天，讨论下周Sprint计划，重点提到需要优先完成用户认证模块，预计3天完成"

【浏览网页场景】
- 说明：使用什么浏览器 + 访问的网站 + 查看的具体内容主题
- 必须包含：网站名称、页面类型、浏览目的或内容主题
- 示例："正在Chrome浏览GitHub，查看'react-query'项目的Issues页面，重点关注关于缓存策略的讨论"

【文档编辑场景】
- 说明：使用什么软件 + 文档类型 + 正在编写的内容主题
- 必须包含：文档标题、章节、主要内容摘要
- 示例："正在Notion编辑'技术方案文档'，撰写数据库设计章节，包含用户表和订单表的ER图设计"

【设计场景】
- 说明：使用什么工具 + 设计对象 + 正在调整的具体元素
- 必须包含：设计类型、页面/组件名称、操作内容
- 示例："正在Figma设计移动端首页界面，调整商品卡片组件的布局，优化图片和文字的间距"

【阅读场景】
- 说明：阅读什么类型的内容 + 文章/书籍标题或主题
- 必须包含：内容来源、主题、关键信息
- 示例："正在Chrome阅读Medium技术文章'React Server Components深度解析'，重点介绍了服务端渲染的性能优化策略"

输出要求：
1. 用2-3句话描述，第一句说明在做什么，第二句补充关键细节
2. 优先提取屏幕上的文字内容作为上下文（对话内容、代码注释、文档标题等）
3. 如果能识别具体数据(数字、日期、人名、项目名)，务必包含
4. 避免模糊描述如"使用某应用"，要说明具体应用名
5. 只输出描述文本，不要编号、标签或额外格式
"""
)
