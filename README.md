# MiniFlow - 简化版 Super Agent Harness

一个基于 LangGraph 的 AI Agent 系统，支持工具调用、多轮对话、长期记忆和安全沙箱执行环境。

## ✨ 特性

- **LangGraph 工作流**：基于状态的 Agent 编排，支持多轮工具调用
- **流式响应**：实时文本流式输出和工具调用事件
- **安全沙箱**：本地文件隔离和命令白名单机制
- **工具系统**：文件操作、Bash 执行、网页搜索等核心工具
- **向量记忆**：使用 ChromaDB 实现对话长期记忆
- **技能系统**：Markdown 格式的技能定义和动态加载
- **Web 界面**：Streamlit 前端 + FastAPI 后端
- **配置驱动**：YAML 配置文件支持多环境部署

## 🚀 快速开始

### 环境要求

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) - Python 包管理器（推荐）
- Docker & Docker Compose（用于完整部署）
- OpenAI API Key (或其他支持的 LLM 提供商)

### 0. 安装 uv（如未安装）

```bash
# Linux/macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 或使用 pip（不推荐）
pip install uv
```

### 1. 克隆项目

```bash
git clone <your-repo-url>
cd MiniFlow
```

### 3. 配置环境变量

复制 `.env.example` 文件为 `.env` 并填入您的 API 密钥：

```bash
# Linux/macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

然后在 `.env` 文件中设置必要的 API 密钥：

```bash
# DeepSeek API 密钥（默认使用 DeepSeek）
DEEPSEEK_API_KEY=your_deepseek_api_key_here

# Tavily 搜索 API 密钥（可选，用于网页搜索）
TAVILY_API_KEY=your_tavily_api_key_here

# 其他可选配置
# OPENAI_API_KEY=your_openai_api_key_here
# ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

或者直接在终端设置环境变量：

```bash
# Linux/macOS
export DEEPSEEK_API_KEY="your-deepseek-api-key"
export TAVILY_API_KEY="your-tavily-api-key"  # 可选，用于网页搜索

# Windows PowerShell
$env:DEEPSEEK_API_KEY="your-deepseek-api-key"
$env:TAVILY_API_KEY="your-tavily-api-key"
```

### 4. 本地开发模式（推荐）

使用 `uv` 进行依赖管理和运行：

```bash
# 1. 安装依赖（已自动创建虚拟环境）
# 依赖已在 pyproject.toml 中定义，uv 会自动安装
uv sync

# 2. 设置环境变量（Windows PowerShell）
#   设置 OpenAI API 密钥（如使用 OpenAI）
$env:OPENAI_API_KEY="your-openai-api-key"
#   设置 DeepSeek API 密钥（如使用 DeepSeek）
$env:DEEPSEEK_API_KEY="your-deepseek-api-key"
#   设置 Tavily API 密钥（用于网页搜索，可选）
$env:TAVILY_API_KEY="your-tavily-api-key"

# 3. 启动后端 API 服务（第一个终端）
uv run python -m backend.app.main
# 后端将在 http://localhost:8000 启动
# 访问 http://localhost:8000/docs 查看 API 文档

# 4. 启动前端界面（第二个终端）
cd frontend
uv run streamlit run app.py --server.port=8501 --server.address=0.0.0.0
# 前端将在 http://localhost:8501 启动

# 或者使用虚拟环境中的 streamlit（推荐）
# .venv\Scripts\streamlit run frontend/app.py --server.port=8501
```

**注意**: 确保在启动前端之前后端服务已运行。

### 5. Docker 完整部署

使用 Docker Compose 启动所有服务（后端 + ChromaDB + 前端）：

```bash
# 1. 设置环境变量
# Linux/macOS
export OPENAI_API_KEY="your-openai-api-key"
export DEEPSEEK_API_KEY="your-deepseek-api-key"
export TAVILY_API_KEY="your-tavily-api-key"

# Windows PowerShell
$env:OPENAI_API_KEY="your-openai-api-key"
$env:DEEPSEEK_API_KEY="your-deepseek-api-key"
$env:TAVILY_API_KEY="your-tavily-api-key"

# 2. 构建并启动服务
docker compose up --build

# 或以后台模式运行
docker compose up -d

# 查看日志
docker compose logs -f

# 停止服务
docker compose down
```

服务启动后：
- **后端 API**: `http://localhost:8001` (容器内端口 8000)
- **ChromaDB**: `http://localhost:8000` (向量数据库)
- **前端界面**: `http://localhost:8501` (Streamlit 前端)

