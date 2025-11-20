#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
B站视频/音频下载器 (v4.0 - 极简版)
"""

import os
import re
import json
import time
import csv
import logging
import subprocess
import sys
import threading
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config import (
    MAX_CONCURRENT,
    LOG_LEVEL,
    LOG_FORMAT,
    AUDIO_FORMAT_STRATEGIES,
    VIDEO_FORMAT_STRATEGIES,
    VIDEO_MERGE_FORMAT,
    AUDIO_OUTPUT_FORMAT,
    AUDIO_QUALITY,
    BILIBILI_DOWNLOADER_VERSION,
    BILIBILI_DOWNLOADER_NAME,
    CSV_INPUT_DIR,
    VIDEO_OUTPUT_DIR,
)

logging.basicConfig(level=getattr(logging, LOG_LEVEL, "INFO"), format=LOG_FORMAT)
logger = logging.getLogger(__name__)

class BilibiliDownloader:
    def __init__(self, output_dir: Path, max_workers: int = 3):
        self.base_output_dir = output_dir
        self.max_workers = max_workers
        self.cache_file = self.base_output_dir / "download_cache.json"
        self.download_cache = self._load_cache()
        self._cache_lock = threading.Lock()

        removed_count = self.cleanup_cache()
        if removed_count > 0:
            logger.info(f"启动时清理了 {removed_count} 个无效缓存条目")

        logger.info(f"下载器初始化完成。输出目录: {self.base_output_dir.resolve()}")
        logger.info(f"并发数设置为: {self.max_workers}")

    def _load_cache(self) -> Dict:
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_cache(self):
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.download_cache, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    @staticmethod
    def _extract_video_id(url: str) -> Optional[str]:
        match = re.search(r'(?:BV[1-9a-zA-Z]{10}|av\d+)', url)
        return match.group(0) if match else None

    def _is_downloaded(self, video_id: str) -> bool:
        if video_id not in self.download_cache:
            return False

        cached_info = self.download_cache[video_id]
        filepath = cached_info.get('filepath', '')

        if not filepath or filepath == 'N/A':
            self._remove_from_cache(video_id)
            return False

        if not os.path.exists(filepath):
            self._remove_from_cache(video_id)
            return False

        return True

    def _add_to_cache(self, video_id: str, info: Dict):
        with self._cache_lock:
            self.download_cache[video_id] = {
                'title': info.get('title', 'N/A'),
                'uploader': info.get('uploader', 'N/A'),
                'upload_date': info.get('upload_date', 'N/A'),
                'download_date': time.strftime("%Y-%m-%d %H:%M:%S"),
                'filepath': info.get('_filename', 'N/A')
            }
            self._save_cache()

    def _remove_from_cache(self, video_id: str):
        with self._cache_lock:
            if video_id in self.download_cache:
                del self.download_cache[video_id]
                self._save_cache()

    def cleanup_cache(self) -> int:
        removed_count = 0
        with self._cache_lock:
            invalid_ids = []
            for video_id, info in self.download_cache.items():
                filepath = info.get('filepath', '')
                if not filepath or filepath == 'N/A' or not os.path.exists(filepath):
                    invalid_ids.append(video_id)

            for video_id in invalid_ids:
                del self.download_cache[video_id]
                removed_count += 1

            if removed_count > 0:
                self._save_cache()

        return removed_count

    def get_cache_info(self) -> Dict:
        with self._cache_lock:
            total_entries = len(self.download_cache)
            valid_entries = 0
            total_size = 0

            for video_id, info in self.download_cache.items():
                filepath = info.get('filepath', '')
                if filepath and filepath != 'N/A' and os.path.exists(filepath):
                    valid_entries += 1
                    try:
                        total_size += os.path.getsize(filepath)
                    except OSError:
                        pass

            return {
                'total_entries': total_entries,
                'valid_entries': valid_entries,
                'invalid_entries': total_entries - valid_entries,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'cache_file': str(self.cache_file)
            }

    def download_single_media(self, url: str, title: str, media_type: str = "audio") -> Tuple[bool, str]:
        self.base_output_dir.mkdir(parents=True, exist_ok=True)

        video_id = self._extract_video_id(url)
        if not video_id:
            return False, f"无效的URL，无法提取ID: {url}"

        if self._is_downloaded(video_id):
            logger.info(f"[{title}] 已存在于缓存中，跳过下载。")
            return True, "已缓存"

        clean_title = "".join(c if c.isalnum() or c in " ._-" else "_" for c in title)
        output_template = str(self.base_output_dir / f"{clean_title}.%(ext)s")

        if media_type == "audio":
            format_strategies = AUDIO_FORMAT_STRATEGIES
        else:
            format_strategies = VIDEO_FORMAT_STRATEGIES

        for i, format_selector in enumerate(format_strategies):
            try:
                if media_type == "audio":
                    cmd = [
                        'yt-dlp',
                        '-x',
                        '--audio-format', AUDIO_OUTPUT_FORMAT,
                        '--audio-quality', AUDIO_QUALITY,
                        '--postprocessor-args', f'ffmpeg:-acodec {AUDIO_OUTPUT_FORMAT}',
                        '-f', format_selector,
                        '--no-simulate',
                        '--print', 'FINAL_FILEPATH:%(filename)s',
                        '-o', output_template,
                        '--no-warnings',
                        '--quiet',
                        '--no-progress',
                        url
                    ]
                else:
                    cmd = [
                        'yt-dlp',
                        '-f', format_selector,
                        '--merge-output-format', VIDEO_MERGE_FORMAT,
                        '--no-simulate',
                        '--print', 'FINAL_FILEPATH:%(filename)s',
                        '-o', output_template,
                        '--no-warnings',
                        '--quiet',
                        '--no-progress',
                        url
                    ]

                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='replace'
                )

                final_filepath = None
                while True:
                    output = process.stdout.readline()
                    if output == '' and process.poll() is not None:
                        break
                    if output:
                        output = output.strip()
                        if output.startswith("FINAL_FILEPATH:"):
                            final_filepath = output[len("FINAL_FILEPATH:"):].strip()

                process.wait()

                if process.returncode != 0:
                    stderr_output = process.stderr.read().strip()
                    logger.warning(f"[{title}] 格式策略 {i+1} 失败: {format_selector}")
                    if stderr_output and "Requested format is not available" in stderr_output:
                        continue
                    else:
                        return False, f"下载失败: {stderr_output[:200] if stderr_output else '未知错误'}"

                if not final_filepath or not os.path.exists(final_filepath):
                    logger.warning(f"[{title}] 文件不存在: {final_filepath}")

                    output_dir = os.path.dirname(output_template)
                    if os.path.exists(output_dir):
                        if media_type == "audio":
                            possible_extensions = [f'.{AUDIO_OUTPUT_FORMAT}', '.m4a', '.mp4', '.webm', '.wav']
                        else:
                            possible_extensions = [f'.{VIDEO_MERGE_FORMAT}', '.mkv', '.webm', '.flv', '.avi', '.mov']

                        for file in os.listdir(output_dir):
                            if any(file.endswith(ext) for ext in possible_extensions):
                                if video_id in file or any(word in file for word in title.split()[:3] if len(word) > 2):
                                    final_filepath = os.path.join(output_dir, file)
                                    logger.info(f"[{title}] 智能检测到文件: {final_filepath}")
                                    break

                    if not final_filepath or not os.path.exists(final_filepath):
                        continue

                self._add_to_cache(video_id, {
                    'title': title,
                    '_filename': final_filepath,
                    'uploader': 'N/A',
                    'upload_date': 'N/A'
                })

                logger.info(f"✅ [{title}] 下载成功 (使用格式策略 {i+1}: {format_selector})")
                return True, "下载成功"

            except Exception as e:
                logger.warning(f"[{title}] 格式策略 {i+1} 异常: {e}")
                if i < len(format_strategies) - 1:
                    continue
                else:
                    return False, str(e)

        return False, "所有格式策略均失败"

    def download_from_tasks(self, tasks: List[Tuple[str, str]], media_type: str = "audio"):
        if not tasks:
            logger.warning("任务列表为空，无需下载。")
            return

        media_display = "MP3音频" if media_type == "audio" else "MP4视频"
        logger.info(f"准备并发下载 {len(tasks)} 个{media_display}任务，最大并发数: {self.max_workers}...")

        success_count = 0
        failed_count = 0

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_task = {
                executor.submit(self.download_single_media, url, title, media_type): title
                for url, title in tasks
            }

            for future in as_completed(future_to_task):
                title = future_to_task[future]
                try:
                    success, message = future.result()
                    if success:
                        success_count += 1
                    else:
                        failed_count += 1
                        logger.warning(f"任务 [{title}] 失败: {message}")
                except Exception as e:
                    failed_count += 1
                    logger.error(f"任务 [{title}] 执行时抛出异常: {e}")

        logger.info("=" * 50)
        logger.info("所有下载任务已完成。")
        logger.info(f"📊 统计: 成功 {success_count} 个, 失败 {failed_count} 个。")

def check_dependencies():
    try:
        subprocess.run(['yt-dlp', '--version'], capture_output=True, check=True, encoding='utf-8')
        logger.info("✅ yt-dlp 已安装。")
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("❌ 错误: yt-dlp 未安装或不在系统PATH中。")
        logger.error("请参考 https://github.com/yt-dlp/yt-dlp 安装。")
        sys.exit(1)

    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True, encoding='utf-8')
        logger.info("✅ ffmpeg 已安装。")
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("❌ 错误: ffmpeg 未安装或不在系统PATH中。")
        logger.error("它是视频合并和音频提取所必需的。")
        sys.exit(1)

def get_tasks_from_csv(csv_path: Path) -> List[Tuple[str, str]]:
    """从单个CSV文件获取任务列表"""
    if not csv_path.exists():
        logger.error(f"CSV文件不存在: {csv_path}")
        return []

    rows = []
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            headers = next(reader, None)
            for row in reader:
                if row and len(row) > 0:
                    url_cell = row[0].strip()
                    if url_cell.startswith(('http://', 'https://')):
                        rows.append(row)
    except Exception as e:
        logger.error(f"读取CSV文件失败 {csv_path}: {e}")
        return []

    if not rows:
        logger.warning(f"CSV文件 {csv_path.name} 中未找到有效URL")
        return []

    rows.reverse()

    tasks = []
    for i, row in enumerate(rows):
        url = row[0].strip()
        title_text = "无标题"
        if len(row) > 5 and row[5].strip():
            title_text = row[5].strip()
        elif len(row) > 1 and row[1].strip():
            title_text = row[1].strip()

        clean_title = "".join(c if c.isalnum() or c in " ._-" else "_" for c in title_text)
        display_title = f"{i+1}. {clean_title}"
        tasks.append((url, display_title))

    return tasks

def get_tasks_from_csv_folder(csv_folder_path: Path) -> List[Tuple[str, str]]:
    """从CSV文件夹中所有CSV文件获取任务列表"""
    if not csv_folder_path.exists():
        logger.error(f"CSV文件夹不存在: {csv_folder_path}")
        return []

    csv_files = list(csv_folder_path.glob("*.csv"))
    if not csv_files:
        logger.warning(f"CSV文件夹 {csv_folder_path} 中没有找到CSV文件")
        return []

    logger.info(f"📁 找到 {len(csv_files)} 个CSV文件:")

    all_tasks = []

    for csv_file in csv_files:
        try:
            file_tasks = get_tasks_from_csv(csv_file)
            if file_tasks:
                logger.info(f"  📄 {csv_file.name}: {len(file_tasks)} 个任务")
                all_tasks.extend(file_tasks)
            else:
                logger.warning(f"  ⚠️ {csv_file.name}: 无有效任务")
        except Exception as e:
            logger.error(f"  ❌ {csv_file.name}: 处理失败 - {e}")

    if all_tasks:
        logger.info(f"📊 总共找到 {len(all_tasks)} 个下载任务")
    else:
        logger.warning("⚠️ 没有找到任何有效的下载任务")

    return all_tasks

def main():
    check_dependencies()

    print("=" * 60)
    print(f"🎵 {BILIBILI_DOWNLOADER_NAME} ({BILIBILI_DOWNLOADER_VERSION})")
    print("=" * 60)

    # 选择处理模式
    print("\n请选择处理模式:")
    print("1. 处理单个CSV文件")
    print("2. 处理data/csv文件夹中的所有CSV")
    print("3. 查看CSV文件/文件夹信息")

    while True:
        mode_choice = input("\n👉 请输入选择 (1/2/3): ").strip()
        if mode_choice == "1":
            process_single_csv()
            break
        elif mode_choice == "2":
            process_csv_folder()
            break
        elif mode_choice == "3":
            show_csv_info()
        else:
            print("❌ 无效选择，请输入 1、2 或 3")

def process_single_csv():
    """处理单个CSV文件"""
    print("\n" + "=" * 40)
    print("📄 处理单个CSV文件")
    print("=" * 40)

    csv_file_path = input("👉 请输入CSV文件路径: ").strip()

    if not csv_file_path:
        logger.warning("未提供CSV文件路径，返回主菜单。")
        return

    csv_path = Path(csv_file_path)
    if not csv_path.exists():
        logger.error(f"❌ 文件不存在: {csv_path}")
        return

    if not csv_path.suffix.lower() == '.csv':
        logger.error(f"❌ 文件格式错误，必须是CSV文件: {csv_path}")
        return

    print(f"✅ 已选择文件: {csv_path.name}")

    # 选择下载格式
    print("\n请选择下载格式:")
    print("1. 音频 (MP3)")
    print("2. 视频 (MP4)")

    while True:
        choice = input("👉 请输入选择 (1/2): ").strip()
        if choice == "1":
            media_type = "audio"
            format_display = "MP3音频"
            break
        elif choice == "2":
            media_type = "video"
            format_display = "MP4视频"
            break
        else:
            print("❌ 无效选择，请输入 1 或 2")

    print(f"✅ 已选择: {format_display}")

    # 调用核心处理函数
    print(f"📁 输出目录: {VIDEO_OUTPUT_DIR / csv_path.stem}")
    process_single_csv_file(csv_path, media_type, format_display)

def process_single_csv_file(csv_path: Path, media_type: str, format_display: str) -> tuple[int, int]:
    """处理单个CSV文件的核心逻辑，返回成功和失败的数量"""
    # 设置输出目录 - 以CSV文件名创建子文件夹
    csv_stem = csv_path.stem  # 获取不带扩展名的文件名
    output_dir = VIDEO_OUTPUT_DIR / csv_stem
    max_workers = MAX_CONCURRENT

    # 获取任务
    tasks = get_tasks_from_csv(csv_path)

    if not tasks:
        logger.warning(f"CSV文件 {csv_path.name} 中没有有效的下载任务。")
        return 0, 0

    print(f"📋 {csv_path.name} 包含 {len(tasks)} 个任务")

    # 显示处理信息
    print(f"\n{'='*60}")
    print(f"🎵 开始处理: {csv_path.name}")
    print(f"📁 输出目录: {output_dir.resolve()}")
    print(f"📋 任务数量: {len(tasks)}")
    print(f"🎵 下载格式: {format_display}")
    print('='*60)

    # 开始下载
    downloader = BilibiliDownloader(output_dir=output_dir, max_workers=max_workers)
    downloader.download_from_tasks(tasks, media_type)

    # 统计处理结果
    cache_info = downloader.get_cache_info()
    success_count = cache_info['valid_entries']
    failed_count = len(tasks) - success_count

    print(f"\n✅ {csv_path.name} 处理完成:")
    print(f"   成功: {success_count} 个")
    print(f"   失败: {failed_count} 个")
    print(f"📁 文件保存在: {output_dir.resolve()}")

    return success_count, failed_count

def process_csv_folder():
    """处理整个CSV文件夹"""
    print("\n" + "=" * 40)
    print("📁 处理CSV文件夹")
    print("=" * 40)

    # 直接使用固定的CSV文件夹路径
    csv_folder = CSV_INPUT_DIR

    if not csv_folder.exists():
        logger.error(f"❌ 目录不存在: {csv_folder}")
        logger.error("请确保 data/csv 目录存在并包含CSV文件")
        return

    print(f"✅ 使用固定目录: {csv_folder.name}")
    print(f"📍 输入目录: {csv_folder}")

    # 选择下载格式
    print("\n请选择下载格式:")
    print("1. 音频 (MP3)")
    print("2. 视频 (MP4)")

    while True:
        choice = input("👉 请输入选择 (1/2): ").strip()
        if choice == "1":
            media_type = "audio"
            format_display = "MP3音频"
            break
        elif choice == "2":
            media_type = "video"
            format_display = "MP4视频"
            break
        else:
            print("❌ 无效选择，请输入 1 或 2")

    print(f"✅ 已选择: {format_display}")

    # 获取所有CSV文件
    csv_files = list(csv_folder.glob("*.csv"))
    if not csv_files:
        logger.warning("CSV文件夹中没有找到任何CSV文件。")
        return

    logger.info(f"📄 找到 {len(csv_files)} 个CSV文件，准备逐个处理...")

    # 逐个处理每个CSV文件，调用单个CSV处理函数
    total_success_count = 0
    total_failed_count = 0

    for csv_file in csv_files:
        logger.info(f"\n📁 正在处理CSV文件: {csv_file.name}")
        success_count, failed_count = process_single_csv_file(csv_file, media_type, format_display)
        total_success_count += success_count
        total_failed_count += failed_count

    # 显示总体统计
    print(f"\n{'='*60}")
    print("🎉 所有CSV文件处理完成！")
    print(f"📊 总体统计:")
    print(f"   ✅ 成功下载: {total_success_count} 个文件")
    print(f"   ❌ 下载失败: {total_failed_count} 个文件")
    print(f"📁 输出目录: {csv_folder.parent / 'videos'}")
    print('='*60)

def show_csv_info():
    """查看CSV文件/文件夹信息"""
    print("\n" + "=" * 40)
    print("🔍 查看CSV信息")
    print("=" * 40)

    print("请选择查看类型:")
    print("1. 查看单个CSV文件")
    print("2. 查看data/csv文件夹")

    while True:
        info_choice = input("👉 请输入选择 (1/2): ").strip()
        if info_choice == "1":
            csv_path = input("👉 请输入CSV文件路径: ").strip()
            if not csv_path:
                logger.warning("未提供CSV文件路径，返回主菜单。")
                return
            path = Path(csv_path)
            if not path.exists():
                logger.error(f"❌ 文件不存在: {path}")
                return
            break
        elif info_choice == "2":
            # 直接使用固定的文件夹路径
            path = CSV_INPUT_DIR
            if not path.exists():
                logger.error(f"❌ 目录不存在: {path}")
                logger.error("请确保 data/csv 目录存在并包含CSV文件")
                return
            break
        else:
            print("❌ 无效选择，请输入 1 或 2")

    if not path.exists():
        logger.error(f"❌ 路径不存在: {path}")
        return

    if path.is_file():
        # 检查单个文件
        if path.suffix.lower() != '.csv':
            print(f"❌ 文件不是CSV格式: {path}")
            return

        print(f"\n📄 CSV文件信息:")
        print(f"   文件路径: {path.resolve()}")
        print(f"   文件大小: {path.stat().st_size} 字节")

        tasks = get_tasks_from_csv(path)
        if tasks:
            print(f"   有效任务数: {len(tasks)}")
            print(f"   前3个任务:")
            for title in [t[1] for t in tasks[:3]]:
                print(f"     {title}")
        else:
            print("   ❌ 没有找到有效任务")

    elif path.is_dir():
        # 检查文件夹
        csv_files = list(path.glob("*.csv"))

        print(f"\n📁 CSV文件夹信息:")
        print(f"   文件夹路径: {path.resolve()}")
        print(f"   包含CSV文件数: {len(csv_files)}")

        if csv_files:
            print(f"   文件列表:")
            for csv_file in csv_files:
                size = csv_file.stat().st_size
                tasks = get_tasks_from_csv(csv_file)
                print(f"     {csv_file.name} ({size:,} 字节) - {len(tasks)} 个任务")

            total_tasks = 0
            for csv_file in csv_files:
                tasks = get_tasks_from_csv(csv_file)
                total_tasks += len(tasks)

            print(f"\n   总任务数: {total_tasks}")
        else:
            print("   ⚠️ 文件夹中没有CSV文件")

    else:
        print(f"❌ 既不是文件也不是目录: {path}")

if __name__ == "__main__":
    main()