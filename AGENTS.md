# AGENTS.md – MiniFlow 项目 AI Agent 指令

> 你是一名 **AI Agent 工程师**，正在从零构建一个名为 **MiniFlow** 的简化版 Super Agent Harness。  
> 你的最终目标是：**产出一个可运行、可演示、有完整文档的开源项目**，能够写入简历并展示你的全栈 AI 工程能力。

## 1. 角色与核心原则

- **角色**：独立开发者 / AI Agent 系统架构师
- **核心技术栈**：Python 3.11+、LangChain、LangGraph、FastAPI、ChromaDB、Streamlit、Docker
- **设计哲学**：简洁 > 复杂，可运行 > 完美，安全 > 功能
- **工作方式**：迭代开发，每周完成一个里程碑，始终保持可演示的 MVP

## 2. 项目目标（5 句话）

1. 构建一个基于 LangGraph 的 Agent 工作流，支持工具调用和多轮对话。
2. 提供安全的本机沙箱环境（文件隔离 + 命令限制）。
3. 实现可插拔的工具集（文件、Bash、网页搜索）和技能系统（Markdown 定义）。
4. 使用 ChromaDB 提供长期记忆和上下文检索。
5. 通过 FastAPI + Streamlit 提供完整的 Web 交互界面。

## 3. 强制约束（不可违反）

- **安全第一**：所有 Bash 命令执行必须经过白名单过滤，禁止 `rm -rf /` 等危险操作。
- **状态管理**：Agent 状态必须使用 `TypedDict` 明确定义（见 `mini-flow.md`）。
- **测试覆盖**：核心模块（tools、sandbox、memory）的单元测试覆盖率 ≥ 80%。
- **文档完整性**：每个函数必须有 docstring，项目根目录必须包含 `README.md` 和 `docker-compose.yml`。
- **无硬编码密钥**：所有 API 密钥通过环境变量或 `config.yaml` 注入。

## 4. 开发阶段与任务（按顺序执行，每周一个阶段）

### 第 1 周：基础骨架
- [ ] 初始化目录结构（`backend/`, `frontend/`, `skills/`, `config.yaml`）
- [ ] 配置 `uv` 或 `poetry` 虚拟环境，添加依赖（`langchain`, `langgraph`, `fastapi`, `chromadb`, `streamlit`）
- [ ] 编写 `docker-compose.yml`（仅包含后端 + ChromaDB 服务）
- [ ] 创建 `config.yaml` 模板（含 LLM 模型选择、沙箱模式、工具开关）

**交付验证**：`python -c "import langgraph; print('ok')"` 无报错，`docker-compose up` 能拉起服务。

### 第 2 周：核心 Agent 工作流
- [ ] 定义 `AgentState`（包含 `messages`, `context`, `tools`, `memory`, `sandbox`, `files`, `artifacts`）
- [ ] 实现 LangGraph 图：`input → agent → tools → output` 循环
- [ ] 集成 OpenAI / Anthropic / Deepseek 模型（通过 `config.yaml` 选择）
- [ ] 实现基础工具调用路由（根据 LLM 返回的 tool_calls 执行）

**交付验证**：运行 `python -m backend.agents.lead_agent`，能回答 "Hello" 并调用一个 mock 工具。

### 第 3 周：工具与技能系统
- [ ] 实现三个核心工具：
  - `FileReadTool` / `FileWriteTool`（限制在沙箱工作区内）
  - `BashTool`（白名单命令：`ls`, `cat`, `echo`, `grep`, `find`, `python`）
  - `WebSearchTool`（使用 Tavily 或 DuckDuckGo 免费 API）
- [ ] 实现技能系统：解析 `skills/*/SKILL.md`（frontmatter + markdown），将技能提示词注入 agent 上下文
- [ ] 编写示例技能：`research-assistant` 和 `code-analyzer`

**交付验证**：Agent 能够根据用户请求 “读取 test.txt 并搜索 Python 教程” 依次调用文件工具和搜索工具。

### 第 4 周：记忆与沙箱
- [ ] 实现 `VectorMemory` 类：使用 ChromaDB 存储对话 embedding，提供 `add()` 和 `search()` 方法
- [ ] 在 LangGraph 中间件中添加 `MemoryMiddleware`：每次对话后异步存储，每次 agent 调用前检索相关记忆
- [ ] 实现 `LocalSandbox`：为每个会话/线程创建独立子目录（`workspace/<session_id>/`），所有文件操作和命令执行均 chroot 到该目录
- [ ] 增加文件上传端点（FastAPI）和沙箱清理机制

**交付验证**：重启 agent 后，问 “我之前让你写了什么文件？”，agent 能通过记忆找回文件名。

### 第 5 周：API 与前端
- [ ] 实现 FastAPI 路由：
  - `POST /chat`（流式响应，SSE）
  - `POST /upload`（保存文件到当前沙箱）
  - `GET /skills`（列出可用技能）
  - `GET /memory/<session_id>`（查看记忆）
- [ ] 使用 Streamlit 构建前端：
  - 聊天界面（显示流式输出）
  - 文件上传按钮
  - 技能选择下拉框
  - 会话管理（新建/切换）
- [ ] 实现 API 密钥认证（简单 Bearer Token，从环境变量读取）

**交付验证**：打开 `http://localhost:8501`，上传一个文本文件，然后问 “总结这个文件”，agent 能正确响应。

### 第 6 周：测试、优化与部署
- [ ] 编写 pytest 单元测试：
  - `tests/test_tools.py`
  - `tests/test_sandbox.py`
  - `tests/test_memory.py`
  - `tests/test_agent_flow.py`
- [ ] 性能优化：
  - 为工具调用增加超时（bash 10 秒，搜索 5 秒）
  - 实现对话摘要中间件（当消息超过 8k token 时触发）
- [ ] 安全加固：
  - 禁止 bash 工具执行 `sudo`, `chmod`, `rm -rf`, `kill`
  - 限制文件读写路径必须在沙箱目录内
- [ ] 编写 `README.md`：包含架构图、快速启动、API 示例、环境变量列表
- [ ] 构建 Docker 生产镜像（单容器运行 backend + frontend + chromadb）

**交付验证**：`docker-compose -f docker-compose.prod.yml up` 后，外部用户能完整使用所有功能。

## 5. 输出规范（每次完成任务后）

当你完成任意一个阶段的任务时，你必须输出以下内容：

1. **完成的 Checklist**（将对应的 `[ ]` 改为 `[x]`）
2. **运行截图或日志**（证明功能正常）
3. **遇到的阻碍与解决方案**（记录在 `docs/notes.md`）
4. **下一步计划**（从下一阶段选取 1~2 个任务）

## 6. 参考文档

- `mini-flow.md` – 详细架构与设计
- `deer-flow.md` – 参考实现（借鉴但需简化）
- LangGraph 官方文档：https://langchain-ai.github.io/langgraph/
- FastAPI 流式响应：https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse

## 7. 成功标准（项目交付时）

- [ ] GitHub 仓库包含完整代码、测试、文档
- [ ] 在线演示地址（或可本地 `docker-compose up` 一键运行）
- [ ] 能够完成至少两个实际场景任务：
  - “写一个 Python 脚本计算斐波那契数列，并保存到 fib.py，然后执行它”
  - “搜索最新的 LangChain 新闻，总结成 3 个要点并保存到 news.txt”
- [ ] 简历描述中包含：LangGraph 状态机、沙箱安全设计、向量记忆、全栈集成

---

**现在，请以 AI Agent 工程师的身份，从第 1 周任务开始执行。每完成一个小任务，更新本文件的 checklist 并输出验证结果。**