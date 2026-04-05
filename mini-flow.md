# 从零构建简易 Super Agent Harness 项目计划

## 项目概述

### 项目名称
**MiniFlow** - 一个简化版的 Super Agent Harness

### 项目目标
构建一个类似 DeerFlow 但更简洁的 AI Agent 系统，专注于核心功能，适合学习、演示和简历项目展示。

### 核心特性（简化版）
1. **基于 LangGraph 的 Agent 工作流** - 核心 agent 编排
2. **简化 Sandbox 执行环境** - 本地文件系统隔离
3. **基础工具集** - 文件操作、bash 执行、网页搜索
4. **技能系统** - Markdown 格式的技能定义
5. **记忆系统** - 基于向量数据库的对话记忆
6. **REST API 网关** - FastAPI 后端服务
7. **简单 Web 界面** - Streamlit 或简易 Next.js 前端

### 技术栈
- **后端**: Python + FastAPI + LangChain + LangGraph
- **前端**: Streamlit (简单) 或 Next.js + React (进阶)
- **向量数据库**: ChromaDB (轻量级)
- **配置管理**: Pydantic + YAML
- **部署**: Docker + Docker Compose

## 项目架构设计

### 整体架构
```
MiniFlow/
├── backend/                    # 后端服务
│   ├── app/                   # 应用层
│   │   ├── api/              # FastAPI 路由
│   │   ├── agents/           # Agent 实现
│   │   ├── tools/            # 工具定义
│   │   ├── skills/           # 技能系统
│   │   ├── memory/           # 记忆系统
│   │   └── sandbox/          # 沙箱环境
│   ├── config/               # 配置管理
│   └── models/               # 数据模型
├── frontend/                  # 前端界面
├── skills/                    # 技能定义文件
├── config.yaml               # 主配置文件
├── docker-compose.yml        # Docker 编排
└── README.md                 # 项目文档
```

### 组件关系
```
用户请求 → Web前端 → API网关 → LangGraph Agent → 工具/技能 → 响应
                                   ↓
                              记忆系统 ←→ 向量数据库
                                   ↓
                              沙箱环境 ←→ 文件系统
```

## 开发计划 (4-6周)

### 第1周：项目基础搭建

**目标**：建立项目骨架，配置开发环境

**任务**：
1. 初始化项目结构
2. 设置 Python 虚拟环境和依赖管理 (uv 或 poetry)
3. 创建基础配置文件 (config.yaml)
4. 设置 Docker 开发环境
5. 配置基础 CI/CD (GitHub Actions)

**交付物**：
- 完整的项目目录结构
- 可运行的开发环境
- 基础配置文件模板

### 第2周：核心 Agent 系统

**目标**：实现基于 LangGraph 的 Agent 工作流

**任务**：
1. 设计 Agent State 数据结构
2. 实现基础 Agent 节点：
   - 输入处理节点
   - LLM 调用节点
   - 工具选择节点
   - 输出生成节点
3. 集成 LangChain 模型调用
4. 实现简单的工具调用机制
5. 创建基础的工作流图

**交付物**：
- 可运行的 LangGraph Agent
- 支持简单的对话和工具调用
- 基础的工作流测试

### 第3周：工具与技能系统

**目标**：实现基础工具集和技能加载系统

**任务**：
1. 实现核心工具：
   - 文件读写工具
   - Bash 命令执行工具
   - 网页搜索工具 (使用 Tavily 或 SerpAPI)
   - 代码执行工具
2. 设计技能系统：
   - 技能 Markdown 格式定义
   - 技能加载和解析器
   - 技能上下文注入机制
3. 实现工具注册和发现机制
4. 创建示例技能 (研究助手、代码分析等)

**交付物**：
- 5-8 个核心工具
- 技能加载系统
- 2-3 个示例技能

### 第4周：记忆与沙箱系统

**目标**：实现记忆存储和安全的执行环境

**任务**：
1. 实现记忆系统：
   - 对话历史向量化存储
   - 记忆检索和注入
   - 长期记忆管理
2. 实现沙箱环境：
   - 本地文件系统隔离
   - 安全的代码执行环境
   - 资源限制和监控
3. 集成向量数据库 (ChromaDB)
4. 实现文件上传和处理功能

**交付物**：
- 基于 ChromaDB 的记忆系统
- 安全的本地沙箱环境
- 文件上传和存储功能

### 第5周：API 与前端

**目标**：构建 REST API 和用户界面

**任务**：
1. 实现 FastAPI 网关：
   - 对话端点
   - 文件上传端点
   - 技能管理端点
   - 记忆查询端点
2. 开发前端界面 (选择一种)：
   - **选项A (简单)**: Streamlit 单页应用
   - **选项B (进阶)**: Next.js + React 现代界面
3. 实现实时响应流式传输
4. 添加用户认证 (基础版)

**交付物**：
- 完整的 REST API 文档
- 可用的 Web 界面
- 流式响应支持

### 第6周：测试、优化与部署

**目标**：完善项目，准备演示和部署

**任务**：
1. 编写单元测试和集成测试
2. 性能优化：
   - 响应时间优化
   - Token 使用优化
   - 内存使用优化
3. 安全加固：
   - 输入验证和清理
   - 沙箱安全强化
   - API 认证加强
4. 部署配置：
   - Docker 生产镜像
   - 环境变量配置
   - 监控和日志
5. 创建演示用例和文档

