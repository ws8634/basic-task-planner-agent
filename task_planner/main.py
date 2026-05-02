"""任务规划器主命令行程序"""
import sys
import json
import time
from typing import Optional
from pathlib import Path

from .input_validator import (
    read_input,
    validate_input,
    InputError,
    EmptyInputError,
    InvalidUTF8Error,
    InputTooLongError,
)
from .planner import (
    PlanningStrategy,
    RuleBasedPlanner,
    PlanResult,
    format_plan_summary,
)
from .dependency_checker import (
    check_dependencies,
    DependencyError,
)
from .logger_db import (
    ExecutionLogger,
    get_default_logger,
    compute_fingerprint,
)


class TaskPlanner:
    """任务规划器主类"""
    
    def __init__(
        self,
        strategy: Optional[PlanningStrategy] = None,
        logger: Optional[ExecutionLogger] = None,
    ):
        """
        初始化任务规划器
        
        Args:
            strategy: 规划策略，默认为RuleBasedPlanner
            logger: 日志记录器，默认为默认日志记录器
        """
        self.strategy = strategy or RuleBasedPlanner()
        self.logger = logger or get_default_logger()
    
    def plan(self, requirement: str) -> PlanResult:
        """
        根据需求生成执行计划
        
        Args:
            requirement: 需求描述字符串
            
        Returns:
            规划结果
            
        Raises:
            DependencyError: 依赖关系检查失败时抛出
        """
        result = self.strategy.plan(requirement)
        check_dependencies(result.steps)
        return result


def run_cli(
    args: Optional[list] = None,
    input_bytes: Optional[bytes] = None,
    strategy: Optional[PlanningStrategy] = None,
    logger: Optional[ExecutionLogger] = None,
) -> tuple[int, Optional[PlanResult]]:
    """
    运行命令行接口
    
    Args:
        args: 命令行参数列表，默认为sys.argv
        input_bytes: 输入字节（用于测试）
        strategy: 规划策略
        logger: 日志记录器
        
    Returns:
        (退出码, 规划结果)
    """
    start_time = time.perf_counter()
    planner = TaskPlanner(strategy=strategy, logger=logger)
    
    raw_input: Optional[str] = None
    exit_code = 0
    result: Optional[PlanResult] = None
    
    try:
        if input_bytes is not None:
            raw_input = validate_input(input_bytes)
        else:
            raw_input = read_input()
        
        result = planner.plan(raw_input)
        
        print(json.dumps(result.to_json(), ensure_ascii=False, indent=2))
        print(format_plan_summary(result), file=sys.stderr)
        
    except EmptyInputError as e:
        print(str(e), file=sys.stderr)
        exit_code = e.exit_code
        if raw_input is None:
            raw_input = ""
        
    except InvalidUTF8Error as e:
        print(str(e), file=sys.stderr)
        exit_code = e.exit_code
        if raw_input is None:
            raw_input = ""
        
    except InputTooLongError as e:
        print(str(e), file=sys.stderr)
        exit_code = e.exit_code
        if raw_input is None:
            raw_input = ""
        
    except DependencyError as e:
        print(str(e), file=sys.stderr)
        exit_code = e.exit_code
        
    except Exception as e:
        print(f"未知错误: {e}", file=sys.stderr)
        exit_code = 1
    
    finally:
        end_time = time.perf_counter()
        duration_ms = int((end_time - start_time) * 1000)
        
        if raw_input is not None:
            try:
                if logger is None:
                    logger = get_default_logger()
                logger.log_execution(
                    raw_input=raw_input,
                    duration_ms=duration_ms,
                    exit_code=exit_code,
                    result=result,
                )
            except Exception:
                pass
    
    return exit_code, result


def main():
    """主入口函数"""
    exit_code, _ = run_cli()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
