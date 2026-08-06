#!/usr/bin/env python
# -*- coding: UTF-8 -*-

"""
@Project: NarratoAI
@File   : speclip_adapter.py
@Author : AI
@Date   : 2025/5/15
@Description: 动态加载 Speclip Skill Markdown 文件的提示词适配器
"""

import os
from .base import ParameterizedPrompt, PromptMetadata, ModelType, OutputFormat

class SpeclipAdapterPrompt(ParameterizedPrompt):
    """Speclip 技能适配器提示词"""

    def __init__(self, skill_md_path: str):
        self.skill_md_path = skill_md_path
        
        # 尝试读取 skill.md 的名称作为分类和名称
        skill_name = os.path.basename(os.path.dirname(skill_md_path))
        
        metadata = PromptMetadata(
            name=f"speclip_{skill_name}",
            category="speclip_skills",
            version="v1.0",
            description=f"动态加载自 Speclip 的 {skill_name} 技能",
            model_type=ModelType.TEXT,
            output_format=OutputFormat.JSON,
            tags=["speclip", skill_name],
            parameters=["drama_name", "plot_analysis", "subtitle_content"]
        )
        super().__init__(metadata, required_parameters=["drama_name", "plot_analysis", "subtitle_content"])
        
        self._system_prompt = "你是一位专业的短视频解说脚本撰写专家。请严格遵循给定的技能规范（Skill Rules）进行创作，并严格按照JSON格式输出。"
        self._skill_content = self._load_skill_content()
        
    def _load_skill_content(self) -> str:
        """读取 Markdown 文件内容"""
        if os.path.exists(self.skill_md_path):
            try:
                with open(self.skill_md_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                return f"无法读取技能文件: {str(e)}"
        return "技能文件不存在"
        
    def get_template(self) -> str:
        return f"""# 短剧解说脚本创作任务 (Speclip Skill 驱动)

## 任务目标
请为短剧《${{drama_name}}》创作一份高质量的解说脚本。你需要**严格遵循以下来自 Speclip 的专业编导指南**来进行情节筛选、文案撰写和分镜规划。

## Speclip 编导指南 (核心规则)
<speclip_skill_rules>
{self._skill_content}
</speclip_skill_rules>

## 素材信息

### 剧情概述
<plot>
${{plot_analysis}}
</plot>

### 原始字幕（含精确时间戳）
<subtitles>
${{subtitle_content}}
</subtitles>

## 兼容性输出格式要求 (NarratoAI 格式)

为了兼容底层的 FFmpeg 渲染引擎，请将上述 Speclip 指南中生成的 storyboard 概念，转换为以下 JSON 数组格式。**绝不添加任何其他文字、说明或代码块标记**：

{{
  "items": [
    {{
        "_id": 1,
        "timestamp": "00:00:01,000-00:00:05,500",
        "picture": "画面内容描述（可用于后续视觉匹配）",
        "narration": "这里写解说文案（对应 Speclip 的 voiceover 模式）。",
        "OST": 0
    }},
    {{
        "_id": 2,
        "timestamp": "00:00:05,500-00:00:08,000",
        "picture": "原片台词记录在这里，不要写进narration",
        "narration": "播放原片2",
        "OST": 1
    }}
  ]
}}

### 注意事项：
1. **OST=0** 代表纯解说，对应 Speclip 的 `voiceover`。
2. **OST=1** 代表保留原声的高能片段（戏眼），对应 Speclip 的 `original`。此时 `narration` 字段请严格填写 "播放原片+序号"（如"播放原片2"），**切勿把原台词写进 narration 中，否则会导致TTS把原片台词读出来**。
3. 请把你要展示的原片真实台词放在 `picture` 字段中作为备注。
4. 严格执行 Speclip 指南中的“黄金3秒”、“文案克制”、“戏眼优先”等专业要求。

现在请基于以上要求，为短剧《${{drama_name}}》创作最终的 JSON 解说脚本："""
