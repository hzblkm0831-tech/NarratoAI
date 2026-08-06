import os
from loguru import logger
from app.config import config
from app.models.schema import VideoClipParams
from app.services.jianying_task import start_export_jianying_draft
from app.services.llm.providers import register_all_providers

def main():
    register_all_providers()
    
    # 任务 ID
    task_id = "task_test_4118"
    
    # 设置本地测试的剪映草稿输出目录，避免因未配置抛出错误
    local_draft_path = os.path.abspath("storage/jianying_drafts")
    os.makedirs(local_draft_path, exist_ok=True)
    config.ui["jianying_draft_path"] = local_draft_path
    logger.info(f"配置本地剪映草稿输出路径: {local_draft_path}")
    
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
    
    # 动态为 Pydantic 增加草稿名称属性
    params.draft_name = "Speclip_MVP_Test_Draft"
    
    # 检查输入文件是否存在
    if not os.path.exists(params.video_origin_path):
        logger.error(f"找不到原视频文件: {params.video_origin_path}")
        return
        
    if not os.path.exists(params.video_clip_json_path):
        logger.error(f"找不到分镜 JSON 脚本: {params.video_clip_json_path}")
        return
        
    logger.info("## 开始测试 Phase 4 (同步执行): 导出到剪映草稿 (Jianying Draft Export) ##")
    try:
        # 直接调用剪映草稿导出逻辑
        result = start_export_jianying_draft(task_id, params)
        logger.success(f"Phase 4 剪映草稿导出测试成功！生成结果: {result}")
        
        # 验证输出文件
        draft_dir = result.get("draft_path", "")
        if draft_dir and os.path.exists(draft_dir):
            logger.info(f"验证生成的草稿文件夹内容:")
            for item in os.listdir(draft_dir):
                logger.info(f" - {item}")
        else:
            logger.error("未找到生成的草稿文件夹！")
    except Exception as e:
        logger.exception(f"Phase 4 剪映草稿导出测试失败: {e}")

if __name__ == "__main__":
    main()
