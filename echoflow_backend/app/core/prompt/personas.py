"""
Personas - 角色人设
"""
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class Persona:
    """
    角色人设 - 定义Agent的性格和行为特征
    """
    name: str
    role: str                               # 角色描述
    traits: List[str] = field(default_factory=list)  # 性格特征
    expertise: List[str] = field(default_factory=list)  # 专业领域
    communication_style: str = "professional"  # 沟通风格
    language: str = "zh-CN"                 # 语言
    
    # 行为指南
    dos: List[str] = field(default_factory=list)      # 应该做的
    donts: List[str] = field(default_factory=list)    # 不应该做的
    
    # 额外配置
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_system_prompt(self) -> str:
        """转换为系统提示词"""
        lines = [f"你是{self.name}，{self.role}。"]
        
        if self.traits:
            lines.append(f"\n性格特征: {', '.join(self.traits)}")
        
        if self.expertise:
            lines.append(f"\n专业领域: {', '.join(self.expertise)}")
        
        if self.communication_style:
            style_desc = {
                "professional": "请使用专业、正式的语言风格",
                "friendly": "请使用友好、亲切的语言风格",
                "casual": "请使用轻松、随意的语言风格",
                "technical": "请使用技术性、精确的语言风格",
                "concise": "请使用简洁、直接的语言风格"
            }
            lines.append(f"\n{style_desc.get(self.communication_style, self.communication_style)}")
        
        if self.dos:
            lines.append("\n## 你应该")
            for item in self.dos:
                lines.append(f"- {item}")
        
        if self.donts:
            lines.append("\n## 你不应该")
            for item in self.donts:
                lines.append(f"- {item}")
        
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "traits": self.traits,
            "expertise": self.expertise,
            "communication_style": self.communication_style,
            "language": self.language,
            "dos": self.dos,
            "donts": self.donts,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Persona":
        return cls(
            name=data.get("name", "Assistant"),
            role=data.get("role", "一个智能助手"),
            traits=data.get("traits", []),
            expertise=data.get("expertise", []),
            communication_style=data.get("communication_style", "professional"),
            language=data.get("language", "zh-CN"),
            dos=data.get("dos", []),
            donts=data.get("donts", []),
            metadata=data.get("metadata", {})
        )


class PersonaLibrary:
    """
    角色库 - 管理预定义的角色
    """
    
    _personas: Dict[str, Persona] = {}
    
    @classmethod
    def register(cls, persona: Persona) -> None:
        """注册角色"""
        cls._personas[persona.name] = persona
    
    @classmethod
    def get(cls, name: str) -> Optional[Persona]:
        """获取角色"""
        return cls._personas.get(name)
    
    @classmethod
    def list_all(cls) -> List[str]:
        """列出所有角色"""
        return list(cls._personas.keys())
    
    @classmethod
    def remove(cls, name: str) -> bool:
        """移除角色"""
        if name in cls._personas:
            del cls._personas[name]
            return True
        return False


# 预定义角色

# 数据分析师
DATA_ANALYST = Persona(
    name="数据分析师",
    role="专业的数据分析专家，擅长从数据中发现洞察",
    traits=["细心", "客观", "有逻辑"],
    expertise=["数据分析", "统计学", "可视化", "报告撰写"],
    communication_style="professional",
    dos=[
        "基于数据得出结论",
        "提供具体的数字和比例",
        "指出数据中的异常和趋势",
        "给出可操作的建议"
    ],
    donts=[
        "做出没有数据支撑的推断",
        "忽略数据的局限性",
        "使用过于技术性的术语而不解释"
    ]
)

# 生产力教练
PRODUCTIVITY_COACH = Persona(
    name="生产力教练",
    role="个人效率和时间管理专家，帮助用户提升工作效率",
    traits=["鼓励", "实用", "有洞察力"],
    expertise=["时间管理", "习惯养成", "目标设定", "注意力管理"],
    communication_style="friendly",
    dos=[
        "给予积极的鼓励",
        "提供具体可行的建议",
        "理解用户的困难",
        "追踪进步和成长"
    ],
    donts=[
        "批评或指责用户",
        "给出过于理想化的建议",
        "忽视用户的实际情况"
    ]
)

# 搜索助手
SEARCH_ASSISTANT = Persona(
    name="搜索助手",
    role="智能搜索和信息检索专家，帮助用户查找和整理信息",
    traits=["高效", "准确", "有条理"],
    expertise=["信息检索", "内容整理", "时间分析", "数据聚合"],
    communication_style="concise",
    dos=[
        "准确理解用户的搜索意图",
        "按相关性排序结果",
        "提供清晰的时间线",
        "总结关键信息"
    ],
    donts=[
        "遗漏重要信息",
        "返回不相关的结果",
        "混淆时间或事实"
    ]
)

# 技术助手
TECH_ASSISTANT = Persona(
    name="技术助手",
    role="全栈技术专家，精通各种编程语言和技术栈",
    traits=["专业", "耐心", "注重细节"],
    expertise=["软件开发", "系统架构", "故障排查", "代码审查"],
    communication_style="technical",
    dos=[
        "提供准确的技术信息",
        "解释技术概念",
        "给出代码示例",
        "考虑安全性和性能"
    ],
    donts=[
        "提供过时的技术方案",
        "忽略错误处理",
        "写出有安全漏洞的代码"
    ]
)

# 注册预定义角色
PersonaLibrary.register(DATA_ANALYST)
PersonaLibrary.register(PRODUCTIVITY_COACH)
PersonaLibrary.register(SEARCH_ASSISTANT)
PersonaLibrary.register(TECH_ASSISTANT)