**交付物**：
- 完整的测试套件
- 生产就绪的部署配置
- 项目演示和展示材料

## 技术细节设计

### 1. Agent 状态设计
```python
class AgentState(TypedDict):
    """Agent 状态数据结构"""
    messages: List[BaseMessage]  # 对话消息
    context: Dict[str, Any]      # 上下文信息
    tools: List[BaseTool]        # 可用工具
    memory: Dict[str, Any]       # 记忆数据
    sandbox: Optional[Sandbox]   # 沙箱实例
    files: List[str]             # 上传的文件
    artifacts: Dict[str, Any]    # 生成物
```

### 2. 技能系统设计
```markdown
# 技能格式 (skills/research/SKILL.md)

---
name: research_assistant
version: 1.0.0
description: 研究助手技能
requires: ["web_search", "file_write"]
---

# 研究助手

## 工作流程
1. 定义研究问题
2. 搜索相关资料
3. 分析信息
4. 生成研究报告

## 提示词模板
你是一个研究助手，帮助用户进行深度研究...
```

### 3. 工具接口设计
```python
class BaseTool:
    """工具基类"""
    name: str
    description: str
    
    async def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        """执行工具"""
        pass

class FileReadTool(BaseTool):
    """文件读取工具"""
    name = "file_read"
    description = "读取文件内容"
    
    async def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        path = input["path"]
        with open(path, "r") as f:
            return {"content": f.read()}
```

### 4. 沙箱设计
```python
class Sandbox:
    """沙箱执行环境"""
    
    def __init__(self, workspace_dir: str):
        self.workspace = workspace_dir
        self.isolated = True
    
    def execute_command(self, command: str) -> Dict[str, Any]:
        """执行命令（安全包装）"""
        # 实现安全限制：超时、资源限制、命令过滤
        pass
    
    def read_file(self, path: str) -> str:
        """读取沙箱内文件"""
        pass
    
    def write_file(self, path: str, content: str):
        """写入沙箱内文件"""
        pass
```

## 关键挑战与解决方案

### 挑战1：安全的代码执行
- **问题**：Agent 可能执行危险代码
- **解决方案**：
  - 使用 Docker 容器隔离
  - 实现命令白名单
  - 设置执行超时和资源限制
  - 日志记录所有执行操作

### 挑战2：上下文管理
- **问题**：长对话导致 token 超限
- **解决方案**：
  - 实现对话摘要
  - 关键信息提取到记忆
  - 分层上下文管理

### 挑战3：工具扩展性
- **问题**：如何方便地添加新工具
- **解决方案**：
  - 插件式工具注册
  - 动态工具发现
  - 工具配置化

### 挑战4：性能优化
- **问题**：Agent 响应慢
- **解决方案**：
  - 工具并行执行
  - 缓存频繁查询
  - 优化向量搜索

## 简历展示要点

### 技术亮点
1. **多组件集成**：LangChain、LangGraph、FastAPI、向量数据库
2. **安全设计**：沙箱隔离、输入验证、资源限制
3. **可扩展架构**：插件化工具、技能系统
4. **完整产品**：从后端到前端的全栈实现

### 项目成果展示
1. **GitHub 仓库**：完整的开源项目
2. **在线演示**：部署的演示环境
3. **技术文档**：架构设计文档、API 文档
4. **使用案例**：实际应用示例

### 量化成果
- 支持 X 种工具
- 响应时间 < Y 秒
- 处理 Z 个并发请求
- 集成 N 个 AI 模型提供商

## 学习资源

### 核心文档
- LangChain 文档: https://python.langchain.com/
- LangGraph 文档: https://langchain-ai.github.io/langgraph/
- FastAPI 文档: https://fastapi.tiangolo.com/
- ChromaDB 文档: https://docs.trychroma.com/

### 参考项目
- DeerFlow: https://github.com/bytedance/deer-flow
- LangChain Agent 示例
- AutoGPT 开源实现

### 工具服务
- Tavily 搜索 API
- OpenAI / Anthropic API
- SerpAPI 网页搜索

## 开发建议

### 敏捷开发
1. **最小可行产品 (MVP)**：先实现核心对话功能
2. **迭代开发**：每周期完成一个完整功能模块
3. **持续测试**：每项功能都包含测试
4. **用户反馈**：尽早获取使用反馈

### 代码质量
1. **类型注解**：全面使用 Python 类型提示
2. **代码规范**：遵循 PEP 8，使用代码检查工具
3. **文档注释**：所有函数和类都有文档字符串
4. **单元测试**：测试覆盖率 > 80%

### 版本控制
1. **特性分支**：每个功能单独分支
2. **提交规范**：遵循 Conventional Commits
3. **代码审查**：重要的合并请求进行代码审查
4. **版本标签**：重要的里程碑打标签

## 下一步行动

1. **本周**：搭建项目基础，完成第1周任务
2. **每日检查**：确保按计划推进
3. **每周回顾**：评估进度，调整计划
4. **展示准备**：从第3周开始准备演示材料

---

**项目价值**：这个项目不仅能展示你的全栈开发能力，还能体现你对 AI Agent 系统的深入理解。在 AI 工程师求职中，这样的实战项目非常有竞争力。

**时间投入**：建议每周投入 15-20 小时，总计约 80-100 小时完成项目。

**成功标准**：一个可运行、可演示、有完整文档的开源项目，能够处理实际任务并展示技术深度。

Mr. Liu, I have finished speaking.