#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PDF分析器 (v6.0 - 批量页数处理版)
参考 main.py 设计，支持按页批量处理PDF文件
"""

import asyncio
import aiofiles
import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Tuple
import logging
import re
from tqdm.asyncio import tqdm

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config import (
    DEFAULT_PDF_DIR, DEFAULT_TEMPERATURE, MAX_TEXT_LENGTH,
    LOG_LEVEL, LOG_FORMAT, MAX_CONCURRENT,
    PDF_ANALYZER_VERSION, PDF_ANALYZER_NAME,
    DEFAULT_PAGES_PER_WINDOW, CACHE_TYPE_UNIFIED
)
from scripts.analyzer.base_analyzer import BaseAnalyzer

logging.basicConfig(level=getattr(logging, LOG_LEVEL, "INFO"), format=LOG_FORMAT)
logger = logging.getLogger(__name__)

class PDFAnalyzer(BaseAnalyzer):
    """PDF文件分析器 - 支持批量页数处理"""

    def __init__(self, api_manager, cache_manager, output_dir, pages_per_window: int = DEFAULT_PAGES_PER_WINDOW):
        super().__init__(api_manager, cache_manager, output_dir)
        self.pages_per_window = pages_per_window

    def get_page_text(self, pdf_document: fitz.Document, page_num: int) -> str:
        """从PDF页面提取并清理文本"""
        page = pdf_document[page_num]
        text = page.get_text()
        return re.sub(r'\s+', ' ', text).strip()

    async def _analyze_file(self, file_path: Path) -> bool:
        """分析单个PDF文件 - 按页批量处理"""
        try:
            # 打开PDF文档
            pdf_document = fitz.open(file_path)
            total_pages = pdf_document.page_count

            # 分页处理窗口
            windows = self._split_into_windows(total_pages, self.pages_per_window)

            logger.info(f"🔄 开始处理: {file_path.name} ({total_pages}页, {len(windows)}个批次)")

            # 提取所有页面文本
            page_texts = [self.get_page_text(pdf_document, i) for i in range(total_pages)]
            pdf_document.close()

            # 检查缓存
            cache_data = await self._check_complete_cache(file_path, windows)
            if cache_data:
                logger.info(f"📋 发现完整缓存: {file_path.name}")
                await self._merge_and_save_results(file_path, cache_data, windows)
                return True

            # 批量处理每个窗口
            semaphore = asyncio.Semaphore(MAX_CONCURRENT)

            async def process_window_with_semaphore(start_page: int, end_page: int) -> Tuple[int, int, str]:
                async with semaphore:
                    return start_page, end_page, await self._process_window(file_path, page_texts, start_page, end_page)

            # 创建所有任务
            tasks = [process_window_with_semaphore(start, end) for start, end in windows]

            # 并发处理所有窗口
            results = await tqdm.gather(*tasks, desc=f"📄 处理 {file_path.name}")

            # 合并结果
            await self._merge_and_save_results(file_path, results, windows)

            logger.info(f"✅ 处理完成: {file_path.name}")
            return True

        except Exception as e:
            logger.error(f"❌ 分析PDF失败 {file_path.name}: {e}")
            return False

    def _split_into_windows(self, total_pages: int, pages_per_window: int) -> List[Tuple[int, int]]:
        """按固定页数对PDF进行分块"""
        return [(i, min(i + pages_per_window, total_pages)) for i in range(0, total_pages, pages_per_window)]

    async def _check_complete_cache(self, file_path: Path, windows: List[Tuple[int, int]]) -> List[str]:
        """检查是否有完整的缓存"""
        cache_data = await self.cache_manager.load_from_cache(file_path)
        if not cache_data:
            return None

        # 检查缓存是否包含所有窗口
        for start_page, end_page in windows:
            window_key = f"pages_{start_page}_{end_page}"
            if window_key not in cache_data:
                return None

        # 提取所有缓存结果
        results = []
        for start_page, end_page in windows:
            window_key = f"pages_{start_page}_{end_page}"
            results.append(cache_data[window_key])

        return results

    async def _process_window(self, file_path: Path, page_texts: List[str], start_page: int, end_page: int) -> str:
        """处理单个页面窗口"""
        window_key = f"pages_{start_page}_{end_page}"

        # 检查缓存
        cache_data = await self.cache_manager.load_from_cache(file_path)
        if cache_data and window_key in cache_data:
            logger.info(f"📋 从缓存加载窗口 {start_page+1}-{end_page}: {file_path.name}")
            return cache_data[window_key]

        # 提取窗口内容
        content_parts = []
        for i in range(start_page, min(end_page, len(page_texts))):
            if page_texts[i]:  # 只添加非空页面
                content_parts.append(f"第{i+1}页内容:\n{page_texts[i]}")

        if not content_parts:
            return f"## 第{start_page+1}-{end_page}页\n\n（该页面范围无有效内容）"

        window_content = "\n\n".join(content_parts)

        # 限制文本长度
        if len(window_content) > MAX_TEXT_LENGTH:
            window_content = window_content[:MAX_TEXT_LENGTH] + "..."
            logger.warning(f"⚠️ 窗口内容过长，已截取: {file_path.name} 页面{start_page+1}-{end_page}")

        # 调用API分析
        analysis_result = await self._call_api_with_retry(
            window_content, f"{file_path.name}_pages_{start_page+1}-{end_page}", DEFAULT_TEMPERATURE
        )

        if analysis_result:
            # 保存到缓存
            if not cache_data:
                cache_data = {}
            cache_data[window_key] = analysis_result
            await self.cache_manager.save_to_cache(cache_data, file_path)

            return analysis_result

        return f"## 第{start_page+1}-{end_page}页\n\n（分析失败）"

    async def _merge_and_save_results(self, file_path: Path, results: List, windows: List[Tuple[int, int]]):
        """合并所有分析结果并保存为单个文件"""
        merged_content = []

        # 添加主标题
        merged_content.append(f"# {file_path.stem} - 分析报告")
        merged_content.append("")

        # 处理结果
        if isinstance(results[0], str):  # 来自缓存的情况
            window_results = results
        else:  # 来自直接处理的情况 (start_page, end_page, result)
            window_results = [result for _, _, result in results]

        # 合并所有窗口结果
        for i, (result, (start_page, end_page)) in enumerate(zip(window_results, windows)):
            if result:
                merged_content.append(f"## 第{start_page + 1}-{end_page}页分析")
                merged_content.append("")

                # 清理结果内容
                lines = result.split('\n')
                # 跳过已有的标题行
                content_lines = []
                for line in lines:
                    line = line.strip()
                    if line and not line.startswith('# '):
                        content_lines.append(line)

                merged_content.extend(content_lines)

                if i < len(windows) - 1:  # 不是最后一个窗口
                    merged_content.extend(["", "---", ""])

        # 保存文件
        output_filename = f"{file_path.stem}_analysis.md"
        output_path = self.output_dir / output_filename

        try:
            async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
                await f.write('\n'.join(merged_content))
            logger.info(f"💾 分析结果已保存: {output_path}")
        except Exception as e:
            logger.error(f"❌ 保存分析结果失败: {e}")

# 使用基类的通用main函数
base_analyzer = BaseAnalyzer(None, None, None)
main = base_analyzer.create_main(
    PDFAnalyzer,
    f"{PDF_ANALYZER_NAME} ({PDF_ANALYZER_VERSION})",
    DEFAULT_PDF_DIR,
    cache_type=CACHE_TYPE_UNIFIED,
    pages_per_window=DEFAULT_PAGES_PER_WINDOW
)

if __name__ == "__main__":
    main()