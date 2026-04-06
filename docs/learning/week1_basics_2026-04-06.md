# 第1周：基础骨架 学习笔记 - 2026-04-06

## 1. 任务概述
完成了 MiniFlow 项目的基础骨架搭建，包括目录结构初始化、uv 虚拟环境配置、核心依赖安装、config.yaml 模板创建和 Docker Compose 编排文件编写。

## 2. 设计决策

**为什么选择 uv 而不是 poetry 或 pip + venv？**

- **uv 的优势**：
  1. **速度极快**：uv 使用 Rust 编写，依赖解析和下载速度比 pip 快 10-100 倍
  2. **一体化工具**：集成了虚拟环境管理、依赖安装、包构建等功能，减少工具链复杂度
  3. **更好的依赖解析**：使用 PubGrub 算法，避免 pip 常见的依赖冲突问题
  4. **跨平台一致**：在 Windows、macOS、Linux 上行为一致，而 poetry 在 Windows 上有时会有路径问题
  5. **未来发展**：由 Astral 团队（Ruff 作者）维护，是 Python 打包生态的未来方向

- **对比方案**：
  - **pip + venv**：传统但繁琐，需要手动管理虚拟环境，依赖解析慢
  - **poetry**：功能丰富但较复杂，锁定文件较大，在大型项目中启动较慢

**为什么使用 Docker Compose 而非单一容器？**

- **微服务架构**：MiniFlow 需要 ChromaDB（向量数据库）和 Python 后端两个服务，Docker Compose 能轻松管理多容器应用
- **开发体验**：一键启动所有服务，环境隔离，保证开发环境与生产环境一致
- **依赖解耦**：后端代码变更不需要重建 ChromaDB 容器，提高开发效率
- **替代方案**：单一容器运行所有服务会增加容器复杂度，违背单一职责原则

**配置文件中环境变量解析的常见方式有哪些？**

1. **${VAR} 语法**（已采用）：在 YAML 中直接引用，由应用代码解析，灵活性高
2. **dotenv 文件**：使用 python-dotenv 加载 .env 文件，适合本地开发
3. **OS 环境变量注入**：在 Docker Compose 或 K8s 中直接注入，最安全的生产方案
4. **配置类动态加载**：使用 Pydantic Settings 自动从多个源加载配置

## 3. 实现原理

### 核心代码片段

```python
# pyproject.toml - uv 项目定义
[project]
name = "miniflow"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []  # 由 uv add 动态填充
```

```yaml
# config.yaml - 主配置模板
llm:
  provider: "openai"
  model: "gpt-4o-mini"
  api_key: "${OPENAI_API_KEY}"  # 环境变量注入
```

```yaml
# docker-compose.yml - 服务编排
services:
  chromadb:
    image: chromadb/chroma:0.5.21
    ports: ["8000:8000"]
  backend:
    build: .
    environment:
      OPENAI_API_KEY: ${OPENAI_API_KEY}
    depends_on:
      - chromadb
```

### 数据流/交互图

```mermaid
graph LR
    A[开发者] --> B[uv init]
    B --> C[pyproject.toml]
    C --> D[uv add 依赖]
    D --> E[.venv 虚拟环境]
    A --> F[创建 config.yaml]
    A --> G[创建 docker-compose.yml]
    E --> H[本地测试]
    G --> I[Docker 构建]
    I --> J[完整运行环境]
```

## 4. 替代方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **uv + Docker Compose**（已选） | 速度快、工具统一、微服务架构 | 需要安装 Docker、学习成本稍高 | 生产级项目、团队协作 |
| **poetry + 单体容器** | 功能丰富、社区成熟 | 启动慢、Windows 兼容性问题 | 小规模项目、纯 Python 应用 |
| **pip + venv + 本地进程** | 无需 Docker、简单直接 | 环境配置复杂、依赖冲突多 | 快速原型、个人学习 |
| **conda + 手动部署** | 科学计算库支持好 | 包管理笨重、Docker 集成差 | 数据科学项目 |

## 5. 踩坑记录

1. **Windows 路径问题**：
   - 问题：Docker Compose 在 Windows 上使用绝对路径时，路径格式不兼容
   - 原因：Windows 使用反斜杠和盘符，而 Docker 容器使用 Linux 路径
   - 解决：使用相对路径 `./workspace`，Docker Compose 会自动转换为正确格式

2. **uv 安装依赖超时**：
   - 问题：某些包下载缓慢或超时
   - 原因：网络环境或镜像源问题
   - 解决：设置环境变量 `UV_INDEX_URL` 使用国内镜像源

3. **ChromaDB 镜像版本**：
   - 问题：最新版本 API 有变动，与 langchain 不兼容
   - 解决：锁定到稳定版本 `chromadb/chroma:0.5.21`

## 6. 参考资料

- [uv 官方文档](https://docs.astral.sh/uv/)
- [Docker Compose 最佳实践](https://docs.docker.com/compose/best-practices/)
- [ChromaDB Docker 部署](https://docs.trychroma.com/deployment/docker)
- [Python 项目结构指南](https://docs.python-guide.org/writing/structure/)
- [YAML 环境变量语法](https://docs.docker.com/compose/compose-file/12-interpolation/)