**注意**: Docker 部署中后端 API 端口为 8001，前端配置的 API 地址需要相应调整。

## 📁 项目结构

```
MiniFlow/
├── backend/                    # 后端服务
│   └── app/                   # 应用层
│       └── main.py           # FastAPI 入口点
├── frontend/                  # 前端界面（待实现）
├── skills/                    # 技能定义文件
├── docs/                      # 文档
│   └── learning/             # 学习笔记
├── config.yaml               # 主配置文件
├── docker-compose.yml        # Docker 编排
├── Dockerfile                # 后端 Dockerfile
├── pyproject.toml           # Python 项目配置
└── uv.lock                  # 依赖锁定文件
```

## ⚙️ 配置说明

### 主要配置选项（config.yaml）

```yaml
# LLM 配置
llm:
  provider: "openai"          # openai, anthropic, deepseek
  model: "gpt-4o-mini"
  api_key: "${OPENAI_API_KEY}" # 从环境变量读取

# 沙箱配置
sandbox:
  mode: "local"               # local, docker, disabled
  workspace_root: "./workspace"

# 工具配置
tools:
  enabled: ["file_read", "file_write", "bash", "web_search"]

# 记忆配置  
memory:
  enabled: true
  provider: "chromadb"
```

详细配置说明见 [config.yaml](config.yaml)。

## 🔧 开发指南

### 安装开发环境

```bash
# 使用 uv 安装依赖（已自动完成）
uv sync

# 激活虚拟环境（uv 自动管理）
# uv 会在运行命令时自动使用虚拟环境
```

### 运行测试

```bash
# 运行基础测试（待实现）
uv run pytest tests/

# 代码格式检查
uv run ruff check .
uv run ruff format .
```

### 🚨 故障排除

#### 1. 前端无法访问 (http://localhost:8501)
**可能原因及解决方案：**

- **Streamlit 未正确启动**
  ```bash
  # 检查 streamlit 进程
  tasklist | findstr streamlit
  
  # 如果存在，结束进程
  taskkill /F /IM streamlit.exe
  
  # 重新启动前端（在项目根目录）
  .venv\Scripts\streamlit run frontend/app.py --server.port=8501 --server.address=0.0.0.0
  ```

- **端口被占用**
  ```bash
  # 检查端口占用
  netstat -ano | findstr :8501
  
  # 如果被其他进程占用，更换端口
  .venv\Scripts\streamlit run frontend/app.py --server.port=8502
  ```

- **后端未运行**
  ```bash
  # 检查后端是否运行（端口 8000）
  netstat -ano | findstr :8000
  
  # 启动后端
  uv run python -m backend.app.main
  ```

- **API 连接失败**
  - 确保前端配置的 API 地址与后端一致
  - 检查 `frontend/app.py` 中的 `API_BASE_URL`
  - 确保 CORS 配置正确

#### 2. 工具调用失败
- 检查 LLM API 密钥是否正确设置
- 验证沙箱工作目录权限
- 查看后端日志中的错误信息

#### 3. 记忆系统问题
- 确保 ChromaDB 可访问（Docker 部署时）
- 检查 `./chroma_db` 目录权限
- 验证 embedding 模型配置

### 项目状态

当前进度：**第 5 周完成，第 6 周进行中** ✅
- [x] 项目基础骨架搭建（第1周）
- [x] 核心 Agent 工作流（第2周）
- [x] 工具与技能系统（第3周）
- [x] 记忆与沙箱系统（第4周）
- [x] API 与前端界面（第5周）
- [ ] 测试、优化与部署（第6周）

## 📚 学习资源

- [第1周学习笔记](docs/learning/week1_basics_2026-04-06.md) - 项目基础搭建和配置决策
- [第2周学习笔记](docs/learning/week2_core_agent_workflow_2026-04-06.md) - LangGraph 工作流和工具调用实现
- [AGENTS.md](AGENTS.md) - 项目完整开发计划
- [mini-flow.md](mini-flow.md) - 详细架构设计文档
- [deer-flow.md](deer-flow.md) - 参考实现设计

## 🔗 相关技术

- [LangGraph](https://langchain-ai.github.io/langgraph/) - Agent 工作流编排
- [ChromaDB](https://docs.trychroma.com/) - 向量数据库
- [FastAPI](https://fastapi.tiangolo.com/) - Web 框架
- [Streamlit](https://streamlit.io/) - 数据应用框架
- [uv](https://docs.astral.sh/uv/) - Python 包管理器

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！