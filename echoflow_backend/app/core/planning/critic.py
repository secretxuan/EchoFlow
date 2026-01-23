"""
Critic - 批评者/评估器
"""
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json
import re


class EvaluationLevel(str, Enum):
    """评估等级"""
    EXCELLENT = "excellent"     # 优秀
    GOOD = "good"               # 良好
    ACCEPTABLE = "acceptable"   # 可接受
    POOR = "poor"               # 较差
    FAILED = "failed"           # 失败


@dataclass
class Evaluation:
    """评估结果"""
    level: EvaluationLevel
    score: float                            # 0-1分数
    summary: str                            # 摘要
    details: Dict[str, Any] = field(default_factory=dict)
    suggestions: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level.value,
            "score": self.score,
            "summary": self.summary,
            "details": self.details,
            "suggestions": self.suggestions,
            "timestamp": self.timestamp.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Evaluation":
        return cls(
            level=EvaluationLevel(data.get("level", "acceptable")),
            score=data.get("score", 0.5),
            summary=data.get("summary", ""),
            details=data.get("details", {}),
            suggestions=data.get("suggestions", []),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow()
        )
    
    def is_acceptable(self) -> bool:
        """是否可接受"""
        return self.level in (EvaluationLevel.EXCELLENT, EvaluationLevel.GOOD, EvaluationLevel.ACCEPTABLE)
    
    def needs_improvement(self) -> bool:
        """是否需要改进"""
        return self.level in (EvaluationLevel.POOR, EvaluationLevel.FAILED)
    
    def format_for_prompt(self) -> str:
        """格式化为Prompt"""
        level_icon = {
            EvaluationLevel.EXCELLENT: "🌟",
            EvaluationLevel.GOOD: "✅",
            EvaluationLevel.ACCEPTABLE: "👍",
            EvaluationLevel.POOR: "⚠️",
            EvaluationLevel.FAILED: "❌"
        }
        
        lines = [
            f"评估结果: {level_icon.get(self.level, '')} {self.level.value} (分数: {self.score:.2f})",
            f"摘要: {self.summary}"
        ]
        
        if self.suggestions:
            lines.append("改进建议:")
            for sug in self.suggestions:
                lines.append(f"  - {sug}")
        
        return "\n".join(lines)


@dataclass
class CriticFeedback:
    """批评反馈"""
    action_id: str                          # 被评估的动作ID
    evaluation: Evaluation
    should_retry: bool = False              # 是否应该重试
    should_replan: bool = False             # 是否应该重新规划
    alternative_action: Optional[str] = None  # 建议的替代动作
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "evaluation": self.evaluation.to_dict(),
            "should_retry": self.should_retry,
            "should_replan": self.should_replan,
            "alternative_action": self.alternative_action
        }


