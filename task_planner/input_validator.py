"""输入校验模块"""
import sys


class InputError(Exception):
    """输入错误基类"""
    def __init__(self, message, exit_code):
        super().__init__(message)
        self.exit_code = exit_code


class EmptyInputError(InputError):
    """空输入错误"""
    def __init__(self):
        super().__init__("输入不能为空字符串", 2)


class InvalidUTF8Error(InputError):
    """无效UTF-8错误"""
    def __init__(self):
        super().__init__("输入不是合法的UTF-8编码", 3)


class InputTooLongError(InputError):
    """输入过长错误"""
    MAX_BYTES = 65535
    
    def __init__(self):
        super().__init__(f"输入不能超过{self.MAX_BYTES}字节", 4)


def validate_input(input_bytes: bytes) -> str:
    """
    校验输入并返回解码后的字符串
    
    Args:
        input_bytes: 原始输入字节
        
    Returns:
        解码后的字符串
        
    Raises:
        InputError: 校验失败时抛出
    """
    if len(input_bytes) > InputTooLongError.MAX_BYTES:
        raise InputTooLongError()
    
    try:
        decoded = input_bytes.decode('utf-8')
    except UnicodeDecodeError:
        raise InvalidUTF8Error()
    
    stripped = decoded.strip()
    if not stripped:
        raise EmptyInputError()
    
    return stripped


def read_input() -> str:
    """
    从命令行参数或标准输入读取需求描述
    
    Returns:
        校验后的输入字符串
        
    Raises:
        InputError: 校验失败时抛出
    """
    if len(sys.argv) > 1:
        input_str = sys.argv[1]
        input_bytes = input_str.encode('utf-8')
    else:
        input_bytes = sys.stdin.buffer.readline()
    
    return validate_input(input_bytes)
