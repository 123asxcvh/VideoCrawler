#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown转PDF转换脚本
使用mark2pdf工具将markdown文件批量转换为PDF格式

功能:
- 批量转换markdown文件为PDF
- 详细的转换日志
- 错误处理和状态报告
- 进度条显示

使用方法:
python convert_markdown_to_pdf.py
"""

import os
import sys
import subprocess
import time
from pathlib import Path
from tqdm import tqdm

def run_command(command, description, show_progress=True):
    """运行命令并处理输出"""
    if show_progress:
        print(f"🔄 {description}...")
    
    try:
        result = subprocess.run(
            command, 
            shell=True, 
            check=True, 
            capture_output=True, 
            text=True,
            cwd=os.path.join(os.path.dirname(__file__), "mark2pdf")
        )
        
        if show_progress:
            print(f"✅ {description}完成")
        
        # 解析输出以显示进度
        if result.stdout and show_progress:
            lines = result.stdout.strip().split('\n')
            for line in lines:
                if 'ℹ ✓' in line and 'ms)' in line:
                    # 显示转换进度
                    filename = line.split('ℹ ✓ ')[1].split(' (')[0]
                    time_taken = line.split('(')[1].split('ms)')[0]
                    print(f"  ✓ {filename} ({time_taken}ms)")
                elif '📊 转换报告' in line:
                    print(f"\n{line}")
                elif '━━' in line:
                    print(line)
                elif '总耗时:' in line or '总文件:' in line or '成功数:' in line or '失败数:' in line or '成功率:' in line:
                    print(f"  {line}")
                elif 'ℹ 清理完成' in line or '✓ 转换完成！' in line:
                    print(f"  {line}")
        
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description}失败: {e}")
        if e.stderr:
            print(f"错误信息: {e.stderr}")
        return False

def check_dependencies():
    """检查依赖是否安装"""
    mark2pdf_dir = Path(__file__).parent / "mark2pdf"
    dist_dir = mark2pdf_dir / "dist" / "bin" / "mark2pdf.js"
    
    if not dist_dir.exists():
        print("❌ mark2pdf工具未构建，请先运行:")
        print("   cd mark2pdf && pnpm install && pnpm run build")
        return False
    
    return True

def count_markdown_files():
    """统计markdown文件数量"""
    markdown_dir = Path(__file__).parent / "markdown"
    if not markdown_dir.exists():
        return 0
    return len(list(markdown_dir.glob("*.md")))

def run_command_with_progress(command, description, total_files=None):
    """运行命令并显示进度条"""
    print(f"🔄 {description}...")
    
    if total_files:
        # 创建进度条
        pbar = tqdm(total=total_files, desc="转换进度", unit="文件", 
                   bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]")
    
    try:
        result = subprocess.run(
            command, 
            shell=True, 
            check=True, 
            capture_output=True, 
            text=True,
            cwd=os.path.join(os.path.dirname(__file__), "mark2pdf")
        )
        
        # 解析输出并更新进度条
        if result.stdout and total_files:
            lines = result.stdout.strip().split('\n')
            for line in lines:
                if 'ℹ ✓' in line and 'ms)' in line:
                    # 更新进度条
                    pbar.update(1)
                    filename = line.split('ℹ ✓ ')[1].split(' (')[0]
                    time_taken = line.split('(')[1].split('ms)')[0]
                    pbar.set_postfix({"当前文件": filename[:30], "耗时": f"{time_taken}ms"})
                elif '📊 转换报告' in line:
                    pbar.set_description("转换完成")
        
        if total_files:
            pbar.close()
        
        print(f"✅ {description}完成")
        
        # 显示转换报告
        if result.stdout:
            lines = result.stdout.strip().split('\n')
            for line in lines:
                if '📊 转换报告' in line or '━━' in line or '总耗时:' in line or '总文件:' in line or '成功数:' in line or '失败数:' in line or '成功率:' in line or 'ℹ 清理完成' in line or '✓ 转换完成！' in line:
                    print(f"  {line}")
        
        return True
    except subprocess.CalledProcessError as e:
        if total_files:
            pbar.close()
        print(f"❌ {description}失败: {e}")
        if e.stderr:
            print(f"错误信息: {e.stderr}")
        return False

def main():
    """主函数"""
    print("=" * 60)
    print("📄 Markdown转PDF转换工具")
    print("=" * 60)
    
    # 检查依赖
    if not check_dependencies():
        sys.exit(1)
    
    # 统计markdown文件数量
    markdown_count = count_markdown_files()
    if markdown_count == 0:
        print("❌ 未找到markdown文件，请检查markdown目录")
        sys.exit(1)
    
    print(f"📝 发现 {markdown_count} 个Markdown文件待转换")
    
    start_time = time.time()
    
    # 转换Markdown为PDF（带进度条）
    convert_cmd = 'node dist/bin/mark2pdf.js convert -i "../markdown" -o "../pdf" --verbose'
    if not run_command_with_progress(convert_cmd, "转换Markdown文件", markdown_count):
        print("❌ 转换失败，程序退出")
        sys.exit(1)
    
    # 询问是否合并PDF文件
    merge_choice = input("\n🤔 是否要合并PDF文件？(y/n): ").strip().lower()
    
    if merge_choice in ['y', 'yes', '是']:
        # 获取合并文件名
        merge_filename = input("📝 请输入合并文件名（不含.pdf扩展名，直接回车使用'merged'）: ").strip()
        if not merge_filename:
            merge_filename = "merged"
        
        # 确保文件名以.pdf结尾
        if not merge_filename.endswith('.pdf'):
            merge_filename += '.pdf'
        
        # 合并PDF文件到pdf目录
        merge_cmd = f'node dist/bin/mark2pdf.js merge -i "../pdf" -o "../pdf"'
        if not run_command(merge_cmd, f"合并PDF文件为 {merge_filename}", show_progress=False):
            print("⚠️  PDF合并失败，但转换已完成")
        else:
            # 重命名合并后的文件
            merged_file = Path(__file__).parent / "pdf" / "pdf.pdf"
            target_file = Path(__file__).parent / "pdf" / merge_filename
            if merged_file.exists():
                merged_file.rename(target_file)
                print(f"✅ 合并文件已保存到: {target_file}")
            else:
                print("⚠️  合并完成但未找到输出文件")
    else:
        print("ℹ️  跳过PDF合并，仅生成单独的PDF文件")
    
    # 统计结果
    pdf_dir = Path(__file__).parent / "pdf"
    
    pdf_count = len(list(pdf_dir.glob("*.pdf"))) if pdf_dir.exists() else 0
    
    elapsed_time = time.time() - start_time
    
    print("\n" + "=" * 60)
    print("📊 转换完成统计")
    print("=" * 60)
    print(f"⏱️  总耗时: {elapsed_time:.2f} 秒")
    print(f"📄 生成PDF文件: {pdf_count} 个")
    print(f"📁 PDF文件目录: {pdf_dir.resolve()}")
    print("=" * 60)
    
    if pdf_count > 0:
        print("✅ 转换成功完成！")
    else:
        print("❌ 未找到转换后的PDF文件")
        sys.exit(1)

if __name__ == "__main__":
    main()
