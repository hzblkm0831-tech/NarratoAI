import os
from loguru import logger
from app.config import config
from app.models.schema import VideoClipParams
from app.services.task import start_subclip_unified
from app.services.llm.providers import register_all_providers

def main():
    register_all_providers()
    
    # 任务 ID
    task_id = "task_test_4118"
    
    # 参数设置
    params = VideoClipParams(
        video_clip_json_path="storyboard_4118_speclip.json",
        video_origin_path="merged_video_4118.mp4",
        video_aspect="9:16",
        voice_name="zh-CN-XiaoyiNeural",  # 免费 Edge TTS 声音
        tts_engine="edge_tts",
        subtitle_enabled=True,
        font_name="simhei.ttf",
        n_threads=4,
        tts_volume=1.0,
        original_volume=1.0,
        bgm_volume=0.2
    )
    
    # 检查输入文件是否存在
    if not os.path.exists(params.video_origin_path):
        logger.error(f"找不到原视频文件: {params.video_origin_path}")
        return
        
    if not os.path.exists(params.video_clip_json_path):
        logger.error(f"找不到分镜 JSON 脚本: {params.video_clip_json_path}")
        return
        
    logger.info("## 开始测试 Phase 3 (同步执行): 渲染剪辑流水线对接 (Unified Subclip) ##")
    try:
        # 直接同步调用，避免 asyncio 事件循环冲突
        result = start_subclip_unified(task_id, params)
        logger.success(f"Phase 3 渲染流水线测试成功！生成结果: {result}")
    except Exception as e:
        logger.exception(f"Phase 3 渲染流水线测试失败: {e}")

if __name__ == "__main__":
    main()
