#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
NarratoAI MCP Server
基于 Model Context Protocol (MCP) 标准，向支持 MCP 的客户端（如 Claude Desktop, Cursor, Antigravity）
暴露 NarratoAI 核心视频编导、渲染技能接口。
"""

import os
import sys
import json
import subprocess
from mcp.server.fastmcp import FastMCP
from loguru import logger

# 配置 FastMCP 服务
mcp = FastMCP("NarratoAI")

def run_cli_command(*args) -> str:
    """内部通用函数：调用本目录下的 narrato_cli.py 命令行网关"""
    cli_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "narrato_cli.py")
    cmd = [sys.executable, cli_path] + list(args)
    
    logger.info(f"🚀 MCP 触发执行: {' '.join(cmd)}")
    
    try:
        # 使用 subprocess 调用，保证环境隔离和稳定的输出抓取
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True
        )
        return f"✅ 任务执行成功:\n{result.stdout}"
    except subprocess.CalledProcessError as e:
        error_msg = f"❌ 任务执行失败 (Exit Code: {e.returncode}):\n{e.stderr or e.stdout}"
        logger.error(error_msg)
        return error_msg
    except Exception as e:
        error_msg = f"❌ 发生不可预知的系统错误:\n{str(e)}"
        logger.exception(error_msg)
        return error_msg

@mcp.tool()
def analyze_drama_video(video_path: str, output_json: str = "storyboard_compiled.json") -> str:
    """
    Skill 1: 分析原视频，提取音频并进行 ASR 识别，最后生成编导分镜 JSON 脚本。
    
    Args:
        video_path: 原视频文件的绝对路径或相对路径 (例如: merged_video_4118.mp4)
        output_json: 生成的编导分镜 JSON 脚本保存路径 (默认: storyboard_compiled.json)
    """
    logger.info(f"MCP 接收工具调用: analyze_drama_video(video_path={video_path})")
    return run_cli_command("analyze", "--video", video_path, "--output", output_json)

@mcp.tool()
def compile_jianying_draft(video_path: str, storyboard_path: str, draft_name: str, voice: str = "zh-CN-XiaoxiaoNeural-Female") -> str:
    """
    Skill 2: 根据编导大模型生成的分镜脚本，全自动合成配音、对齐字幕，并一键编译生成剪映专业版多轨草稿。
    
    Args:
        video_path: 原视频文件的路径
        storyboard_path: 已经分析生成好的分镜 JSON 脚本路径
        draft_name: 希望创建的剪映草稿工程名称 (在系统剪映列表中显示的名字)
        voice: 合成使用的音色名称 (默认: zh-CN-XiaoxiaoNeural-Female)
    """
    logger.info(f"MCP 接收工具调用: compile_jianying_draft(draft_name={draft_name})")
    return run_cli_command("compile", "--video", video_path, "--storyboard", storyboard_path, "--draft-name", draft_name, "--voice", voice)

@mcp.tool()
def fetch_and_analyze_hot_trends(limit: int = 10, analyze_index: int = 1, output_md: str = "trend_analysis_report.md") -> str:
    """
    Skill 3: 实时拉取全网近1-3天最热/飙升短视频，自动提取其文案、标题和描述，并利用大模型深度分析其爆款基因和文案结构。
    
    Args:
        limit: 拉取热门视频的上限数量 (默认: 10)
        analyze_index: 指定分析第几个热门视频的文案 (默认: 1，即分析第一名)
        output_md: 分析报告 Markdown 文件的保存路径 (默认: trend_analysis_report.md)
    """
    logger.info(f"MCP 接收工具调用: fetch_and_analyze_hot_trends(limit={limit}, analyze_index={analyze_index})")
    return run_cli_command("trends", "--limit", str(limit), "--analyze-index", str(analyze_index), "--output", output_md)

def main():
    """入口函数：启动 MCP STDIO 服务器"""
    logger.info("NarratoAI MCP Server 正在通过 STDIO 启动...")
    # FastMCP 默认会接管 stdin/stdout，因此我们需要确保常规日志不干扰 stdout，日志应该写入 stderr 或文件
    logger.remove()
    logger.add(sys.stderr, format="<blue>MCP LOG</blue> | {message}", level="INFO")
    
    # 启动服务
    mcp.run()

if __name__ == "__main__":
    main()
