#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json
import httpx
from loguru import logger
from app.config import config
from app.services.llm.unified_service import UnifiedLLMService

class TrendAnalyzerService:
    """短视频与短剧趋势分析服务"""

    @staticmethod
    def fetch_bilibili_hot_trends(limit: int = 10) -> list:
        """
        利用 Bilibili 公开的 popular API 实时拉取近1-3天最热或上升最快的短视频/短剧榜单
        无需 API Key，极其稳定高效。
        """
        url = "https://api.bilibili.com/x/web-interface/popular"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        try:
            logger.info("正在拉取 Bilibili 全网最新热门飙升视频列表...")
            with httpx.Client(follow_redirects=True, timeout=10.0) as client:
                response = client.get(url, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 0:
                        video_list = data.get("data", {}).get("list", [])
                        trends = []
                        for v in video_list[:limit]:
                            trends.append({
                                "bvid": v.get("bvid"),
                                "title": v.get("title"),
                                "description": v.get("desc"),
                                "pic": v.get("pic"),
                                "owner": v.get("owner", {}).get("name"),
                                "view_count": v.get("stat", {}).get("view"),
                                "like_count": v.get("stat", {}).get("like"),
                                "short_link": f"https://www.bilibili.com/video/{v.get('bvid')}"
                            })
                        logger.success(f"成功拉取 {len(trends)} 条热门飙升视频数据！")
                        return trends
                logger.error(f"拉取热门列表失败，HTTP 状态码: {response.status_code}")
                return []
        except Exception as e:
            logger.exception(f"拉取全网趋势发生异常: {e}")
            return []

    @staticmethod
    async def analyze_hot_trend_script(video_info: dict, provider: str = "openai") -> dict:
        """
        利用大模型对爆款视频的文案、标题和描述进行深度的“爆款基因与黄金前三秒 (Hook)”分析
        """
        title = video_info.get("title", "")
        desc = video_info.get("description", "")
        owner = video_info.get("owner", "")
        views = video_info.get("view_count", 0)
        likes = video_info.get("like_count", 0)

        prompt = f"""
你是一位短视频与剧本分析大师。请对以下近期（1-3天内）在平台上急剧上升的爆款热门短视频进行深度的“爆款基因与文案结构”拆解。

【爆款视频元数据】
- 标题: {title}
- 创作者: {owner}
- 播放量: {views} | 点赞量: {likes}
- 视频文案与描述: {desc}

请以极其精美、清晰的 Markdown 结构，输出以下分析维度：
1. 🌟【爆款痛点与受众】分析它为什么能在 1-3 天内实现全网飙升，切中了受众的什么核心心理痛点？
2. 🪝【黄金前三秒 (Hook) 拆解】它的标题和开头设计了怎样的黄金 Hook？是如何吸引用户的注意力停留的？
3. 📝【文案核心话术与节奏】分析其描述/文案的核心套路，并提炼出可用于 NarratoAI 重新创作的“编剧公式模板”。
4. 🚀【NarratoAI 翻拍建议】如果我们要在 NarratoAI 中一键翻拍此内容，我们该如何修改它的题材、音色、文案？请给出一个全新的剧本创意骨架。

请只返回 Markdown 格式的专业分析报告。
"""
        logger.info(f"正在调用大模型进行热门短视频《{title}》的基因拆解与文案分析...")
        try:
            analysis_text = await UnifiedLLMService.generate_text(
                prompt=prompt,
                temperature=0.7,
                provider=provider
            )
            return {
                "success": True,
                "video_title": title,
                "author": owner,
                "analysis": analysis_text
            }
        except Exception as e:
            logger.error(f"分析爆款视频文案失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
