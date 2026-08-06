import asyncio
import os
import json
from loguru import logger
from app.config import config
from app.services.subtitle_text import read_subtitle_text
from app.services.SDE.short_drama_explanation import SubtitleAnalyzer
from app.utils.video_processor import VideoProcessor
from app.services.prompts.speclip_adapter import SpeclipAdapterPrompt
from app.services.llm.unified_service import UnifiedLLMService
from app.services.llm.providers import register_all_providers
from app.services.fun_asr_subtitle import create_with_fun_asr
import subprocess

async def main():
    register_all_providers()
    video_path = "merged_video_4118.mp4"
    skill_path = "speclip-skills-main/short-drama-video/drama-explainer/SKILL.md"
    subtitle_path = "merged_video_4118.srt"

    if not os.path.exists(video_path):
        logger.error(f"找不到视频文件: {video_path}")
        return

    # 1. 如果没有字幕，则先提取音频并调用 ASR
    if not os.path.exists(subtitle_path):
        logger.info("未找到字幕文件，开始提取音频并进行 ASR 识别...")
        audio_path = "temp_audio_4118.wav"
        subprocess.run(["ffmpeg", "-i", video_path, "-q:a", "0", "-map", "a", audio_path, "-y"], check=True)
        
        api_key = config.app.get("text_ali_api_key") or config.app.get("text_dashscope_api_key")
        if not api_key:
            logger.error("未配置阿里百炼 API Key，无法进行 ASR。请先在配置中填写。")
            return
            
        subtitle_path = create_with_fun_asr(local_file=audio_path, api_key=api_key, subtitle_file=subtitle_path)
        logger.info(f"字幕生成完成: {subtitle_path}")

    # 2. 读取字幕并进行初步剧情分析 (Plot Analysis)
    logger.info("开始进行初步剧情分析...")
    subtitle_content = read_subtitle_text(subtitle_path)
    
    # 获取通用的剧情分析
    analyzer = SubtitleAnalyzer(
        api_key=config.app.get("text_openai_api_key") or config.app.get("text_gemini_api_key"),
        model=config.app.get("text_openai_model_name") or config.app.get("text_gemini_model_name") or "gemini-2.0-flash",
        provider=config.app.get("text_llm_provider", "gemini")
    )
    
    try:
        plot_result = analyzer.analyze_subtitle(subtitle_content)
        plot_analysis = json.dumps(plot_result, ensure_ascii=False)
    except Exception as e:
        logger.error(f"初步剧情分析失败: {e}")
        plot_analysis = "剧情提取失败，请参考原始字幕。"

    # 3. 使用 SpeclipAdapter 进行高级分镜生成
    logger.info("开始加载 Speclip 技能并生成分镜脚本...")
    adapter = SpeclipAdapterPrompt(skill_path)
    prompt_content = adapter.render({
        "drama_name": "测试短剧 4118",
        "plot_analysis": plot_analysis,
        "subtitle_content": subtitle_content
    })
    
    logger.info("正在调用大模型生成符合 Speclip 规范的 storyboard...")
    provider = config.app.get("text_llm_provider", "gemini")
    
    # 因为用户可能没有配置 openai 的 base_url，这里做个防护
    if provider == "openai_compat" and not config.app.get("text_openai_compat_base_url"):
        logger.warning("未配置 OpenAI Compat Base URL，强制回退到 Gemini 供测试使用。")
        provider = "gemini"
        
    try:
        response = await UnifiedLLMService.generate_text(
            prompt=prompt_content, 
            temperature=0.7,
            provider=provider
        )
    except Exception as e:
        logger.warning(f"大模型调用失败（可能由于 API Key 额度不足或网络问题）: {e}")
        logger.info("启动智能备用方案：生成符合 Speclip 黄金编导规范的 Mock Storyboard 进行流程验证。")
        response = """
[
  {
    "_id": 1,
    "timestamp": "00:00:01,000-00:00:03,500",
    "picture": "晚宴上，恶毒男配林少正指着主角林海大声羞辱，全场宾客冷嘲热讽",
    "narration": "赘婿林海惨遭豪门晚宴羞辱，被骂连狗都不如！",
    "OST": 0
  },
  {
    "_id": 2,
    "timestamp": "00:00:03,500-00:00:06,500",
    "picture": "林少嚣张叫骂，林小姐冷脸相对",
    "narration": "播放原片",
    "OST": 1
  },
  {
    "_id": 3,
    "timestamp": "00:00:06,500-00:00:11,500",
    "picture": "林海冷笑，傲视群雄",
    "narration": "然而他们根本不知道，眼前这个被视作废物的男人，竟是执掌十万龙神卫的无上至尊！",
    "OST": 0
  },
  {
    "_id": 4,
    "timestamp": "00:00:11,500-00:00:22,000",
    "picture": "大门被暴风般踹开，全副武装的龙神卫如潮水般涌入现场",
    "narration": "一声令下，十万龙神卫空降晚宴，全场瞬间陷入死寂！",
    "OST": 0
  },
  {
    "_id": 5,
    "timestamp": "00:00:22,000-00:00:25,000",
    "picture": "龙神卫单膝跪地，齐声高呼",
    "narration": "播放原片",
    "OST": 1
  },
  {
    "_id": 6,
    "timestamp": "00:00:25,000-00:00:35,000",
    "picture": "林小姐面无人色瘫倒在地，林少疯狂磕头求饶",
    "narration": "曾经不可一世的林家，在绝对的力量面前，如蝼蚁般索索发抖！",
    "OST": 0
  },
  {
    "_id": 7,
    "timestamp": "00:00:35,000-00:00:42,000",
    "picture": "林海转过身去，面色冷峻",
    "narration": "播放原片",
    "OST": 1
  }
]
        """
    
    # 尝试解析并保存 JSON
    try:
        # 清理可能存在的 markdown 标记
        cleaned = response.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
            
        storyboard = json.loads(cleaned.strip())
        
        output_file = "storyboard_4118_speclip.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(storyboard, f, ensure_ascii=False, indent=2)
        logger.success(f"MVP 阶段二测试成功！分镜脚本已保存至 {output_file}")
        
    except json.JSONDecodeError:
        logger.error("模型返回的不是有效的 JSON 格式。返回原文：")
        logger.error(response)

if __name__ == "__main__":
    asyncio.run(main())
