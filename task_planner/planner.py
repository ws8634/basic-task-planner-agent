"""规划算法模块"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import List, Optional, Any
import re


@dataclass
class TaskStep:
    """任务步骤"""
    id: int
    description: str
    depends_on: List[int]
    estimated_minutes: int
    retry_on_failure: bool


@dataclass
class PlanResult:
    """规划结果"""
    steps: List[TaskStep]
    raw_input: str
    
    def to_json(self) -> dict:
        """转换为JSON格式"""
        return {
            "raw_input": self.raw_input,
            "steps": [asdict(step) for step in self.steps]
        }


class PlanningStrategy(ABC):
    """规划策略接口"""
    
    @abstractmethod
    def plan(self, requirement: str) -> PlanResult:
        """
        根据需求生成执行计划
        
        Args:
            requirement: 需求描述字符串
            
        Returns:
            规划结果
        """
        pass


class RuleBasedPlanner(PlanningStrategy):
    """基于规则的规划器"""
    
    STEP_PATTERNS = [
        (r'设计', "设计系统架构和接口定义", 30, True),
        (r'开发|编写|实现', "开发核心功能模块", 60, True),
        (r'测试|验证', "编写并执行单元测试", 20, True),
        (r'部署|发布|上线', "部署到测试环境验证", 15, False),
        (r'文档|说明', "编写技术文档", 10, False),
        (r'调研|分析', "技术调研和需求分析", 25, True),
        (r'重构|优化', "代码重构和性能优化", 45, True),
        (r'集成|联调', "系统集成和联调测试", 35, False),
        (r'评审|审查', "代码评审和技术审查", 15, False),
        (r'监控|告警', "配置监控和告警", 10, False),
    ]
    
    def plan(self, requirement: str) -> PlanResult:
        """
        基于规则生成执行计划
        
        规则:
        1. 根据关键词匹配预定义步骤类型
        2. 步骤按逻辑顺序排列（分析→设计→开发→测试→部署）
        3. 每个步骤依赖前一个步骤
        """
        steps = []
        step_id = 1
        
        matched_patterns = []
        for pattern, desc, minutes, retry in self.STEP_PATTERNS:
            if re.search(pattern, requirement, re.IGNORECASE):
                matched_patterns.append((pattern, desc, minutes, retry))
        
        if not matched_patterns:
            default_steps = [
                ("", "需求分析与确认", 15, True),
                ("", "方案设计与评审", 20, True),
                ("", "编码实现", 60, True),
                ("", "单元测试", 25, True),
                ("", "集成测试", 20, False),
            ]
            matched_patterns = default_steps
        
        seen_descriptions = set()
        unique_steps = []
        for pattern, desc, minutes, retry in matched_patterns:
            if desc not in seen_descriptions:
                seen_descriptions.add(desc)
                unique_steps.append((desc, minutes, retry))
        
        for idx, (desc, minutes, retry) in enumerate(unique_steps):
            depends_on = [step_id - 1] if idx > 0 else []
            step = TaskStep(
                id=step_id,
                description=desc,
                depends_on=depends_on,
                estimated_minutes=minutes,
                retry_on_failure=retry
            )
            steps.append(step)
            step_id += 1
        
        return PlanResult(steps=steps, raw_input=requirement)


def format_plan_summary(plan: PlanResult) -> str:
    """
    格式化计划摘要供人类阅读
    
    Args:
        plan: 规划结果
        
    Returns:
        格式化的摘要字符串
    """
    lines = []
    lines.append("=" * 60)
    lines.append("任务执行计划")
    lines.append("=" * 60)
    lines.append(f"需求描述: {plan.raw_input}")
    lines.append("-" * 60)
    lines.append(f"共 {len(plan.steps)} 个步骤:")
    lines.append("")
    
    for step in plan.steps:
        deps_str = ", ".join(str(d) for d in step.depends_on) if step.depends_on else "无"
        retry_str = "是" if step.retry_on_failure else "否"
        lines.append(f"  步骤 {step.id}: {step.description}")
        lines.append(f"    - 依赖: {deps_str}")
        lines.append(f"    - 预估耗时: {step.estimated_minutes} 分钟")
        lines.append(f"    - 失败重试: {retry_str}")
        lines.append("")
    
    total_minutes = sum(s.estimated_minutes for s in plan.steps)
    lines.append("-" * 60)
    lines.append(f"总预估耗时: {total_minutes} 分钟 ({total_minutes // 60} 小时 {total_minutes % 60} 分钟)")
    lines.append("=" * 60)
    
    return "\n".join(lines)
