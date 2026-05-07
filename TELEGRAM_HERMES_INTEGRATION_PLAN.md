# Telegram / Hermes 接入方案：trade-journal RAG API

## 1. 当前状态

当前已经完成一个本地可运行的 trade-journal RAG API。

核心能力：

- 使用 DeepSeek API 作为 LLM。
- 使用 LangChain 作为 RAG / 工具编排层。
- 使用 Chroma 作为本地向量库。
- 使用 HuggingFace 本地 embedding 模型建立项目索引。
- 使用 FastAPI 暴露 HTTP 接口。
- 使用本地 CLI 脚本模拟 Telegram / Hermes 调用。

当前项目对象：

- PROJECT_NAME=trade-journal
- PROJECT_ROOT=/home/yiast/Trading-Journal-Website/trade-journal

当前 API 地址：

- http://127.0.0.1:8100

当前稳定启动命令：

- ./start_tj_rag_api.sh

当前总验收命令：

- python 24_smoke_check.py

验收通过标志：

- ALL SMOKE CHECKS PASSED

## 2. 当前文件清单

关键文件：

- api.py
- project_rag_guarded.py
- storage_audit.py
- 20_check_api_contract.py
- 23_call_api_text.py
- 24_smoke_check.py
- 26_telegram_command_router.py
- start_tj_rag_api.sh
- TELEGRAM_HERMES_INTEGRATION_PLAN.md

关键目录：

- chroma_trade_journal/

## 3. 已稳定 API 契约

### 3.1 GET /health

用途：

- 检查 API 是否在线。

关键返回字段：

- ok
- service

### 3.2 POST /ask-brief

用途：

- 给程序解析使用，返回 JSON。

关键返回字段：

- ok
- type
- project
- question
- answer
- sources
- source_count
- usage_metadata

### 3.3 GET /storage-audit/brief

用途：

- 给程序解析使用，返回 JSON。

关键返回字段：

- ok
- type
- project_name
- project_root
- verdicts
- flags
- evidence_row_count
- evidence_sources
- api_route_files
- dependency_scan
- summary
- usage_metadata

### 3.4 POST /ask-text

用途：

- 给 Telegram / Hermes 直接转发。

预期文本包含：

- 【RAG 问答｜trade-journal】
- 问题：
- 回答：
- 来源：
- Token：

### 3.5 GET /storage-audit/text

用途：

- 给 Telegram / Hermes 直接转发。

预期文本包含：

- 【存储审计｜trade-journal】
- localStorage：存在直接证据
- IndexedDB：当前扫描范围内未发现直接证据
- 后端 API / 网络请求：当前扫描范围内未发现直接证据
- Token：

## 4. 当前命令路由协议

本地命令路由脚本：

- python 26_telegram_command_router.py "<message>"

当前支持命令：

- /tj help
- /tj health
- /tj ask <问题>
- /tj storage-audit

### 4.1 /tj help

用途：

- 显示命令帮助。

### 4.2 /tj health

用途：

- 检查 RAG API 是否在线。

### 4.3 /tj ask <问题>

用途：

- 对 trade-journal 项目进行 RAG 问答。

### 4.4 /tj storage-audit

用途：

- 审计 trade-journal 项目的数据存储方式。

## 5. 安全边界

当前阶段：只读分析助手。

允许自动执行：

- 读取项目源码
- 读取 Chroma 索引
- 调用 DeepSeek API
- 返回 RAG 分析结果
- 返回存储审计结果
- 返回健康检查结果

禁止自动执行：

- 修改代码
- 删除文件
- 删除数据库
- 修改 .env
- git pull
- git push
- systemctl restart
- docker compose down
- 重启生产服务
- 连接交易所下单
- 读取或输出 API Key
- 读取或输出 Telegram Bot Token
- 读取或输出交易所密钥

需要人工确认后才可执行的未来动作：

- 重新建立索引
- 修改 RAG prompt
- 修改 API 代码
- 接入真实 Telegram Bot
- 接入 Hermes
- 部署到 systemd
- 暴露到公网

## 6. 接入 Telegram 的推荐顺序

### 阶段 1：本地模拟

状态：已完成。

验收命令：

- python 24_smoke_check.py

验收标准：

- ALL SMOKE CHECKS PASSED

### 阶段 2：Telegram Bot 只读接入

目标：

- Telegram 收到 /tj 命令后，调用 26_telegram_command_router.py 或对应 HTTP API。

允许命令：

- /tj help
- /tj health
- /tj ask <问题>
- /tj storage-audit

禁止命令：

- /tj exec
- /tj shell
- /tj restart
- /tj delete
- /tj trade
- /tj patch

验收标准：

- Telegram 可以返回 /tj help
- Telegram 可以返回 /tj health
- Telegram 可以返回 /tj ask 的纯文本答案
- Telegram 可以返回 /tj storage-audit 的纯文本审计结果
- Bot 不执行任何写操作

### 阶段 3：Hermes 只读接入

目标：

- Hermes 调用本地 RAG API，把它作为只读工具。

推荐方式：

- 优先调用 HTTP API。
- 不要让 Hermes 直接执行 shell。

允许 Hermes 调用：

- GET /health
- POST /ask-text
- GET /storage-audit/text

验收标准：

- Hermes 能获取 /health
- Hermes 能调用 /ask-text
- Hermes 能调用 /storage-audit/text
- Hermes 输出内容不泄露密钥
- Hermes 不执行写操作

## 7. 回滚方案

如果 API 出错：

- CTRL+C
- ./start_tj_rag_api.sh

如果索引损坏：

- python 04_index_project.py
- python 24_smoke_check.py

如果 API 契约失败：

- python 20_check_api_contract.py

如果 CLI 调用失败：

- python 23_call_api_text.py health
- python 23_call_api_text.py ask "这个交易日志网站是什么技术栈？"
- python 23_call_api_text.py storage-audit

如果 Telegram / Hermes 接入后异常：

1. 停止 Telegram / Hermes 接入进程。
2. 保留 RAG API。
3. 单独运行 python 24_smoke_check.py。
4. 如果 smoke check 通过，问题在 Telegram/Hermes 层。
5. 如果 smoke check 不通过，问题在 RAG API 层。

## 8. 当前最终验收标准

在真正接入 Telegram / Hermes 前，必须满足：

- ./start_tj_rag_api.sh 可以启动 API
- python 24_smoke_check.py 通过
- python 26_telegram_command_router.py "/tj health" 通过
- python 26_telegram_command_router.py "/tj ask 这个交易日志网站是什么技术栈？" 通过
- python 26_telegram_command_router.py "/tj storage-audit" 通过
- 不输出任何完整 API Key
- 不允许任何写操作命令

## 9. 下一步计划

下一步可以选择两个方向：

### 方向 A：接 Telegram Bot

适合目标：

- 用 Telegram 直接问 trade-journal 项目。

### 方向 B：先接 Hermes

适合目标：

- 让 Hermes 调用 RAG API，把它作为一个只读工具。

推荐顺序：

1. 先接 Telegram Bot 的只读命令。
2. 再接 Hermes。
3. 最后再考虑部署到 VPS 或 systemd。
