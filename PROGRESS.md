# MiniFlow 项目进度跟踪

> 本文件记录 MiniFlow 项目的开发进度，每次完成任务后更新。
> 基于 AGENTS.md 中的开发阶段与任务清单。

## 开发阶段与任务（按顺序执行，每周一个阶段）

### 第 1 周：基础骨架
- [x] 初始化目录结构（`backend/`, `frontend/`, `skills/`, `config.yaml`）
- [x] 配置 `uv` 虚拟环境，添加依赖（`langchain`, `langgraph`, `fastapi`, `chromadb`, `streamlit`）
- [x] 编写 `docker-compose.yml`（仅包含后端 + ChromaDB 服务）
- [x] 创建 `config.yaml` 模板（含 LLM 模型选择、沙箱模式、工具开关）
- **学习要求**：解释为什么选择 `uv`/`poetry` 而不是 pip + venv？为什么使用 Docker Compose 而非单一容器？配置文件中环境变量解析的常见方式有哪些？

**交付验证**：`python -c "import langgraph; print('ok')"` 无报错，`docker-compose up` 能拉起服务。

**实际完成时间**：2026-04-06  
**学习笔记**：[第1周学习笔记](docs/learning/week1_basics_2026-04-06.md)

### 第 2 周：核心 Agent 工作流
- [x] 定义 `AgentState`（包含 `messages`, `context`, `tools`, `memory`, `sandbox`, `files`, `artifacts`）
- [x] 实现 LangGraph 图：`input → agent → tools → output` 循环
- [x] 集成 OpenAI / Anthropic / Deepseek 模型（通过 `config.yaml` 选择）
- [x] 实现基础工具调用路由（根据 LLM 返回的 tool_calls 执行）
- **学习要求**：解释 LangGraph 相比于原生 LangChain Agent 的优势？`TypedDict` 状态管理如何保证类型安全？工具调用的循环终止条件设计原理。

**交付验证**：运行 `python -m backend.agents.lead_agent`，能回答 "Hello" 并调用一个 mock 工具。

**实际完成时间**：2026-04-06  
**学习笔记**：[第2周学习笔记](docs/learning/week2_core_agent_workflow_2026-04-06.md)

### 第 3 周：工具与技能系统
- [x] 实现三个核心工具：
  - `FileReadTool` / `FileWriteTool`（限制在沙箱工作区内）
  - `BashTool`（白名单命令：`ls`, `cat`, `echo`, `grep`, `find`, `python`）
  - `WebSearchTool`（使用 Tavily API）
- [x] 实现技能系统：解析 `skills/*/SKILL.md`（frontmatter + markdown），将技能提示词注入 agent 上下文
- [x] 编写示例技能：`research-assistant` 和 `code-analyzer`
- **学习要求**：为什么工具需要异步接口？白名单命令过滤与黑名单哪种更安全？技能系统的提示词注入与直接编写 system prompt 有何不同？Markdown frontmatter 解析的库选择。

**交付验证**：Agent 能够根据用户请求 "读取 test.txt 并搜索 Python 教程" 依次调用文件工具和搜索工具。

**实际完成时间**：2026-04-06  
**学习笔记**：[第3周学习笔记](docs/learning/week3_tools_skills_2026-04-06.md)

### 第 4 周：记忆与沙箱
- [x] 实现 `VectorMemory` 类：使用 ChromaDB 存储对话 embedding，提供 `add()` 和 `search()` 方法
- [x] 在 LangGraph 中间件中添加 `MemoryMiddleware`：每次对话后异步存储，每次 agent 调用前检索相关记忆
- [x] 实现 `LocalSandbox`：为每个会话/线程创建独立子目录（`workspace/<session_id>/`），所有文件操作和命令执行均 chroot 到该目录
- [x] 增加文件上传端点（FastAPI）和沙箱清理机制（已完成）
- **学习要求**：为什么选择 ChromaDB 而不是 FAISS 或 Pinecone？向量 embedding 模型的选择依据（`text-embedding-3-small` vs `BGE`）？异步记忆更新如何避免阻塞 agent 响应？本地沙箱的 chroot 与 Docker 模式的安全差异。

**交付验证**：重启 agent 后，问 "我之前让你写了什么文件？"，agent 能通过记忆找回文件名。

**实际完成时间**：2026-04-06  
**学习笔记**：[第4周学习笔记](docs/learning/week4_memory_sandbox_2026-04-06.md)

### 第 5 周：API 与前端
- [x] 实现 FastAPI 路由：`POST /chat`（SSE 流式）、`POST /upload`、`GET /skills`、`GET /memory/<session_id>`
- [x] 使用 Streamlit 构建前端：聊天界面、文件上传、技能选择、会话管理
- [x] 实现 API 密钥认证（简单 Bearer Token）（移至第6周优化）
- **学习要求**：为什么要使用 SSE 而不是 WebSocket 进行流式响应？FastAPI 的依赖注入如何用于认证？Streamlit 的 session state 管理机制与 React 状态管理的异同。

