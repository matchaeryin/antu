# 按图索骥

把论文里的 Materials and Methods，变成实验台上能照着做的复现清单。

上传论文 PDF 或粘贴实验方法，自动抽取材料、步骤、参数和原文依据，并标出文献没有写清楚、复现前必须自己确认的地方。清单可以发送到 AI 眼镜，做实验时 hands-free 逐步打勾；没有眼镜也可以在网页端完成整个流程。

> TRAE AI 全国大学生创造力大赛 · AI 硬件赛道参赛作品

## 解决什么问题

研究生复现文献实验时，Methods 往往写得简略：试剂浓度、孵育时间、离心转速有一处没写清，实验就可能白做。组会上说「按文献做的」，细节却对不上。

按图索骥不做论文摘要，而是输出「可执行清单」：每条步骤都有原文依据和置信度，缺失项单独列出，让复现失败时能判断是文献问题还是操作问题。

## 功能

**网页端**

- 上传论文 PDF 或粘贴 Methods 文本
- 自动抽取：标题、摘要、材料清单、8–20 条操作步骤、注意事项
- 每条步骤标注置信度：原文明确 / 需推理 / 文献未说明
- 单独列出「复现前必须确认」的缺失项
- 标题和步骤在线编辑，自动保存
- 逐项打勾记录进度，实时进度条
- 生成 6 位配对码，把清单发送到眼镜端

**眼镜端**

- 自动同步网页端最近的复现任务，无需手动输入
- 逐步显示当前步骤：大字动作 + 时长 / 温度 / 转速 + 风险提示
- 触摸板点击标记完成并进入下一步，进度实时回传
- 中途重开从第一个未完成步骤继续

## 目录结构

```
server/    FastAPI 服务端（SQLite + pypdf + hy3）
web/       单文件网页端（原生 HTML / CSS / JS）
glasses/   Rokid Glasses 端 Android App（Kotlin + Compose）
```

## 技术栈

| 部分 | 技术 |
|---|---|
| 服务端 | FastAPI、SQLite、pypdf、requests |
| 抽取 | hy3（OpenAI 兼容接口，关闭 thinking 保证长文本稳定输出） |
| 网页端 | 单文件 HTML + 原生 JS |
| 眼镜端 | Kotlin 2.0、Jetpack Compose、Android 12（API 31） |
| 构建 | GitHub Actions 自动编译 APK |

## 快速开始

### 服务端

```bash
cd server
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

配置环境变量（也可以写进 `server/.env`）：

```bash
export LLM_BASE_URL=https://your-llm-endpoint/v1
export LLM_API_KEY=你的密钥
export LLM_MODEL=hy3
# hy3 是 reasoning 模型，输出额度要留够，否则正文会被推理过程挤掉
export LLM_MAX_TOKENS=8192
```

启动：

```bash
venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8102
```

服务端会同时托管 `web/` 目录，浏览器打开服务端地址即可使用。

### 眼镜端

默认服务端地址是 `http://127.0.0.1:8081`，构建自己的 APK 时覆盖：

```bash
cd glasses
gradle assembleDebug -PserverBaseUrl=http://你的服务器:8081
```

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/repro` | 上传 PDF（`file`）或粘贴文本（`text`），生成复现清单 |
| GET | `/api/repro` | 任务列表 |
| GET | `/api/repro/{id}` | 任务详情（清单 + 进度） |
| PATCH | `/api/repro/{id}` | 修改标题或清单 |
| POST | `/api/repro/{id}/pair` | 生成 6 位配对码 |
| GET | `/api/device/active` | 眼镜端拉取最近配对任务 |
| POST | `/api/repro/{id}/progress` | 回传步骤完成状态 |
| DELETE | `/api/repro/{id}` | 删除任务 |

## 部署

```bash
bash server/deploy.sh
```

脚本会同步代码、创建虚拟环境、注册 systemd 服务（默认监听 `127.0.0.1:8102`），之后用 nginx 把对外端口反代到该地址。

## 已知限制

- PDF 仅支持可提取文字的版本，扫描件需要先 OCR 或直接粘贴 Methods 文本
- 章节定位依赖 `Materials and Methods` 等标题，写法差异很大的论文会退回全文解析
- 眼镜端与网页端通过「最近配对任务」同步，适合单任务演示场景

## 说明

本项目为赛事期间从 0 到 1 完成的作品，代码中的服务器地址、密钥均已移除，运行前请填入自己的配置。
