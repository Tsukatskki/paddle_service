"""
工具函数模块
"""
import os
import shutil
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime


logger = logging.getLogger(__name__)


def ensure_dir(directory: Path) -> None:
    """确保目录存在"""
    directory.mkdir(parents=True, exist_ok=True)


def clean_directory(directory: Path, keep_dir: bool = True) -> None:
    """清理目录"""
    try:
        if directory.exists():
            shutil.rmtree(directory)
        if keep_dir:
            directory.mkdir(parents=True, exist_ok=True)
        logger.info(f"目录已清理: {directory}")
    except Exception as e:
        logger.error(f"清理目录失败 {directory}: {str(e)}")
        raise


def get_file_size(file_path: Path) -> int:
    """获取文件大小（字节）"""
    return file_path.stat().st_size if file_path.exists() else 0


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"


def generate_timestamp() -> str:
    """生成时间戳字符串"""
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def validate_file_extension(filename: str, allowed_extensions: set) -> bool:
    """验证文件扩展名"""
    ext = Path(filename).suffix.lower()
    return ext in allowed_extensions


def parse_ocr_result(result: Any) -> Dict[str, Any]:
    """解析OCR结果为字典格式"""
    try:
        # 这里可以根据实际的result对象结构进行解析
        # 目前返回基本信息
        return {
            "parsed": True,
            "result": str(result)
        }
    except Exception as e:
        logger.error(f"解析OCR结果失败: {str(e)}")
        return {
            "parsed": False,
            "error": str(e)
        }


def save_text_file(content: str, file_path: Path) -> bool:
    """保存文本文件"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    except Exception as e:
        logger.error(f"保存文件失败 {file_path}: {str(e)}")
        return False


def read_text_file(file_path: Path) -> Optional[str]:
    """读取文本文件"""
    try:
        if not file_path.exists():
            return None
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"读取文件失败 {file_path}: {str(e)}")
        return None