class Critic:
    """
    批评者 - 评估Agent的行动和输出
    
    功能:
    1. 结果质量评估
    2. 行动有效性检查
    3. 改进建议生成
    4. 反馈循环支持
    """
    
    def __init__(
        self,
        llm_caller: Optional[Callable] = None,
        evaluation_criteria: Optional[Dict[str, float]] = None
    ):
        """
        初始化批评者
        
        Args:
            llm_caller: LLM调用函数
            evaluation_criteria: 评估标准和权重
        """
        self.llm_caller = llm_caller
        self.evaluation_criteria = evaluation_criteria or {
            "relevance": 0.3,       # 相关性
            "completeness": 0.25,   # 完整性
            "accuracy": 0.25,       # 准确性
            "clarity": 0.2          # 清晰度
        }
        
        self._evaluation_history: List[Evaluation] = []
    
    @property
    def history(self) -> List[Evaluation]:
        return self._evaluation_history
    
    async def evaluate(
        self,
        task: str,
        result: Any,
        context: Optional[str] = None,
        ground_truth: Optional[str] = None
    ) -> Evaluation:
        """
        评估结果
        
        Args:
            task: 原始任务
            result: 执行结果
            context: 上下文信息
            ground_truth: 标准答案(如果有)
        """
        if self.llm_caller:
            evaluation = await self._evaluate_with_llm(task, result, context, ground_truth)
        else:
            evaluation = self._evaluate_heuristic(task, result)
        
        self._evaluation_history.append(evaluation)
        return evaluation
    
    async def _evaluate_with_llm(
        self,
        task: str,
        result: Any,
        context: Optional[str],
        ground_truth: Optional[str]
    ) -> Evaluation:
        """使用LLM评估"""
        prompt = self._build_evaluation_prompt(task, result, context, ground_truth)
        
        messages = [
            {"role": "system", "content": "你是一个严谨的质量评估专家。请客观评估给定结果的质量。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await self.llm_caller(messages=messages, temperature=0.2)
        
        content = response.get("content", "")
        if not content:
            choices = response.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
        
        return self._parse_evaluation_response(content)
    
    def _build_evaluation_prompt(
        self,
        task: str,
        result: Any,
        context: Optional[str],
        ground_truth: Optional[str]
    ) -> str:
        """构建评估Prompt"""
        result_str = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2)
        
        lines = [
            f"任务: {task}",
            f"\n结果:\n{result_str}"
        ]
        
        if context:
            lines.append(f"\n上下文:\n{context}")
        
        if ground_truth:
            lines.append(f"\n参考答案:\n{ground_truth}")
        
        lines.append(f"""
请按以下标准评估(权重):
{json.dumps(self.evaluation_criteria, ensure_ascii=False, indent=2)}

输出JSON格式:
```json
{{
    "level": "excellent/good/acceptable/poor/failed",
    "score": 0.0-1.0,
    "summary": "评估摘要",
    "details": {{
        "relevance": 0.0-1.0,
        "completeness": 0.0-1.0,
        "accuracy": 0.0-1.0,
        "clarity": 0.0-1.0
    }},
    "suggestions": ["改进建议1", "改进建议2"]
}}
```
""")
        
        return "\n".join(lines)
    
    def _parse_evaluation_response(self, content: str) -> Evaluation:
        """解析评估响应"""
        # 尝试提取JSON
        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                return Evaluation(
                    level=EvaluationLevel(data.get("level", "acceptable")),
                    score=float(data.get("score", 0.5)),
                    summary=data.get("summary", ""),
                    details=data.get("details", {}),
                    suggestions=data.get("suggestions", [])
                )
            except (json.JSONDecodeError, ValueError):
                pass
        
        # 回退: 简单解析
        return self._simple_parse(content)
    
    def _simple_parse(self, content: str) -> Evaluation:
        """简单解析"""
        content_lower = content.lower()
        
        # 根据关键词判断等级
        if any(w in content_lower for w in ["excellent", "优秀", "完美"]):
            level = EvaluationLevel.EXCELLENT
            score = 0.95
        elif any(w in content_lower for w in ["good", "良好", "不错"]):
            level = EvaluationLevel.GOOD
            score = 0.8
        elif any(w in content_lower for w in ["acceptable", "可以", "还行"]):
            level = EvaluationLevel.ACCEPTABLE
            score = 0.6
        elif any(w in content_lower for w in ["poor", "较差", "不够"]):
            level = EvaluationLevel.POOR
            score = 0.35
        else:
            level = EvaluationLevel.ACCEPTABLE
            score = 0.5
        
        return Evaluation(
            level=level,
            score=score,
            summary=content[:200] if len(content) > 200 else content
        )
    
    def _evaluate_heuristic(self, task: str, result: Any) -> Evaluation:
        """启发式评估(无LLM)"""
        result_str = str(result)
        
        # 简单的长度检查
        if len(result_str) < 10:
            return Evaluation(
                level=EvaluationLevel.POOR,
                score=0.2,
                summary="结果过短",
                suggestions=["请提供更详细的回答"]
            )
        
        if len(result_str) > 100:
            return Evaluation(
                level=EvaluationLevel.ACCEPTABLE,
                score=0.6,
                summary="结果长度适中"
            )
        
        return Evaluation(
            level=EvaluationLevel.ACCEPTABLE,
            score=0.5,
            summary="基本满足要求"
        )
    
    async def critique_action(
        self,
        action_type: str,
        action_input: Dict[str, Any],
        action_output: Any,
        task_context: str
    ) -> CriticFeedback:
        """
        批评特定动作
        
        Args:
            action_type: 动作类型
            action_input: 动作输入
            action_output: 动作输出
            task_context: 任务上下文
        """
        # 评估动作效果
        evaluation = await self.evaluate(
            task=f"执行{action_type}动作",
            result=action_output,
            context=f"输入: {json.dumps(action_input, ensure_ascii=False)}\n任务: {task_context}"
        )
        
        # 决定是否需要重试或重新规划
        should_retry = evaluation.level == EvaluationLevel.POOR
        should_replan = evaluation.level == EvaluationLevel.FAILED
        
        return CriticFeedback(
            action_id=f"{action_type}_{datetime.utcnow().timestamp()}",
            evaluation=evaluation,
            should_retry=should_retry,
            should_replan=should_replan
        )
    
    async def evaluate_answer(
        self,
        question: str,
        answer: str,
        evidence: Optional[List[str]] = None
    ) -> Evaluation:
        """
        评估回答质量
        
        Args:
            question: 问题
            answer: 回答
            evidence: 支撑证据
        """
        context = None
        if evidence:
            context = "相关证据:\n" + "\n".join(f"- {e}" for e in evidence)
        
        return await self.evaluate(
            task=question,
            result=answer,
            context=context
        )
    
    def get_average_score(self, last_n: Optional[int] = None) -> float:
        """获取平均评分"""
        history = self._evaluation_history[-last_n:] if last_n else self._evaluation_history
        if not history:
            return 0.0
        return sum(e.score for e in history) / len(history)
    
    def get_improvement_trend(self) -> str:
        """获取改进趋势"""
        if len(self._evaluation_history) < 2:
            return "insufficient_data"
        
        recent = self._evaluation_history[-5:]
        older = self._evaluation_history[-10:-5] if len(self._evaluation_history) >= 10 else self._evaluation_history[:-5]
        
        if not older:
            return "insufficient_data"
        
        recent_avg = sum(e.score for e in recent) / len(recent)
        older_avg = sum(e.score for e in older) / len(older)
        
        if recent_avg > older_avg + 0.1:
            return "improving"
        elif recent_avg < older_avg - 0.1:
            return "declining"
        else:
            return "stable"
    
    def clear_history(self) -> None:
        """清空评估历史"""
        self._evaluation_history.clear()
