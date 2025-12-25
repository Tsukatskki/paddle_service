"""
配置管理模块
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """服务配置"""
    
    # 服务配置
    APP_NAME: str = "PP-StructureV3 Service"
    APP_VERSION: str = "1.0.0"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    
    # PaddleOCR配置
    DEFAULT_LANG: str = "ch"  # 默认语言：ch, en
    DEFAULT_DEVICE: str = "cpu"  # 默认设备：cpu, gpu
    USE_DOC_ORIENTATION: bool = False  # 是否启用文档方向分类
    USE_DOC_UNWARPING: bool = False  # 是否启用文档扭曲矫正
    USE_TEXTLINE_ORIENTATION: bool = False  # 是否启用文本行方向分类
    
    # 文件配置
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    MAX_BATCH_FILES: int = 10  # 批量处理最大文件数
    ALLOWED_EXTENSIONS: set = {'.jpg', '.jpeg', '.png', '.bmp', '.pdf'}
    
    # 目录配置
    OUTPUT_DIR: str = "./output"
    UPLOAD_DIR: str = "./uploads"
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# 全局配置实例
settings = Settings()
