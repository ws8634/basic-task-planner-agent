"""SQLite日志模块"""
import sqlite3
import json
import hashlib
import time
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path
from .planner import PlanResult


def compute_fingerprint(input_str: str) -> str:
    """
    计算输入的指纹（SHA-256哈希）
    
    Args:
        input_str: 输入字符串
        
    Returns:
        十六进制表示的哈希值
    """
    return hashlib.sha256(input_str.encode('utf-8')).hexdigest()


class ExecutionLogger:
    """执行日志记录器"""
    
    DEFAULT_DB_PATH = "task_planner_logs.db"
    
    def __init__(self, db_path: Optional[str] = None):
        """
        初始化日志记录器
        
        Args:
            db_path: 数据库文件路径，默认为当前目录下的task_planner_logs.db
        """
        if db_path is None:
            db_path = self.DEFAULT_DB_PATH
        
        self.db_path = Path(db_path)
        self._ensure_table()
    
    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn
    
    def _ensure_table(self):
        """确保日志表存在"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT NOT NULL,
                start_time TEXT NOT NULL,
                duration_ms INTEGER NOT NULL,
                exit_code INTEGER NOT NULL,
                raw_input TEXT NOT NULL,
                result_json TEXT
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_fingerprint 
            ON execution_logs(fingerprint)
        """)
        
        conn.commit()
        conn.close()
    
    def log_execution(
        self,
        raw_input: str,
        duration_ms: int,
        exit_code: int,
        result: Optional[PlanResult] = None
    ) -> int:
        """
        记录一次执行日志
        
        Args:
            raw_input: 原始输入
            duration_ms: 执行耗时（毫秒）
            exit_code: 退出码
            result: 规划结果（可选）
            
        Returns:
            日志记录ID
        """
        fingerprint = compute_fingerprint(raw_input)
        start_time = datetime.now().isoformat()
        
        result_json = None
        if result is not None:
            result_json = json.dumps(result.to_json(), ensure_ascii=False, indent=2)
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO execution_logs 
            (fingerprint, start_time, duration_ms, exit_code, raw_input, result_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (fingerprint, start_time, duration_ms, exit_code, raw_input, result_json))
        
        log_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return log_id
    
    def get_log_by_id(self, log_id: int) -> Optional[Dict[str, Any]]:
        """
        根据ID获取日志
        
        Args:
            log_id: 日志ID
            
        Returns:
            日志字典，不存在则返回None
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM execution_logs WHERE id = ?", (log_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row is None:
            return None
        
        return dict(row)
    
    def get_logs_by_fingerprint(self, fingerprint: str) -> list:
        """
        根据指纹获取所有相关日志
        
        Args:
            fingerprint: 输入指纹
            
        Returns:
            日志列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM execution_logs 
            WHERE fingerprint = ? 
            ORDER BY start_time DESC
        """, (fingerprint,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]


_default_logger: Optional[ExecutionLogger] = None


def get_default_logger() -> ExecutionLogger:
    """获取默认日志记录器"""
    global _default_logger
    if _default_logger is None:
        _default_logger = ExecutionLogger()
    return _default_logger