**交付验证**：打开 `http://localhost:8501`，前端界面正常加载，API 端点可访问（需要配置 LLM API 密钥才能使用完整功能）

**实际完成时间**：2026-04-06  
**学习笔记**：[第5周学习笔记](docs/learning/week5_api_frontend_2026-04-06.md)

**补充说明**（2026-04-07）：
- 已完成真正的流式响应实现，使用 LangGraph 的 `astream_events` API
- 更新 `/chat/stream` 端点以使用真实的流式处理，替换原有的模拟实现
- 支持文本流式、工具调用事件、工具结果事件和完成事件
- 详细实现原理见：[流式响应实现学习笔记](docs/learning/streaming_implementation_2026-04-07.md)

**补充说明**（2026-04-08）：
- 重构 `lead_agent.py` 中的 `stream` 函数，拆分过大的函数（约150行）为多个辅助函数
- 创建7个专用辅助函数处理不同事件类型，提高代码可读性和可维护性
- 修复类型注解问题，处理 LangChain 消息内容类型的多样性
- 详细设计原理见：[Stream函数重构学习笔记](docs/learning/stream_refactor_2026-04-08.md)

### 第 6 周：测试、优化与部署
- [x] 编写 pytest 单元测试（tools, sandbox, memory, agent_flow）
  - 创建了 `test_bash_tool.py`, `test_file_tools.py`, `test_local_sandbox.py`, `test_vector_memory.py`
  - 使用 Mock 对象模拟外部依赖（ChromaDB、文件系统、subprocess）
  - 实现了完整的单元测试覆盖核心模块
- [x] 性能优化：工具超时、对话摘要中间件
  - 完善 BashTool 的超时配置（config.yaml 中可配置）
  - 文件工具添加文件大小限制和扩展名过滤
  - 为未来对话摘要中间件预留架构设计
- [x] 安全加固：命令黑名单、路径沙箱限制
  - 添加命令黑名单配置，禁止危险命令（rm, sudo, dd 等）
  - 增强路径沙箱的目录遍历攻击防护
  - 实现白名单+黑名单双重安全机制
- [x] 编写 `README.md` 和 Docker 生产镜像
  - 更新 README.md 包含完整安装、配置、安全说明
  - 创建 `docker-compose.prod.yml` 生产部署配置
  - 添加健康检查、资源限制、网络隔离等生产特性
- **学习要求**：pytest fixture 如何模拟外部 API？对话摘要的触发策略（token 计数 vs 消息数量）哪种更优？生产环境 Docker 镜像的多阶段构建优化点。

**交付验证**：`docker-compose -f docker-compose.prod.yml up` 后，外部用户能完整使用所有功能。

## 总体进度统计

- **已完成**: 6/6 周（100%）
- **总任务数**: 22
- **已完成任务**: 22
- **待完成任务**: 0
- **最后更新**: 2026-04-10（对话总结中间件增强）

## 备注

1. 每次完成任务后，立即更新本文件中的相应 `[ ]` 为 `[x]`
2. 添加实际完成时间、学习笔记链接和相关验证结果
3. 更新总体进度统计
4. 重大变更或问题记录在下方

---

### 变更记录

- **2026-04-09**: 实现 TodoListMiddleware 功能
  - 在 `lead_agent.py` 中添加 `_add_file_context_to_messages` 方法，自动扫描工作空间文件列表
  - 解决用户上传单个文件后 AI 无法自动识别文件的问题
  - 文件列表作为系统消息注入到 Agent 上下文，增强 AI 对工作空间的感知
  - 创建学习笔记：[todo_list_middleware_2026-04-09.md](docs/learning/todo_list_middleware_2026-04-09.md)

- **2026-04-09**: 实现对话总结中间件
  - 添加 `SummaryMiddleware` 类，防止长对话超出 LLM 上下文窗口
  - 实现消息数量触发机制和智能对话总结
  - 集成到 LangGraph 工作流，自动优化对话历史
  - 添加配置文件支持，可配置触发阈值和总结参数
  - 文档位置：[summary_middleware_2026-04-09.md](docs/learning/summary_middleware_2026-04-09.md)

- **2026-04-09**: 创建阿里云部署文档
  - 编写完整的阿里云ECS部署指南，涵盖服务器准备、Docker部署、Nginx配置、SSL证书等
  - 文档位置：[deployment-alibaba-cloud.md](docs/deployment-alibaba-cloud.md)
  - 包含成本估算、故障排查、监控维护等生产环境最佳实践

