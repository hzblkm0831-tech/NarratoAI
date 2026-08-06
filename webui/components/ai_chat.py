import streamlit as st
import time
import json
import re
from loguru import logger
from app.services.llm import unified_service
from app.config import config

def render_ai_chat_panel(tr):
    """渲染智能编导助手的聊天界面"""
    st.markdown("---")
    st.subheader("💬 智能 AI 编导助手 (Speclip Assistant)")
    st.caption("通过自然语言对话来生成、微调剧本和视频剪辑参数！")

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = [
            {"role": "assistant", "content": "您好！我是您的智能编导助手。您可以让我帮您：\n1. **生成分镜**：例如“帮我把原视频提取前3秒作为悬疑开局”\n2. **调整参数**：例如“把配音换成可爱的女声，语速变快”\n3. **修改台词**：例如“把第2段的解说词改得更燃一点”"}
        ]

    # 显示聊天历史
    chat_container = st.container(height=650)
    with chat_container:
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    # 聊天输入框
    if prompt := st.chat_input("输入您的编导要求，例如：'帮我把语速调快一点'"):
        # 将用户消息加入状态并立即显示
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"):
                st.markdown(prompt)

            # 显示AI处理中状态
            with st.chat_message("assistant"):
                message_placeholder = st.empty()
                message_placeholder.markdown("正在思考和执行... ⏳")
                
                try:
                    # 1. 解析当前状态上下文
                    current_voice = config.ui.get('edge_voice_name', 'zh-CN-XiaoxiaoNeural-Female')
                    current_rate = config.ui.get('edge_rate', 1.0)
                    script_data = st.session_state.get('video_clip_json', [])
                    
                    # 构建系统Prompt
                    sys_prompt = f"""
你是一个专业的短剧编导和智能剪辑助手。你的任务是根据用户的指令，协助修改当前的视频项目状态或生成分镜脚本。
当前状态参数：
- 配音角色 (voice_name)：{current_voice} (可用：zh-CN-XiaoxiaoNeural-Female, zh-CN-YunzeNeural-Male)
- 语速 (voice_rate)：{current_rate}
- 当前分镜片段数：{len(script_data)}段
- 当前分镜JSON数据: {json.dumps(script_data, ensure_ascii=False)}

回复用户的话。如果用户要求修改脚本或语速等设置，请在回复的最后加上一个 JSON 代码块，里面包含需要更新的指令，例如：
```json
{{
  "voice_rate": 1.5,
  "voice_name": "zh-CN-YunzeNeural-Male",
  "script_data": [...] 
}}
```
如果不需要更新，可以不带 JSON 块。注意，`script_data` 是完全替换当前的剪辑结构。
"""
                    
                    # 组装完整的对话历史发给LLM
                    history_str = ""
                    for msg in st.session_state.chat_messages[-5:-1]:  # 排除当前刚添加的user prompt
                        role_name = "用户" if msg["role"] == "user" else "助手"
                        history_str += f"{role_name}: {msg['content']}\n"
                    
                    full_prompt = f"""
以下是对话历史：
{history_str}
用户的最新指令是：{prompt}
请结合当前的状态参数进行回答或修改建议。
"""
                    
                    # 调用大模型生成回复
                    from app.services.llm.migration_adapter import _run_async_safely
                    from app.services.llm.unified_service import UnifiedLLMService
                    
                    chat_provider = config.app.get("chat_llm_provider", "openai")
                    chat_model_name = config.app.get("chat_openai_model_name", "Qwen/Qwen2.5-7B-Instruct")
                    chat_api_key = config.app.get("chat_openai_api_key", "")
                    chat_base_url = config.app.get("chat_openai_base_url", "https://api.siliconflow.cn/v1")
                    
                    response_text = _run_async_safely(
                        UnifiedLLMService.generate_text,
                        prompt=full_prompt,
                        system_prompt=sys_prompt,
                        provider=chat_provider,
                        model=chat_model_name,
                        api_key=chat_api_key,
                        base_url=chat_base_url,
                        temperature=0.7
                    )
                    
                    # 解析JSON指令
                    json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
                    has_changes = False
                    if json_match:
                        try:
                            commands = json.loads(json_match.group(1))
                            if "voice_rate" in commands:
                                config.ui["edge_rate"] = float(commands["voice_rate"])
                                st.session_state['voice_rate'] = float(commands["voice_rate"])
                                has_changes = True
                            if "voice_name" in commands:
                                config.ui["edge_voice_name"] = commands["voice_name"]
                                st.session_state['voice_name'] = commands["voice_name"]
                                has_changes = True
                            if "script_data" in commands:
                                st.session_state['video_clip_json'] = commands["script_data"]
                                has_changes = True
                            
                            # 移除回复中的 JSON 块，保持界面清爽
                            response_text = re.sub(r'```json\s*(.*?)\s*```', '', response_text, flags=re.DOTALL).strip()
                            config.save_config()
                        except Exception as e:
                            logger.error(f"解析 JSON 指令失败: {e}")

                    message_placeholder.markdown(response_text)
                    st.session_state.chat_messages.append({"role": "assistant", "content": response_text})
                    
                    # 如果有实质修改，触发重绘
                    if has_changes:
                        time.sleep(0.5)
                        st.rerun()
                        
                except Exception as e:
                    logger.error(f"AI Chat 处理出错: {e}")
                    error_msg = f"抱歉，处理您的请求时遇到了问题：{str(e)}"
                    message_placeholder.markdown(error_msg)
                    st.session_state.chat_messages.append({"role": "assistant", "content": error_msg})
