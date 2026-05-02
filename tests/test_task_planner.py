"""任务规划器测试用例"""
import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
import json
import sys

from task_planner.input_validator import (
    validate_input,
    EmptyInputError,
    InvalidUTF8Error,
    InputTooLongError,
)
from task_planner.planner import (
    RuleBasedPlanner,
    PlanningStrategy,
    PlanResult,
    TaskStep,
    format_plan_summary,
)
from task_planner.dependency_checker import (
    check_dependencies,
    MissingDependencyError,
    CircularDependencyError,
    get_execution_order,
)
from task_planner.logger_db import (
    ExecutionLogger,
    compute_fingerprint,
)
from task_planner.main import (
    TaskPlanner,
    run_cli,
)


class TestInputValidator:
    """输入校验测试"""
    
    def test_empty_input(self):
        """测试空字符串输入"""
        with pytest.raises(EmptyInputError) as exc_info:
            validate_input(b"   \n  \t   ")
        assert exc_info.value.exit_code == 2
        assert "空" in str(exc_info.value)
    
    def test_empty_bytes(self):
        """测试空字节输入"""
        with pytest.raises(EmptyInputError):
            validate_input(b"")
    
    def test_invalid_utf8(self):
        """测试无效UTF-8编码"""
        invalid_bytes = b'\xff\xfe'
        with pytest.raises(InvalidUTF8Error) as exc_info:
            validate_input(invalid_bytes)
        assert exc_info.value.exit_code == 3
        assert "UTF-8" in str(exc_info.value)
    
    def test_input_too_long(self):
        """测试输入超过65535字节"""
        max_bytes = InputTooLongError.MAX_BYTES
        long_input = b"a" * (max_bytes + 1)
        with pytest.raises(InputTooLongError) as exc_info:
            validate_input(long_input)
        assert exc_info.value.exit_code == 4
    
    def test_valid_input(self):
        """测试有效输入"""
        result = validate_input("开发一个新功能".encode('utf-8'))
        assert result == "开发一个新功能"
    
    def test_whitespace_stripped(self):
        """测试前后空白被去除"""
        result = validate_input("   测试需求   \n".encode('utf-8'))
        assert result == "测试需求"


class TestRuleBasedPlanner:
    """规则驱动规划器测试"""
    
    def test_plan_with_keywords(self):
        """测试带有关键词的需求"""
        planner = RuleBasedPlanner()
        result = planner.plan("开发一个新功能并测试")
        
        assert len(result.steps) >= 2
        assert result.raw_input == "开发一个新功能并测试"
        
        descriptions = [s.description for s in result.steps]
        assert any("开发" in d or "测试" in d for d in descriptions)
    
    def test_plan_without_keywords(self):
        """测试没有关键词的需求（使用默认步骤）"""
        planner = RuleBasedPlanner()
        result = planner.plan("做一些事情")
        
        assert len(result.steps) == 5
        descriptions = [s.description for s in result.steps]
        assert "需求分析与确认" in descriptions
        assert "编码实现" in descriptions
    
    def test_dependencies_are_correct(self):
        """测试依赖关系正确"""
        planner = RuleBasedPlanner()
        result = planner.plan("开发并测试")
        
        assert len(result.steps) >= 2
        assert result.steps[0].depends_on == []
        for i in range(1, len(result.steps)):
            assert result.steps[i].depends_on == [result.steps[i-1].id]
    
    def test_format_plan_summary(self):
        """测试摘要格式化"""
        planner = RuleBasedPlanner()
        result = planner.plan("测试需求")
        summary = format_plan_summary(result)
        
        assert "任务执行计划" in summary
        assert "测试需求" in summary
        assert "总预估耗时" in summary
    
    def test_consistent_output(self):
        """测试同一份输入输出一致"""
        planner = RuleBasedPlanner()
        requirement = "开发、测试、部署一个新系统"
        
        result1 = planner.plan(requirement)
        result2 = planner.plan(requirement)
        
        assert len(result1.steps) == len(result2.steps)
        for s1, s2 in zip(result1.steps, result2.steps):
            assert s1.id == s2.id
            assert s1.description == s2.description
            assert s1.depends_on == s2.depends_on
            assert s1.estimated_minutes == s2.estimated_minutes
            assert s1.retry_on_failure == s2.retry_on_failure


