"""依赖关系检测模块"""
from typing import List, Set, Dict
from .planner import TaskStep


class DependencyError(Exception):
    """依赖关系错误"""
    def __init__(self, message):
        super().__init__(message)
        self.exit_code = 5


class MissingDependencyError(DependencyError):
    """依赖不存在的步骤"""
    def __init__(self, step_id: int, missing_dep: int):
        super().__init__(f"步骤 {step_id} 依赖了不存在的步骤 {missing_dep}")


class CircularDependencyError(DependencyError):
    """循环依赖"""
    def __init__(self, cycle: List[int]):
        cycle_str = " → ".join(str(s) for s in cycle)
        super().__init__(f"检测到循环依赖: {cycle_str}")


def check_dependencies(steps: List[TaskStep]) -> None:
    """
    检查依赖关系是否有效
    
    检查项:
    1. 所有依赖的步骤ID必须存在
    2. 不存在循环依赖
    
    Args:
        steps: 任务步骤列表
        
    Raises:
        DependencyError: 检测到依赖问题时抛出
    """
    step_ids = {step.id for step in steps}
    
    for step in steps:
        for dep_id in step.depends_on:
            if dep_id not in step_ids:
                raise MissingDependencyError(step.id, dep_id)
    
    check_circular_dependencies(steps)


def check_circular_dependencies(steps: List[TaskStep]) -> None:
    """
    检测循环依赖
    
    使用DFS检测有向图中的环
    
    Args:
        steps: 任务步骤列表
        
    Raises:
        CircularDependencyError: 检测到循环依赖时抛出
    """
    step_map = {step.id: step for step in steps}
    
    WHITE = 0
    GRAY = 1
    BLACK = 2
    
    colors: Dict[int, int] = {step.id: WHITE for step in steps}
    path: List[int] = []
    
    def dfs(node_id: int) -> bool:
        """深度优先搜索，返回True表示检测到环"""
        if colors[node_id] == GRAY:
            cycle_start = path.index(node_id)
            cycle = path[cycle_start:] + [node_id]
            raise CircularDependencyError(cycle)
        
        if colors[node_id] == BLACK:
            return False
        
        colors[node_id] = GRAY
        path.append(node_id)
        
        step = step_map[node_id]
        for dep_id in step.depends_on:
            if dfs(dep_id):
                return True
        
        path.pop()
        colors[node_id] = BLACK
        return False
    
    for step in steps:
        if colors[step.id] == WHITE:
            dfs(step.id)


def get_execution_order(steps: List[TaskStep]) -> List[int]:
    """
    获取拓扑排序后的执行顺序
    
    Args:
        steps: 任务步骤列表
        
    Returns:
        按依赖顺序排列的步骤ID列表
    """
    step_map = {step.id: step for step in steps}
    in_degree = {step.id: len(step.depends_on) for step in steps}
    
    reverse_deps: Dict[int, Set[int]] = {step.id: set() for step in steps}
    for step in steps:
        for dep_id in step.depends_on:
            reverse_deps[dep_id].add(step.id)
    
    queue = [step_id for step_id, degree in in_degree.items() if degree == 0]
    result = []
    
    while queue:
        current = queue.pop(0)
        result.append(current)
        
        for dependent in reverse_deps[current]:
            in_degree[dependent] -= 1
            if in_degree[dependent] == 0:
                queue.append(dependent)
    
    return result
