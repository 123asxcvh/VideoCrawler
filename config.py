# -*- coding: utf-8 -*-
"""
统一配置文件 (v4.1 - 清理版)
"""

import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any

try:
    import aiofiles
except ImportError:
    aiofiles = None

# =============================================================================
# 提示词导入 (从 prompt.py 模块导入)
# =============================================================================

try:
    from prompt import (
        get_system_role, get_analysis_prompt,
        PromptType, prompt_manager,
        SYSTEM_ROLE, ANALYSIS_PROMPT
    )
except ImportError:
    # 向后兼容性支持
    SYSTEM_ROLE = "你是一个专业的内容分析专家。"
    ANALYSIS_PROMPT = "请分析以下内容：\n\n{content}"

# =============================================================================
# 基础配置
# =============================================================================

PROJECT_ROOT = Path(__file__).parent.resolve()

# 目录配置
DEFAULT_PDF_DIR = PROJECT_ROOT / "data" / "pre_pdf"
DEFAULT_VIDEO_DIR = PROJECT_ROOT / "data" / "videos"
DEFAULT_ANALYSIS_OUTPUT_DIR = PROJECT_ROOT / "data" / "markdown"

# API配置
API_KEYS: List[str] = [
    "AIzaSyCE_ElNSSTIQBpJzF6jlCQwjYcTryW6spI",
    "AIzaSyAShBvPYhIkp8-BUGEWeCoYUyRY2HkMMhA",
    "AIzaSyDN30ActMa4_4qR26zHaJbuH0stcvxSR8E",
    "AIzaSyDjenCVJ-dG44KnLNFp9RxB6NNDAdLvJw0",
    "AIzaSyAy2X5QX67wCkp0bIEI3i0hAvssskczVBA"
]

BASE_URL: str = "https://123asxcvh-gemini-94.deno.dev/v1"
MODEL_NAME: str = "gemini-2.5-flash"

# 性能配置
MAX_CONCURRENT: int = 3
DEFAULT_TEMPERATURE: float = 0.3
MAX_FILE_SIZE_MB: int = 50
MAX_TEXT_LENGTH: int = 100000
MAX_RETRIES: int = 5

# 下载器配置
AUDIO_FORMAT_STRATEGIES: List[str] = ['bestaudio/best', 'best']
VIDEO_FORMAT_STRATEGIES: List[str] = [
    'bestvideo+bestaudio', 'best', 'best[height<=1080]',
    'best[height<=720]', 'best[height<=480]', 'best[filesize<500M]',
    'best[filesize<200M]', 'worst'
]
VIDEO_MERGE_FORMAT: str = "mp4"
AUDIO_OUTPUT_FORMAT: str = "mp3"
AUDIO_QUALITY: str = "0"

# 分析器配置
VIDEO_REQUESTS_PER_SECOND: float = 1.0

# 文件扩展名
SUPPORTED_VIDEO_EXTENSIONS: List[str] = ['.mp4', '.mov', '.avi', '.mkv', '.wmv', '.flv', '.webm']
SUPPORTED_AUDIO_EXTENSIONS: List[str] = ['.mp3', '.wav', '.m4a', '.aac']

# HTTP超时配置
VIDEO_HTTP_CONNECT_TIMEOUT: float = 30.0
VIDEO_HTTP_READ_TIMEOUT: float = 300.0
VIDEO_HTTP_WRITE_TIMEOUT: float = 30.0
VIDEO_HTTP_POOL_TIMEOUT: float = 30.0

# 日志配置
LOG_LEVEL: str = "INFO"
LOG_FORMAT: str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

# =============================================================================
# 缓存管理器
# =============================================================================

