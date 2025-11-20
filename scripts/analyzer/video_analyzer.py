#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
音频/视频分析器 (v5.0 - 极简版)
"""

import asyncio
import base64
from pathlib import Path
from typing import List
import logging

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config import (
    DEFAULT_VIDEO_DIR, DEFAULT_TEMPERATURE,
    SUPPORTED_AUDIO_EXTENSIONS, SUPPORTED_VIDEO_EXTENSIONS,
    MAX_FILE_SIZE_MB, LOG_LEVEL, LOG_FORMAT,
    VIDEO_ANALYZER_VERSION, VIDEO_ANALYZER_NAME,
    CACHE_TYPE_INDIVIDUAL
)
from scripts.analyzer.base_analyzer import BaseAnalyzer

logging.basicConfig(level=getattr(logging, LOG_LEVEL, "INFO"), format=LOG_FORMAT)
logger = logging.getLogger(__name__)

class MediaAnalyzer(BaseAnalyzer):
    """媒体文件分析器"""

    def __init__(self, api_manager, cache_manager, output_dir):
        super().__init__(api_manager, cache_manager, output_dir)

    async def _analyze_file(self, file_path: Path) -> bool:
        """分析单个媒体文件"""
        try:
            # 检查缓存
            cached_result = await self.cache_manager.load_from_cache(file_path)
            if cached_result:
                logger.info(f"📋 从缓存加载: {file_path.name}")
                await self._save_result(cached_result, file_path)
                return True

            # 检查文件大小
            if file_path.stat().st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
                logger.warning(f"⚠️ 文件过大，跳过: {file_path.name}")
                return False

            # 读取文件并编码为base64
            with open(file_path, 'rb') as f:
                file_content = f.read()

            base64_data = base64.b64encode(file_content).decode('utf-8')

            # 确定文件类型
            file_type = "audio" if file_path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS else "video"
            media_format = file_path.suffix.lower().lstrip('.')

            # 构建API请求
            api_content = {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"请分析这个{file_type}文件的内容。"},
                    {
                        "type": "file",
                        "file": {
                            "data": f"data:{file_type}/{media_format};base64,{base64_data}",
                            "filename": file_path.name
                        }
                    }
                ]
            }

            # 调用API
            analysis_result = await self._call_api_with_retry(
                str(api_content), file_path.name, DEFAULT_TEMPERATURE
            )

            if analysis_result:
                # 保存到缓存
                await self.cache_manager.save_to_cache(analysis_result, file_path)
                # 保存结果
                await self._save_result(analysis_result, file_path, "_analysis")
                return True

            return False

        except Exception as e:
            logger.error(f"❌ 分析文件失败 {file_path.name}: {e}")
            return False

# 使用基类的通用main函数
base_analyzer = BaseAnalyzer(None, None, None)
main = base_analyzer.create_main(
    MediaAnalyzer,
    f"{VIDEO_ANALYZER_NAME} ({VIDEO_ANALYZER_VERSION})",
    DEFAULT_VIDEO_DIR,
    cache_type=CACHE_TYPE_INDIVIDUAL
)

if __name__ == "__main__":
    main()