#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import argparse
import asyncio
import json
import subprocess
from loguru import logger

# 引入项目依赖
from app.config import config
from app.models.schema import VideoClipParams
from app.services.jianying_task import start_export_jianying_draft
from app.services.llm.providers import register_all_providers
from app.services.subtitle_text import read_subtitle_text
from app.services.SDE.short_drama_explanation import SubtitleAnalyzer
from app.services.prompts.speclip_adapter import SpeclipAdapterPrompt
from app.services.llm.unified_service import UnifiedLLMService
from app.services.fun_asr_subtitle import create_with_fun_asr
from app.services.trend_analyzer import TrendAnalyzerService

def setup_logger():
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:7}</level> | <cyan>{message}</cyan>",
        level="INFO"
    )

async def run_analyze(args):
    """技能一：分析原视频，进行 ASR 语音识别与大模型分镜 (storyboard) 编导生成"""
    register_all_providers()
    video_path = args.video
    subtitle_path = args.srt or video_path.rsplit(".", 1)[0] + ".srt"
    skill_path = "speclip-skills-main/short-drama-video/drama-explainer/SKILL.md"

    if not os.path.exists(video_path):
        logger.error(f"找不到视频文件: {video_path}")
        sys.exit(1)

    # 1. 提取音频并调用 ASR
    if not os.path.exists(subtitle_path):
        logger.info("未找到字幕文件，开始提取音频并进行 ASR 识别...")
        audio_path = "temp_audio_extract.wav"
        try:
            subprocess.run(["ffmpeg", "-i", video_path, "-q:a", "0", "-map", "a", audio_path, "-y"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            api_key = config.app.get("text_ali_api_key") or config.app.get("text_dashscope_api_key")
            if not api_key:
                logger.error("未配置阿里百炼 API Key，无法进行 ASR。请在配置中填写。")
                sys.exit(1)
                
            subtitle_path = create_with_fun_asr(local_file=audio_path, api_key=api_key, subtitle_file=subtitle_path)
            logger.info(f"字幕生成完成: {subtitle_path}")
        except Exception as e:
            logger.error(f"提取音频/语音识别发生异常: {e}")
            sys.exit(1)
        finally:
            if os.path.exists(audio_path):
                try:
                    os.remove(audio_path)
                except Exception:
                    pass

    # 2. 读取字幕并进行剧情分析 (Plot Analysis)
    logger.info("开始进行初步剧情分析...")
    subtitle_content = read_subtitle_text(subtitle_path)
    
    # 优先获取用户配置的文案/大模型提供商参数
    api_key = config.app.get("text_openai_api_key") or config.app.get("text_gemini_api_key")
    model_name = config.app.get("text_openai_model_name") or config.app.get("text_gemini_model_name") or "Qwen/Qwen2.5-7B-Instruct"
    provider = config.app.get("text_llm_provider", "openai")

    analyzer = SubtitleAnalyzer(
        api_key=api_key,
        model=model_name,
        provider=provider
    )
    
    try:
        plot_result = analyzer.analyze_subtitle(subtitle_content)
        plot_analysis = json.dumps(plot_result, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"剧情大模型分析失败，回退至基础解析: {e}")
        plot_analysis = f"剧情解析异常，参考原始字幕: {subtitle_content[:200]}"

    # 3. 使用 Speclip 黄金编导模式生成分镜脚本
    logger.info("开始加载 Speclip 编导技能并生成智能分镜脚本...")
    if not os.path.exists(skill_path):
        # 兼容处理未找到 SKILL 模板目录的情况
        os.makedirs(os.path.dirname(skill_path), exist_ok=True)
        with open(skill_path, "w", encoding="utf-8") as fw:
            fw.write("# Speclip Short Video Explanation Skill Template\n")

    adapter = SpeclipAdapterPrompt(skill_path)
    prompt_content = adapter.render({
        "drama_name": os.path.basename(video_path),
        "plot_analysis": plot_analysis,
        "subtitle_content": subtitle_content
    })
    
    logger.info("正在调度智能编导大模型生成分镜 storyboard JSON 结构...")
    try:
        response = await UnifiedLLMService.generate_text(
            prompt=prompt_content, 
            temperature=0.7,
            provider=provider
        )
    except Exception as e:
        logger.error(f"调用编导大模型失败: {e}")
        sys.exit(1)
    
    # 解析大模型返回的 JSON
    try:
        cleaned = response.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
            
        storyboard = json.loads(cleaned.strip())
        
        output_file = args.output or "storyboard_compiled.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(storyboard, f, ensure_ascii=False, indent=2)
        logger.success(f"🎉 智能分镜脚本生成并导出成功！保存至: {output_file}")
        
    except json.JSONDecodeError:
        logger.error("大模型返回的数据不是有效的 JSON 结构。原样打印模型输出:")
        print(response)
        sys.exit(1)


async def run_trends(args):
    """技能三：实时拉取全网近1-3天最热飙升视频并利用大模型进行文案分析"""
    register_all_providers()
    trends = TrendAnalyzerService.fetch_bilibili_hot_trends(limit=args.limit)
    if not trends:
        logger.error("未获取到飙升趋势视频列表。")
        sys.exit(1)
        
    print(f"\n🔥 [NarratoAI 趋势探针] 已为您捕获全网近 1-3 天最热/飙升的 {len(trends)} 个爆款视频：")
    for idx, v in enumerate(trends):
        print(f"[{idx + 1}] 《{v['title']}》 | 播放量: {v['view_count']} | 点赞量: {v['like_count']} | 创作者: {v['owner']}")
        
    target_idx = args.analyze_index - 1
    if 0 <= target_idx < len(trends):
        target_video = trends[target_idx]
        provider = config.app.get("text_llm_provider", "openai")
        
        result = await TrendAnalyzerService.analyze_hot_trend_script(target_video, provider=provider)
        if result.get("success"):
            output_file = args.output or f"trend_analysis_{target_video['bvid']}.md"
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(result["analysis"])
            logger.success(f"🎉 爆款视频基因拆解与翻拍剧本生成成功！已保存至: {output_file}")
            print(f"\n--- 爆款拆解报告预览 ---")
            lines = result["analysis"].split("\n")
            for line in lines[:20]:
                print(line)
            print("...\n")
        else:
            logger.error(f"大模型分析失败: {result.get('error')}")
            sys.exit(1)


def run_compile(args):
    """技能二：读取分镜 JSON 脚本，全自动合成配音、对齐字幕，并导出生成剪映草稿"""
    register_all_providers()
    video_path = args.video
    storyboard_path = args.storyboard
    output_draft_name = args.draft_name or "NarratoAI_Automated_Draft"
    
    if not os.path.exists(video_path):
        logger.error(f"找不到原视频文件: {video_path}")
        sys.exit(1)
        
    if not os.path.exists(storyboard_path):
        logger.error(f"找不到分镜 JSON 脚本: {storyboard_path}")
        sys.exit(1)

    # 1. 确保本地剪映草稿文件夹存在
    local_draft_path = os.path.abspath(config.ui.get("jianying_draft_path") or "storage/jianying_drafts")
    os.makedirs(local_draft_path, exist_ok=True)
    config.ui["jianying_draft_path"] = local_draft_path
    
    # 2. 组装合成参数
    edge_rate = float(config.ui.get("edge_rate", 1.0))
    edge_pitch = float(config.ui.get("edge_pitch", 0))
    pitch_val = 1.0
    if edge_pitch != 0:
        pitch_val = 1.0 + edge_pitch / 100.0

    params = VideoClipParams(
        video_clip_json_path=storyboard_path,
        video_origin_path=video_path,
        video_aspect=args.aspect,
        voice_name=args.voice,
        voice_rate=edge_rate,
        voice_pitch=pitch_val,
        tts_engine="edge_tts",
        subtitle_enabled=True,
        font_name="simhei.ttf",
        n_threads=args.threads,
        tts_volume=1.0,
        original_volume=1.0,
        bgm_volume=0.2
    )
    params.draft_name = output_draft_name
    
    logger.info(f"🚀 开始全自动合成与编译流程...")
    logger.info(f" - 原视频: {video_path}")
    logger.info(f" - 分镜文件: {storyboard_path}")
    logger.info(f" - 配音音色: {args.voice}")
    logger.info(f" - 草稿保存目录: {local_draft_path}")

    try:
        result = start_export_jianying_draft("cli_task_" + str(os.getpid()), params)
        logger.success(f"🎉 剪映专业版草稿完美导出成功！")
        logger.info(f"👉 草稿文件夹路径: {result.get('draft_path', '')}")
        logger.info(f"👉 音频轨道路径: {result.get('audio_path', '')}")
    except Exception as e:
        logger.exception(f"编译与合成剪映草稿发生失败: {e}")
        sys.exit(1)


def run_skills_list(args):
    manifest_path = os.path.join(os.path.dirname(__file__), "speclip-skills-main", "skills_manifest.json")
    if not os.path.exists(manifest_path):
        logger.error(f"找不到技能清单文件: {manifest_path}")
        return
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    skills = data.get("skills", [])
    print(f"\n==================== NarratoAI 核心 Speclip 技能清单 (共 {len(skills)} 个) ====================")
    for idx, s in enumerate(skills, 1):
        print(f"[{idx}] {s.get('name')} (ID: {s.get('id')})")
        print(f"    分类: {s.get('category')}")
        print(f"    说明: {s.get('description')}")
        print(f"    路径: speclip-skills-main/{s.get('path')}\n")
    print("==========================================================================================")


def main():
    setup_logger()
    
    parser = argparse.ArgumentParser(
        description="NarratoAI 智能音视频编导与剪切命令行套件 (Skills Interface)",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest="skill", required=True, help="选择要调用的核心技能")
    
    # 子命令 1: analyze
    parser_analyze = subparsers.add_parser("analyze", help="技能一：对视频进行 ASR 识别与大模型分镜剧本生成")
    parser_analyze.add_argument("--video", required=True, help="原视频 MP4 路径")
    parser_analyze.add_argument("--srt", help="字幕 SRT 路径（可选，不填则自动运行 ASR 提取）")
    parser_analyze.add_argument("--output", default="storyboard_compiled.json", help="导出的分镜 JSON 路径（默认: storyboard_compiled.json）")
    
    # 子命令 2: compile
    parser_compile = subparsers.add_parser("compile", help="技能二：根据分镜 JSON 脚本，合成配音并一键编译出剪映草稿")
    parser_compile.add_argument("--video", required=True, help="原视频 MP4 路径")
    parser_compile.add_argument("--storyboard", required=True, help="分镜 JSON 脚本路径")
    parser_compile.add_argument("--draft-name", help="生成的剪映草稿名称")
    parser_compile.add_argument("--voice", default="zh-CN-XiaoxiaoNeural-Female", help="Edge TTS 渲染音色名称")
    parser_compile.add_argument("--aspect", default="9:16", choices=["9:16", "16:9", "1:1"], help="视频画面比例 (默认: 9:16)")
    parser_compile.add_argument("--threads", type=int, default=4, help="FFmpeg 渲染并发线程数 (默认: 4)")
    
    # 子命令 3: trends
    parser_trends = subparsers.add_parser("trends", help="技能三：实时拉取全网近1-3天最热/飙升视频，自动拉取文案并进行大模型爆款基因分析")
    parser_trends.add_argument("--limit", type=int, default=10, help="拉取热门视频的上限数量 (默认: 10)")
    parser_trends.add_argument("--analyze-index", type=int, default=1, help="指定分析第几个热门视频的文案 (默认: 1，即分析第一名)")
    parser_trends.add_argument("--output", help="分析报告 MD 文件的保存路径")
    
    # 子命令 4: skills
    parser_skills = subparsers.add_parser("skills", help="技能四：查看与管理 Speclip 所有可用的视频与编导技能清单")
    
    args = parser.parse_args()
    
    if args.skill == "analyze":
        asyncio.run(run_analyze(args))
    elif args.skill == "compile":
        run_compile(args)
    elif args.skill == "trends":
        asyncio.run(run_trends(args))
    elif args.skill == "skills":
        run_skills_list(args)

if __name__ == "__main__":
    main()