class CacheManager:
    def __init__(self, output_dir: Path, cache_type: str = "unified"):
        self.output_dir = output_dir
        self.cache_type = cache_type
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if cache_type == "unified":
            self.cache_file = self.output_dir / "cache.json"

    def _generate_cache_key(self, file_path) -> str:
        try:
            if isinstance(file_path, Path):
                file_stat = file_path.stat()
                content = f"{file_path.resolve()}_{file_stat.st_mtime}"
            else:
                file_stat = os.stat(file_path)
                content = f"{file_path}_{file_stat.st_mtime}"
        except OSError:
            content = str(file_path)
        return hashlib.md5(content.encode()).hexdigest()

    async def _load_cache_data(self) -> Dict:
        if not self.cache_file.exists():
            return {}
        try:
            if aiofiles:
                async with aiofiles.open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.loads(await f.read())
            else:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            return {}

    async def _save_cache_data(self, cache_data: Dict):
        try:
            if aiofiles:
                async with aiofiles.open(self.cache_file, 'w', encoding='utf-8') as f:
                    await f.write(json.dumps(cache_data, ensure_ascii=False, indent=4))
            else:
                with open(self.cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache_data, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def _get_cache_file_path(self, file_path, cache_key: str) -> Path:
        if isinstance(file_path, Path):
            file_name = file_path.stem
        else:
            file_name = Path(file_path).stem
        return self.output_dir / f"{file_name}_{cache_key}.json"

    async def load_from_cache(self, file_path) -> Optional[Any]:
        if self.cache_type == "unified":
            return await self._load_unified_cache(file_path)
        else:
            return await self._load_individual_cache(file_path)

    async def _load_unified_cache(self, file_path) -> Optional[str]:
        cache_data = await self._load_cache_data()
        cache_key = self._generate_cache_key(file_path)

        if cache_key in cache_data:
            cache_entry = cache_data[cache_key]
            try:
                if isinstance(file_path, Path):
                    current_mtime = file_path.stat().st_mtime
                else:
                    current_mtime = os.stat(file_path).st_mtime

                if cache_entry.get('file_mtime') == current_mtime:
                    return cache_entry.get('content')
                else:
                    del cache_data[cache_key]
                    await self._save_cache_data(cache_data)
            except OSError:
                pass

        return None

    async def _load_individual_cache(self, file_path) -> Optional[Dict[str, Any]]:
        cache_key = self._generate_cache_key(file_path)
        cache_file_path = self._get_cache_file_path(file_path, cache_key)

        if not cache_file_path.exists():
            return None

        try:
            if aiofiles:
                async with aiofiles.open(cache_file_path, 'r', encoding='utf-8') as f:
                    cached_data = json.loads(await f.read())
            else:
                with open(cache_file_path, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)

            return cached_data.get("data")
        except Exception:
            return None

    async def save_to_cache(self, content: Any, file_path):
        if self.cache_type == "unified":
            await self._save_unified_cache(content, file_path)
        else:
            await self._save_individual_cache(content, file_path)

    async def _save_unified_cache(self, content: str, file_path):
        if not content or not str(content).strip():
            return

        cache_data = await self._load_cache_data()
        cache_key = self._generate_cache_key(file_path)

        try:
            if isinstance(file_path, Path):
                file_stat = file_path.stat()
                filepath_str = str(file_path.resolve())
            else:
                file_stat = os.stat(file_path)
                filepath_str = file_path

            cache_entry = {
                "title": Path(file_path).stem,
                "filepath": filepath_str,
                "file_mtime": file_stat.st_mtime,
                "analysis_date": time.strftime('%Y-%m-%d %H:%M:%S'),
                "content": content
            }
            cache_data[cache_key] = cache_entry
            await self._save_cache_data(cache_data)
        except Exception:
            pass

    async def _save_individual_cache(self, data: Dict[str, Any], file_path):
        cache_key = self._generate_cache_key(file_path)
        cache_file_path = self._get_cache_file_path(file_path, cache_key)

        cache_data = {
            "file_path": str(file_path),
            "cache_time": datetime.now().isoformat(),
            "data": data
        }

        try:
            if aiofiles:
                async with aiofiles.open(cache_file_path, 'w', encoding='utf-8') as f:
                    await f.write(json.dumps(cache_data, ensure_ascii=False, indent=2))
            else:
                with open(cache_file_path, 'w', encoding='utf-8') as f:
                    json.dump(cache_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

# =============================================================================
# API密钥管理器
# =============================================================================

class APIKeyRotationManager:
    def __init__(self, api_keys: List[str], base_url: str, max_failures: int = 3):
        self.api_keys = api_keys
        self.base_url = base_url
        self.max_failures = max_failures
        self.failures = {key: 0 for key in api_keys}
        import asyncio
        self.lock = asyncio.Lock()

    async def get_next_key(self) -> Optional[Tuple[str, str]]:
        async with self.lock:
            for key in sorted(self.api_keys, key=lambda k: self.failures[k]):
                if self.failures[key] < self.max_failures:
                    return key, self.base_url

            for key in self.api_keys:
                self.failures[key] = 0
            return self.api_keys[0], self.base_url

    async def report_failure(self, api_key: str):
        async with self.lock:
            if api_key in self.failures:
                self.failures[api_key] += 1

# =============================================================================
# 固定路径配置
# =============================================================================

# 固定的输入输出路径
CSV_INPUT_DIR = PROJECT_ROOT / "data" / "csv"
VIDEO_OUTPUT_DIR = PROJECT_ROOT / "data" / "videos"

# =============================================================================
# 版本配置
# =============================================================================

BILIBILI_DOWNLOADER_VERSION = "v4.1 - 增强版"
BASE_ANALYZER_VERSION = "v1.0"
PDF_ANALYZER_VERSION = "v6.1 - 重构版"
VIDEO_ANALYZER_VERSION = "v5.1 - 重构版"

# 分析器名称配置
BILIBILI_DOWNLOADER_NAME = "B站视频/音频下载器"
BASE_ANALYZER_NAME = "通用分析器基类"
PDF_ANALYZER_NAME = "PDF分析器"
VIDEO_ANALYZER_NAME = "媒体文件分析器"

# =============================================================================
# HTTP客户端配置
# =============================================================================

# HTTP连接限制配置
HTTP_MAX_KEEPALIVE_CONNECTIONS = 20
HTTP_MAX_CONNECTIONS = 100
HTTP_KEEPALIVE_EXPIRY = 30
HTTP_CONNECT_TIMEOUT = 30.0
HTTP_READ_TIMEOUT = 180.0
HTTP_WRITE_TIMEOUT = 30.0
HTTP_POOL_TIMEOUT = 30.0

# API调用配置
API_REQUEST_TIMEOUT = 300.0
API_RETRY_EXPONENTIAL_BASE = 2
API_RETRY_EXPONENTIAL_ADD = 1

# =============================================================================
# 默认参数配置
# =============================================================================

# 下载器默认参数
DEFAULT_PAGES_PER_WINDOW = 5
DEFAULT_CONCURRENT_DOWNLOADS = 3

# 分析器默认参数
DEFAULT_ANALYZER_CONCURRENT = 3
DEFAULT_CACHE_MAX_FAILURES = 3

# =============================================================================
# 缓存配置
# =============================================================================

# 缓存类型
CACHE_TYPE_UNIFIED = "unified"
CACHE_TYPE_INDIVIDUAL = "individual"

# 缓存文件名
CACHE_FILENAME = "cache.json"
CACHE_FILE_SUFFIX = "_cache.json"

# =============================================================================
# 创建目录
# =============================================================================

for directory in [DEFAULT_PDF_DIR, DEFAULT_VIDEO_DIR, DEFAULT_ANALYSIS_OUTPUT_DIR, CSV_INPUT_DIR]:
    directory.mkdir(parents=True, exist_ok=True)