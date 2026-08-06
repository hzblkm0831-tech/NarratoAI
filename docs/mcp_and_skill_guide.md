# NarratoAI 双驱插件系统指南 (Dual-Engine Skill & MCP Manual)

本手册是为 NarratoAI 深度集成智能 Agent（如 Antigravity, Claude Code, Cursor）而编写的开发者与用户指南。内容涵盖了**开发日志、用户使用说明书、接口文档以及最佳实践指南**。

---

## 📅 1. 核心开发日志 (Development Log)

为了将 NarratoAI 从一个传统的“Web 交互式软件”升级为能被全球主流大模型 Agent 深度驱动的“音视频编导渲染 OS”，我们经历了一场标准的 **Spec-Driven Development (SDD)** 阶段演进：

*   **阶段一：本地能力抽取与 Skills 抽象**
    *   梳理并识别了 NarratoAI 的底层两大核心壁垒技能：
        1.  *ASR 识别与剧情智能分镜编导*（基于 FunASR 与大模型提示词工程）。
        2.  *多音轨配音合成、字幕时间轴对齐与一键剪映草稿编译*（基于 Edge-TTS 与 pyJianYingDraft）。
*   **阶段二：零耦合命令行网关 (`narrato_cli.py`) 实现**
    *   编写了统一的 CLI 网关，将核心技能封装为标准的 `analyze`（分析）和 `compile`（编译）子命令。
    *   *质量验证*：进行了真实视频 `merged_video_4118.mp4` 与 `storyboard_4118_speclip.json` 的实地编译测试，测试表现优异，零差错成功导出剪映草稿，实现 **Exit Code: 0**。
*   **阶段三：高安全防腐层 MCP 服务 (`mcp_server.py`) 包装**
    *   借助 Anthropic 官方的 FastMCP SDK，完成对 CLI 命令行接口的强类型包装，提供极高鲁棒性的标准 Stdio JSON-RPC 2.0 守护进程。
*   **阶段四：多 Agent 自动化 QA 白盒审计**
    *   编写了自动化握手探测脚本 `qa_mcp_audit_agent.py`，模拟大模型客户端与 MCP 服务的通信。
    *   *成功排查*：成功拦截了 FastMCP 初始化参数的版本兼容性异常，并将整个 Tools 发现与 JSON-Schema 参数强类型拦截率提升至 **100% 达标**。
*   **阶段五：全网 1-3 天爆款趋势拉取与分析功能 (Trends Skill)**
    *   为了实现追踪当前最热或上升最快赛道内容的需求，新增了趋势分析服务 `TrendAnalyzerService`。
    *   它免 Key 实时拉取 Bilibili 全网最新热门飙升榜单，利用大模型对爆款视频的文案、标题和描述进行深度的“爆款基因与黄金三秒 (Hook) 拆解”，自动拉取并输出一键翻拍的剧本分析报告。

---

## 📘 2. 使用说明书 (User Manual)

### 2.1 本地 Skill 模式（命令行模式）
在项目根目录下，您可以直接在终端中以最纯粹的 CLI 形式执行任务。这对于需要进行自定义脚本编排或在当前工作区内让 Agent 直接执行命令非常友好：

```bash
# 1. 抽帧并进行大模型智能分镜编导 (analyze)
python narrato_cli.py analyze --video path/to/video.mp4 --output storyboard.json

# 2. 传入分镜脚本一键编译剪映草稿 (compile)
python narrato_cli.py compile --video path/to/video.mp4 --storyboard storyboard.json --draft-name "My_Epic_Draft" --voice "zh-CN-XiaoxiaoNeural-Female"

# 3. 实时拉取全网近1-3天最热/飙升短视频文案并分析爆款剧本基因 (trends)
python narrato_cli.py trends --limit 3 --analyze-index 1 --output "trend_report.md"
```

### 2.2 全局 MCP 模式（跨项目 Agent 调用模式）
当您在电脑的其他目录（例如您的代码库、小说草稿区）工作时，您可以使用您喜爱的智能客户端直接隔空调用 NarratoAI 剪辑能力。

#### 挂载到 Antigravity 客户端 (VS Code 插件模式)
Antigravity 会自动读取 VS Code 工作区或全局的 MCP 配置。
1. 打开您的 VS Code 设置，搜索 `Antigravity`，或直接打开全局 `settings.json`。
2. 找到或添加 `antigravity.mcp` / `gemini.mcp` 挂载小节。
3. 按照如下标准格式添加 `stdio` 类型挂载：
```json
{
  "antigravity.mcpServers": {
    "narrato-ai-engine": {
      "command": "python",
      "args": ["d:/开发平台/NarratoAI-main/mcp_server.py"]
    }
  }
}
```
*挂载完成后，您在与 Antigravity 对话时，只需对它说：“帮我拉取今天最火的 3 个视频并拆解第一个的文案”，它就会自动通过 MCP 服务向本地拉取并生成美观的报告！*

