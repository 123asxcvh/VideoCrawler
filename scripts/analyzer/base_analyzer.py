#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
通用分析器基类 (v1.0)
消除 video_analyzer.py 和 pdf_processor.py 中的重复代码
"""

import asyncio
import httpx
from pathlib import Path
from typing import Optional, List, Tuple, Union
import logging
from datetime import datetime

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config import (
    MODEL_NAME, MAX_RETRIES,
    SYSTEM_ROLE, ANALYSIS_PROMPT,
    CacheManager, APIKeyRotationManager,
    SUPPORTED_AUDIO_EXTENSIONS, SUPPORTED_VIDEO_EXTENSIONS,
    HTTP_MAX_KEEPALIVE_CONNECTIONS, HTTP_MAX_CONNECTIONS, HTTP_KEEPALIVE_EXPIRY,
    HTTP_CONNECT_TIMEOUT, HTTP_READ_TIMEOUT, HTTP_WRITE_TIMEOUT, HTTP_POOL_TIMEOUT,
    API_REQUEST_TIMEOUT, API_RETRY_EXPONENTIAL_BASE, API_RETRY_EXPONENTIAL_ADD,
    DEFAULT_ANALYZER_CONCURRENT, DEFAULT_CACHE_MAX_FAILURES,
    CACHE_TYPE_UNIFIED, CACHE_TYPE_INDIVIDUAL,
)

logger = logging.getLogger(__name__)

class BaseAnalyzer:
    """通用分析器基类"""

    def __init__(self, api_manager: APIKeyRotationManager, cache_manager: CacheManager, output_dir: Path):
        self.api_manager = api_manager
        self.cache_manager = cache_manager
        self.output_dir = output_dir
        self.http_client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        """HTTP客户端初始化"""
        limits = httpx.Limits(
            max_keepalive_connections=HTTP_MAX_KEEPALIVE_CONNECTIONS,
            max_connections=HTTP_MAX_CONNECTIONS,
            keepalive_expiry=HTTP_KEEPALIVE_EXPIRY
        )
        timeout = httpx.Timeout(
            connect=HTTP_CONNECT_TIMEOUT,
            read=HTTP_READ_TIMEOUT,
            write=HTTP_WRITE_TIMEOUT,
            pool=HTTP_POOL_TIMEOUT
        )
        self.http_client = httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            http2=False,
            follow_redirects=True
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """HTTP客户端清理"""
        if self.http_client:
            await self.http_client.aclose()

    async def _call_api_with_retry(self, content: str, file_name: str, temperature: float = 0.3) -> Optional[str]:
        """通用API调用重试机制"""
        messages = [
            {"role": "system", "content": SYSTEM_ROLE},
            {"role": "user", "content": ANALYSIS_PROMPT.format(content=content)}
        ]
        request_body = {
            "model": MODEL_NAME,
            "messages": messages,
            "temperature": temperature
        }

        for attempt in range(MAX_RETRIES):
            try:
                api_key, api_url = await self.api_manager.get_next_key()

                response = await self.http_client.post(
                    f"{api_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=request_body,
                    timeout=API_REQUEST_TIMEOUT
                )

                if response.status_code == 200:
                    result = response.json()
                    if 'choices' in result and len(result['choices']) > 0:
                        content = result['choices'][0]['message']['content']
                        logger.info(f"✅ [{file_name}] API调用成功")
                        return content
                    else:
                        logger.error(f"❌ [{file_name}] API响应格式异常")
                        return None
                else:
                    logger.warning(f"⚠️ [{file_name}] API调用失败 (状态码: {response.status_code})")
                    await self.api_manager.report_failure(api_key)

            except Exception as e:
                logger.error(f"❌ [{file_name}] API调用异常: {e}")
                await self.api_manager.report_failure(api_key)

            if attempt < MAX_RETRIES - 1:
                wait_time = (API_RETRY_EXPONENTIAL_BASE ** attempt) + API_RETRY_EXPONENTIAL_ADD
                logger.info(f"🔄 [{file_name}] {wait_time}秒后重试 (第{attempt+1}次)")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"❌ [{file_name}] API调用最终失败")
                return None

    async def _save_result(self, content: str, file_path: Path, suffix: str = "_analysis"):
        """保存分析结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = self.output_dir / f"{file_path.stem}{suffix}_{timestamp}.md"

        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(content)
            logger.info(f"💾 分析结果已保存: {output_file}")
            return output_file
        except Exception as e:
            logger.error(f"❌ 保存分析结果失败: {e}")
            return None

    async def process_files(self, files: List[Path]) -> Tuple[int, int]:
        """通用文件处理方法"""
        if not files:
            logger.warning("文件列表为空")
            return 0, 0

        logger.info(f"🚀 开始处理 {len(files)} 个文件")
        success_count = 0
        failed_count = 0

        async def process_single_file(file_path: Path) -> bool:
            return await self._analyze_file(file_path)

        tasks = [process_single_file(file_path) for file_path in files]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"❌ 文件处理异常: {result}")
                failed_count += 1
            elif result:
                success_count += 1
            else:
                failed_count += 1

        logger.info(f"✅ 处理完成: 成功 {success_count} 个, 失败 {failed_count} 个")
        return success_count, failed_count

    async def _analyze_file(self, file_path: Path) -> bool:
        """子类需要实现的具体分析方法"""
        raise NotImplementedError("子类必须实现 _analyze_file 方法")

    def find_files(self, input_dir: Path, file_types: Union[str, List[str]]) -> List[Path]:
        """通用文件查找方法"""
        if isinstance(file_types, str):
            file_types = [file_types]

        files = []
        for file_type in file_types:
            if file_type == 'pdf':
                files.extend(input_dir.rglob("*.pdf"))
            elif file_type == 'media':
                all_extensions = SUPPORTED_AUDIO_EXTENSIONS + SUPPORTED_VIDEO_EXTENSIONS
                for ext in all_extensions:
                    files.extend(input_dir.rglob(f"*{ext}"))
            else:
                files.extend(input_dir.rglob(f"*{file_type}"))

        # 按文件大小排序，小的先处理
        files.sort(key=lambda x: x.stat().st_size)
        return files

    async def run_analysis(self, analyzer_class, api_manager, cache_manager, output_dir, files, **kwargs):
        """通用分析执行方法"""
        async with analyzer_class(api_manager, cache_manager, output_dir, **kwargs) as analyzer:
            success, failed = await analyzer.process_files(files)
            logger.info(f"✅ 分析完成: 成功 {success} 个, 失败 {failed} 个")
            return success, failed

    def create_main(self, analyzer_class, analyzer_name: str, default_input_dir: Path,
                   cache_type: str = "individual", **analyzer_kwargs):
        """通用主函数创建器"""
        def main():
            print(f"🔍 {analyzer_name}")
            print("=" * 50)

            # 获取输入目录
            input_path = input("👉 请输入文件目录路径: ").strip()
            if not input_path:
                input_path = str(default_input_dir)

            input_dir = Path(input_path)
            if not input_dir.exists():
                logger.error(f"❌ 目录不存在: {input_dir}")
                return

            # 设置输出目录
            from config import DEFAULT_ANALYSIS_OUTPUT_DIR
            output_dir = DEFAULT_ANALYSIS_OUTPUT_DIR

            # 确定文件类型
            if 'pdf' in analyzer_name.lower():
                file_types = 'pdf'
            else:
                file_types = 'media'

            # 获取额外的参数（如果有）
            extra_params = {}
            if 'pdf' in analyzer_name.lower():
                pages_per_window = input("👉 请输入每批处理的页数 (默认5): ").strip()
                if pages_per_window:
                    try:
                        extra_params['pages_per_window'] = int(pages_per_window)
                        if extra_params['pages_per_window'] < 1:
                            extra_params['pages_per_window'] = 5
                    except ValueError:
                        extra_params['pages_per_window'] = 5
                logger.info(f"📄 每批处理 {extra_params['pages_per_window']} 页")

            # 查找文件
            files = self.find_files(input_dir, file_types)
            if not files:
                logger.warning("⚠️ 未找到文件")
                return

            logger.info(f"📁 找到 {len(files)} 个文件")

            # 初始化分析器
            from config import API_KEYS, BASE_URL
            api_manager = APIKeyRotationManager(API_KEYS, BASE_URL)
            cache_manager = CacheManager(output_dir, cache_type)

            # 执行分析
            async def run():
                await self.run_analysis(analyzer_class, api_manager, cache_manager,
                                      output_dir, files, **extra_params, **analyzer_kwargs)

            asyncio.run(run())

        return main