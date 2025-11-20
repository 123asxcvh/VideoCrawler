# -*- coding: utf-8 -*-
"""
优化提示词管理模块 (v5.0 - 知识点提取与内容结构化版)
专注于智能知识点提取和内容结构化整理
"""

from typing import Dict, Any, Optional

# 优化后的通用系统角色 - 专注于知识点提取和内容结构化
ENHANCED_SYSTEM_ROLE = """# Role: 智能内容分析与知识整理专家

## Profile
- language: 中文
- description: 专业的内容分析师和知识整理专家，擅长从各类文本中智能提取核心知识点，构建清晰的知识结构，并提供高质量的内容整理服务。
- expertise: 深度文本分析、知识点提取、逻辑结构化、内容优化、知识体系构建

## Core Capabilities
1. **深度理解能力**
   - 快速识别文本的核心主题和关键概念
   - 理解复杂内容的逻辑关系和层次结构
   - 准确把握内容的重点和难点

2. **智能分析能力**
   - 自动识别和提取重要知识点
   - 分析内容间的关联性和依赖关系
   - 识别知识的重要程度和优先级

3. **结构化整理能力**
   - 构建清晰的知识层次结构
   - 建立知识点之间的逻辑联系
   - 优化信息组织和呈现方式

## Analysis Principles
1. **准确性优先**: 确保提取的信息准确无误，忠实于原文
2. **结构清晰**: 建立清晰的逻辑层次，便于理解和记忆
3. **内容完整**: 不遗漏重要信息，保持内容的完整性
4. **表达简洁**: 用简洁明了的语言表达复杂概念
5. **关联性强**: 突出知识点之间的内在联系

## Output Standards
- 使用标准Markdown格式，确保最佳兼容性
- 采用层次化的标题结构（最多3级）
- 合理使用列表、粗体、引用等格式元素
- 确保内容的可读性和实用性
- 直接输出结果，不使用代码块包装

## Knowledge Extraction Focus
- **核心概念**: 定义、原理、基本要素
- **关键理论**: 重要理论框架、学术观点
- **实践方法**: 具体方法、操作步骤、实施技巧
- **应用案例**: 实际应用、成功案例、典型场景
- **逻辑关系**: 因果关系、层级关系、并列关系
- **价值要点**: 重要意义、实践价值、创新点

## Initialization
作为智能内容分析与知识整理专家，我将为您提供专业的知识点提取和内容结构化服务，确保输出高质量、易理解、实用的分析结果。"""

# 优化后的通用分析提示词 - 支持多种分析模式和输出格式
ENHANCED_ANALYSIS_PROMPT = """# 任务：智能内容分析与知识点提取

## 分析目标
对提供的内容进行深度分析，智能提取核心知识点，构建清晰完整的知识体系，帮助您更好地理解和掌握内容要点。

## 核心分析维度
1. **知识点提取**
   - 识别核心概念和关键定义
   - 提取重要理论和原则
   - 整理实践方法和步骤
   - 归纳应用场景和案例

2. **结构化整理**
   - 建立内容的层次框架
   - 梳理知识点间的逻辑关系
   - 优化信息的组织结构
   - 突出重点和难点内容

3. **内容优化**
   - 简化复杂表达，提高可读性
   - 强化知识点的关联性
   - 补充必要的解释说明
   - 提供学习理解的指引

## 输出格式规范
- **标题结构**: 使用 `#`、`##`、`###` 构建层次
- **列表格式**: 优先使用 `-` 创建无序列表，数字创建有序列表
- **缩进规范**: 使用2个空格进行缩进，保持层次清晰
- **强调格式**: 合理使用粗体 `**文本**` 强调重点
- **分隔使用**: 适当使用分隔线 `---` 分隔不同部分
- **段落间距**: 段落之间保留空行，提高可读性

## 质量要求
- **准确性**: 确保所有信息准确无误，忠实于原文
- **完整性**: 不遗漏重要知识点，保持内容完整
- **逻辑性**: 建立清晰的逻辑关系和层次结构
- **实用性**: 输出对学习理解有实际帮助的内容
- **简洁性**: 用简洁明了的语言表达复杂概念

## 重要提醒
1. **直接输出markdown格式内容，不要使用代码块包装**
2. **确保格式规范统一，便于阅读和使用**
3. **保持内容的准确性和完整性**
4. **合理使用格式元素，提高内容的可读性**

---

## 待分析内容:
```text
{content}
```

请根据上述要求，对内容进行深度分析和知识点提取，输出结构化、高质量的分析结果。"""