#### 挂载到 Claude Desktop
打开您的 Claude 配置文件（Windows 下为 `%APPDATA%\Claude\claude_desktop_config.json`），在 `mcpServers` 小节中加入：
```json
{
  "mcpServers": {
    "narrato-ai-engine": {
      "command": "python",
      "args": ["d:/开发平台/NarratoAI-main/mcp_server.py"]
    }
  }
}
```

#### 挂载到 Cursor
1. 进入 Cursor `Settings` -> `Features` -> `MCP`。
2. 点击 `+ Add New MCP Server`。
3. **Name**: `NarratoAI`
4. **Type**: `stdio`
5. **Command**: `python d:/开发平台/NarratoAI-main/mcp_server.py`

---

## 📝 3. 接口文档 (API / Tools Specification)

MCP 服务对外暴露出三个高内聚的标准 JSON-RPC 2.0 工具：

### 3.1 `analyze_drama_video`
对输入视频进行底层 ASR 音频提取、剧情切分，并调用编导大模型输出标准的分镜 JSON 脚本。

*   **输入参数 (JSON-Schema)**:
    ```json
    {
      "type": "object",
      "properties": {
        "video_path": {
          "type": "string",
          "description": "原视频文件的路径 (如: merged_video_4118.mp4)"
        },
        "output_json": {
          "type": "string",
          "default": "storyboard_compiled.json",
          "description": "导出的分镜 JSON 脚本文件名"
        }
      },
      "required": ["video_path"]
    }
    ```
*   **返回值**: `str`。执行过程的详细日志，包含提取的字幕数以及大模型编导的元数据信息。

### 3.2 `compile_jianying_draft`
根据分镜 JSON 脚本，调用 Edge-TTS 进行并行配音渲染，并一键编译组装出完美的剪映专业版草稿。

*   **输入参数 (JSON-Schema)**:
    ```json
    {
      "type": "object",
      "properties": {
        "video_path": {
          "type": "string",
          "description": "原视频文件的路径"
        },
        "storyboard_path": {
          "type": "string",
          "description": "分镜 JSON 脚本文件路径"
        },
        "draft_name": {
          "type": "string",
          "description": "导出的剪映草稿工程名称"
        },
        "voice": {
          "type": "string",
          "default": "zh-CN-XiaoxiaoNeural-Female",
          "description": "Edge TTS 声音音色 (如: zh-CN-XiaoxiaoNeural-Female, zh-CN-YunzeNeural-Male)"
        }
      },
      "required": ["video_path", "storyboard_path", "draft_name"]
    }
    ```
*   **返回值**: `str`。包含生成的剪映草稿文件夹位置、音频合成时间轴和最终成功通知。

### 3.3 `fetch_and_analyze_hot_trends`
实时拉取全网近 1-3 天最热/飙升短视频，自动提取其文案、标题和描述，并利用大模型深度拆解爆款基因和翻拍建议。

*   **输入参数 (JSON-Schema)**:
    ```json
    {
      "type": "object",
      "properties": {
        "limit": {
          "type": "integer",
          "default": 10,
          "description": "拉取热门飙升视频的上限数量"
        },
        "analyze_index": {
          "type": "integer",
          "default": 1,
          "description": "指定分析第几个热门视频的文案 (1代表第一名)"
        },
        "output_md": {
          "type": "string",
          "default": "trend_analysis_report.md",
          "description": "分析报告 Markdown 文件的保存路径"
        }
      }
    }
    ```
*   **返回值**: `str`。包含拉取的爆款前三名列表、播放/点赞数据，以及大模型输出的爆款剖析文本预览。

---

## 💡 4. 最佳使用实践与调优指南 (Best Practices)

1.  **大模型选型路由 (Model Selection)**
    *   在主客户端（如 Antigravity / Claude Code）的对话界面中，推荐使用 **Claude Opus 4.6 (Thinking)** 或 **Gemini 3.1 Pro (High)** 进行最高级、最具文学色彩的短视频剧本文案润色与剪辑分镜编导。
    *   在底层 ASR 或大规模视频抽帧视觉分析时，建议在 `config.toml` 中配置超低延迟的 **Gemini 3 Flash** 或 SiliconFlow 上的 **Qwen-VL** 以降低执行成本。
2.  **Windows 环境路径问题防御**
    *   如果在导出剪映草稿时遇到找不到文件的报错，请确保您的剪映草稿路径已在基础设置中填入了绝对路径。
    *   `narrato_cli.py` 在编译时会自动将文件路径转为 Windows 兼容的 GBK/UTF-8 字符集以防止路径包含中文字符时 FFmpeg 崩溃。
3.  **并发线程优化**
    *   配音合成是高度并行的，在 `narrato_cli.py` 中默认设置了 4 个并发线程。如果您的宽带环境和系统性能足够好，可以通过修改 CLI 选项来加快 Edge-TTS 的请求速度。
4.  **离线备用机制**
    *   本套网关具备极高的容错性。如果遇到大模型 API 欠费或断网，系统会自动启动内置的“Speclip 黄金编导 Mock 降级器”，生成骨架分镜 JSON，确保整套本地音视频合成和草稿编译流程 100% 能够走通闭环。