class TestDependencyChecker:
    """依赖检查测试"""
    
    def test_missing_dependency(self):
        """测试依赖不存在的步骤"""
        steps = [
            TaskStep(id=1, description="步骤1", depends_on=[], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=2, description="步骤2", depends_on=[99], estimated_minutes=10, retry_on_failure=True),
        ]
        
        with pytest.raises(MissingDependencyError) as exc_info:
            check_dependencies(steps)
        assert exc_info.value.exit_code == 5
        assert "步骤 2" in str(exc_info.value)
        assert "99" in str(exc_info.value)
    
    def test_circular_dependency(self):
        """测试循环依赖"""
        steps = [
            TaskStep(id=1, description="步骤1", depends_on=[2], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=2, description="步骤2", depends_on=[1], estimated_minutes=10, retry_on_failure=True),
        ]
        
        with pytest.raises(CircularDependencyError) as exc_info:
            check_dependencies(steps)
        assert exc_info.value.exit_code == 5
        assert "循环依赖" in str(exc_info.value)
    
    def test_complex_circular_dependency(self):
        """测试复杂循环依赖"""
        steps = [
            TaskStep(id=1, description="步骤1", depends_on=[], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=2, description="步骤2", depends_on=[1, 3], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=3, description="步骤3", depends_on=[2], estimated_minutes=10, retry_on_failure=True),
        ]
        
        with pytest.raises(CircularDependencyError):
            check_dependencies(steps)
    
    def test_valid_dependencies(self):
        """测试有效依赖关系"""
        steps = [
            TaskStep(id=1, description="步骤1", depends_on=[], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=2, description="步骤2", depends_on=[1], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=3, description="步骤3", depends_on=[1, 2], estimated_minutes=10, retry_on_failure=True),
        ]
        
        check_dependencies(steps)
    
    def test_execution_order(self):
        """测试执行顺序"""
        steps = [
            TaskStep(id=3, description="步骤3", depends_on=[1, 2], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=1, description="步骤1", depends_on=[], estimated_minutes=10, retry_on_failure=True),
            TaskStep(id=2, description="步骤2", depends_on=[1], estimated_minutes=10, retry_on_failure=True),
        ]
        
        order = get_execution_order(steps)
        assert order.index(1) < order.index(2)
        assert order.index(2) < order.index(3)


class TestExecutionLogger:
    """日志记录器测试"""
    
    def test_compute_fingerprint_consistent(self):
        """测试指纹计算一致性"""
        input_str = "测试需求"
        fp1 = compute_fingerprint(input_str)
        fp2 = compute_fingerprint(input_str)
        
        assert fp1 == fp2
        assert len(fp1) == 64
    
    def test_compute_fingerprint_different(self):
        """测试不同输入指纹不同"""
        fp1 = compute_fingerprint("需求A")
        fp2 = compute_fingerprint("需求B")
        
        assert fp1 != fp2
    
    def test_log_execution(self):
        """测试记录执行日志"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            
            planner = RuleBasedPlanner()
            result = planner.plan("测试需求")
            
            log_id = logger.log_execution(
                raw_input="测试需求",
                duration_ms=100,
                exit_code=0,
                result=result,
            )
            
            log = logger.get_log_by_id(log_id)
            
            assert log is not None
            assert log["raw_input"] == "测试需求"
            assert log["duration_ms"] == 100
            assert log["exit_code"] == 0
            assert log["result_json"] is not None
        finally:
            os.unlink(db_path)
    
    def test_log_without_result(self):
        """测试记录没有结果的日志"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            
            log_id = logger.log_execution(
                raw_input="测试",
                duration_ms=50,
                exit_code=2,
                result=None,
            )
            
            log = logger.get_log_by_id(log_id)
            assert log["result_json"] is None
        finally:
            os.unlink(db_path)