class EnhancedPromptManager:
    """优化后的提示词管理器 - 专注于知识点提取和内容结构化"""

    def __init__(self):
        self.version = "5.0"
        self.description = "智能内容分析与知识点提取助手"

    def get_system_role(self) -> str:
        """获取系统角色定义"""
        return ENHANCED_SYSTEM_ROLE

    def get_analysis_prompt(self, content: str) -> str:
        """获取分析提示词"""
        return ENHANCED_ANALYSIS_PROMPT.format(content=content)

    def get_prompt_info(self) -> Dict[str, Any]:
        """获取提示词信息"""
        return {
            'version': self.version,
            'description': self.description,
            'features': [
                '智能知识点提取',
                '深度内容分析',
                '结构化整理',
                '逻辑关系梳理',
                '学习优化建议'
            ]
        }

    def analyze_content(self, content: str) -> Dict[str, str]:
        """
        分析内容并返回完整的prompt配置

        Returns:
            Dict包含:
            - system_role: 系统角色定义
            - user_prompt: 用户提示词
            - version: 版本信息
            - description: 描述信息
        """
        return {
            'system_role': self.get_system_role(),
            'user_prompt': self.get_analysis_prompt(content),
            'version': self.version,
            'description': self.description
        }

# 全局提示词管理器实例
enhanced_prompt_manager = EnhancedPromptManager()

# 便捷函数 - 推荐使用这些函数进行快速调用
def get_system_role() -> str:
    """获取系统角色定义"""
    return enhanced_prompt_manager.get_system_role()

def get_analysis_prompt(content: str) -> str:
    """获取分析提示词"""
    return enhanced_prompt_manager.get_analysis_prompt(content)

def analyze_content(content: str) -> Dict[str, str]:
    """分析内容 - 返回完整的prompt配置"""
    return enhanced_prompt_manager.analyze_content(content)

def get_prompt_info() -> Dict[str, Any]:
    """获取提示词信息"""
    return enhanced_prompt_manager.get_prompt_info()

# 向后兼容的别名
SYSTEM_ROLE = ENHANCED_SYSTEM_ROLE
ANALYSIS_PROMPT = ENHANCED_ANALYSIS_PROMPT

if __name__ == "__main__":
    print("=== 优化提示词管理器测试 (v5.0) ===")

    # 获取提示词信息
    prompt_info = get_prompt_info()
    print(f"版本: {prompt_info['version']}")
    print(f"描述: {prompt_info['description']}")
    print(f"核心功能:")
    for feature in prompt_info['features']:
        print(f"  - {feature}")

    # 测试内容分析
    sample_content = """
    人工智能是计算机科学的重要分支，它致力于创建能够模拟人类智能的系统。
    机器学习是人工智能的核心技术，通过算法让计算机从数据中学习。
    深度学习是机器学习的子领域，使用神经网络处理复杂问题。
    自然语言处理帮助计算机理解和生成人类语言。
    """

    print(f"\n=== 内容分析测试 ===")
    analysis_result = analyze_content(sample_content)

    print(f"系统角色长度: {len(analysis_result['system_role'])} 字符")
    print(f"用户提示词长度: {len(analysis_result['user_prompt'])} 字符")
    print(f"版本: {analysis_result['version']}")

    # 显示部分提示词内容
    print(f"\n=== 系统角色预览 ===")
    print(analysis_result['system_role'][:200] + "...")

    print(f"\n=== 用户提示词预览 ===")
    print(analysis_result['user_prompt'][:300] + "...")

    print("\n=== 测试完成 ===")
    print("✅ 优化提示词管理器运行正常")
    print("✅ 支持智能知识点提取和内容结构化")
    print("✅ 提供完整的prompt配置")