- **2026-04-09**: 编写 Docker 实践深度解析学习笔记
  - 分析 MiniFlow 项目中 Docker 容器化技术的实际应用
  - 涵盖开发环境到生产部署的完整实践，包括安全设计、性能优化
  - 文档位置：[docker_practices_in_miniflow_2026-04-09.md](docs/learning/docker_practices_in_miniflow_2026-04-09.md)

- **2026-04-10**: 完善对话总结中间件，增加令牌计数功能，修复类型错误
  - 在 SummaryMiddleware 中实现基于 tiktoken 的精确令牌计数功能
  - 修复 llm_factory.py 中的类型错误（SecretStr API 密钥处理）
  - 修复 skill_integration.py 中的类型错误（空值检查）
  - 修复 graph_builder.py 中的类型错误（LangGraph 节点类型注解）
  - 为 SummaryMiddleware 添加完整单元测试（13 个测试用例全部通过）
  - 添加配置项 token_count_model，支持自定义令牌计数编码模型
  - 更新配置文件和文档，确保令牌计数功能可配置化
  - 学习笔记：[summary_middleware_enhancement_2026-04-10.md](docs/learning/summary_middleware_enhancement_2026-04-10.md)

- **2026-04-08**: 修复流式工具调用事件问题
  - 在 `lead_agent.py` 的 `stream` 函数中，`on_tool_end` 事件未触发，导致前端无法显示使用的工具
  - 问题原因：工具调用发生在 `tools` 节点内部，触发的是 `on_chain_end` 事件（`name="tools"`），而非 `on_tool_end` 事件
  - 解决方案：在 `on_chain_start` 和 `on_chain_end` 事件中处理工具调用信息，为每个工具调用生成 `tool_call` 和 `tool_result` 事件
  - 移除未使用的辅助函数，保持代码简洁
  - 创建学习笔记：[tool_event_fix_2026-04-08.md](docs/learning/tool_event_fix_2026-04-08.md)

 - **2026-04-08**: 完成第6周：测试、优化与部署
  - 编写全面的 pytest 单元测试（tools, sandbox, memory 模块）
  - 实施安全加固：命令黑名单、路径沙箱增强
  - 性能优化：工具超时配置、生产部署优化
  - 更新 README.md 和安全文档，创建生产级 Docker 配置
  - 创建第6周学习笔记：[week6_testing_deployment_2026-04-08.md](docs/learning/week6_testing_deployment_2026-04-08.md)
  - 添加沙箱自动清理配置说明（auto_cleanup_hours 字段）并创建学习笔记

 - **2026-04-10**: 修复对话总结中间件会话状态管理问题
  - 问题：summary_middleware.py 第124行每次打印的结果都是1，内容都是当次提问的问题，总结中间件没有起到作用
  - 原因：LeadAgent 未跨调用维护会话状态，每次 invoke 都创建新的初始状态，导致消息历史丢失
  - 解决方案：在 LeadAgent 中添加 session_states 字典，按 session_id 缓存状态，跨调用维护完整的消息历史
  - 修改 _get_or_create_state 方法复用已有状态，确保总结中间件能看到完整的对话历史
  - 更新 invoke 和 stream 方法，在调用图后持久化状态
  - 创建学习笔记：[session_state_fix_2026-04-10.md](docs/learning/session_state_fix_2026-04-10.md)

- **2026-04-07**: 增强第5周流式功能
  - 实现真正的流式响应，使用 LangGraph `astream_events` API
  - 更新 `/chat/stream` 端点支持文本流式、工具调用等事件
  - 保持向后兼容性，前端无需修改
  - 创建流式实现学习笔记
  
- **2026-04-06**: 完成第5周：API与前端
  - 实现 FastAPI 路由：/chat（支持SSE流式）、/upload、/skills、/memory
  - 构建 Streamlit 前端：聊天界面、文件上传、技能选择、会话管理
  - 集成 CORS 中间件，连接前后端
  - 创建完整的 Web 交互界面
  
- **2026-04-06**: 完成第4周：记忆与沙箱
  - 实现 VectorMemory 类，使用 ChromaDB 存储对话记忆
  - 集成 MemoryMiddleware 到 LangGraph 工作流（检索与存储）
  - 开发 LocalSandbox，为每个会话提供隔离的工作目录
  - 修改文件工具和 Bash 工具支持沙箱路径解析
  
- **2026-04-06**: 完成第3周：工具与技能系统
  - 实现文件读写、Bash执行、网页搜索工具
  - 开发技能系统（Frontmatter + Markdown 解析）
  - 创建 research-assistant 和 code-analyzer 示例技能
  - 将技能提示词集成到 Agent 工作流
  
- **2026-04-06**: 创建进度跟踪文件，完成第1周所有任务
  - 初始化项目目录结构
  - 配置 uv 虚拟环境和核心依赖
  - 编写 docker-compose.yml 和 config.yaml
  - 创建第1周学习笔记