class TestPlannerStrategyInterface:
    """规划策略接口测试"""
    
    def test_can_implement_custom_strategy(self):
        """测试可以实现自定义策略"""
        class CustomPlanner(PlanningStrategy):
            def plan(self, requirement: str):
                steps = [
                    TaskStep(id=1, description="自定义步骤1", depends_on=[], estimated_minutes=5, retry_on_failure=True),
                    TaskStep(id=2, description="自定义步骤2", depends_on=[1], estimated_minutes=10, retry_on_failure=False),
                ]
                return PlanResult(steps=steps, raw_input=requirement)
        
        planner = TaskPlanner(strategy=CustomPlanner())
        result = planner.plan("测试")
        
        assert len(result.steps) == 2
        assert result.steps[0].description == "自定义步骤1"


class TestIntegration:
    """集成测试"""
    
    def test_run_cli_valid_input(self):
        """测试有效输入的完整流程"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            exit_code, result = run_cli(
                input_bytes="开发并测试新功能".encode('utf-8'),
                logger=logger,
            )
            
            assert exit_code == 0
            assert result is not None
            assert len(result.steps) >= 2
            
            logs = logger.get_logs_by_fingerprint(compute_fingerprint("开发并测试新功能"))
            assert len(logs) == 1
            assert logs[0]["exit_code"] == 0
        finally:
            os.unlink(db_path)
    
    def test_run_cli_empty_input(self):
        """测试空输入的完整流程"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            exit_code, result = run_cli(
                input_bytes=b"   \n",
                logger=logger,
            )
            
            assert exit_code == 2
            assert result is None
        finally:
            os.unlink(db_path)
    
    def test_run_cli_invalid_utf8(self):
        """测试无效UTF-8的完整流程"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            exit_code, result = run_cli(
                input_bytes=b'\xff\xfe',
                logger=logger,
            )
            
            assert exit_code == 3
            assert result is None
        finally:
            os.unlink(db_path)
    
    def test_run_cli_too_long(self):
        """测试输入过长的完整流程"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            exit_code, result = run_cli(
                input_bytes=b"a" * 70000,
                logger=logger,
            )
            
            assert exit_code == 4
            assert result is None
        finally:
            os.unlink(db_path)
    
    def test_consistent_output_multiple_runs(self):
        """测试多次运行输出一致"""
        planner = RuleBasedPlanner()
        requirement = "设计、开发、测试、部署用户认证系统"
        
        results = []
        for _ in range(5):
            results.append(planner.plan(requirement))
        
        for i in range(1, len(results)):
            assert results[i-1].to_json() == results[i].to_json()
    
    def test_result_json_serializable(self):
        """测试结果可以序列化为JSON"""
        planner = RuleBasedPlanner()
        result = planner.plan("测试需求")
        
        json_str = json.dumps(result.to_json(), ensure_ascii=False)
        parsed = json.loads(json_str)
        
        assert "raw_input" in parsed
        assert "steps" in parsed
        assert len(parsed["steps"]) == len(result.steps)
    
    def test_stdout_is_valid_json_and_stderr_has_summary(self):
        """测试成功路径：stdout是合法JSON，stderr有摘要"""
        import io
        
        captured_stdout = io.StringIO()
        captured_stderr = io.StringIO()
        
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        
        try:
            logger = ExecutionLogger(db_path=db_path)
            
            with patch('sys.stdout', new=captured_stdout):
                with patch('sys.stderr', new=captured_stderr):
                    exit_code, result = run_cli(
                        input_bytes="设计开发测试新功能".encode('utf-8'),
                        logger=logger,
                    )
            
            assert exit_code == 0
            assert result is not None
            
            stdout_content = captured_stdout.getvalue()
            stderr_content = captured_stderr.getvalue()
            
            assert stdout_content.strip().startswith('{')
            assert stdout_content.strip().endswith('}')
            parsed = json.loads(stdout_content)
            assert "raw_input" in parsed
            assert "steps" in parsed
            
            assert "任务执行计划" in stderr_content
            assert "总预估耗时" in stderr_content
            assert "步骤" in stderr_content
            
        finally:
            os.unlink(db_path)
