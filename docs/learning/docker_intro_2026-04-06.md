# Dockerfile 与 docker-compose.yml 详解 - 2026-04-06

## 1. 任务概述
本篇学习笔记专门讲解 MiniFlow 项目中使用的 **Dockerfile** 和 **docker-compose.yml** 文件的作用，帮助你理解 Docker 容器化技术、容器镜像构建、多服务编排，以及这些技术在项目开发、测试和部署中的核心价值。

## 2. 设计决策

### 为什么使用 Docker 容器化？

**传统开发环境的问题**：
1. **环境不一致**：开发机、测试机、生产机配置不同，导致"在我机器上能运行"
2. **依赖冲突**：多个项目需要不同版本的 Python、库、系统包
3. **配置复杂**：手动安装和配置各种服务（数据库、缓存等）
4. **部署困难**：从开发到生产需要大量手动操作

**Docker 的解决方案**：
1. **环境一致性**：容器封装了应用及其所有依赖
2. **隔离性**：每个容器有自己的文件系统、网络、进程空间
3. **可移植性**：一次构建，到处运行
4. **微服务架构**：每个服务独立容器，便于扩展和维护

### 为什么需要 Dockerfile 和 docker-compose.yml？

| 文件 | 作用 | 类比 |
|------|------|------|
| **Dockerfile** | 构建单个容器镜像的"菜谱" | 蛋糕制作配方 |
| **docker-compose.yml** | 编排多个容器的"交响乐谱" | 餐厅后厨工作流程 |
| **镜像（Image）** | 不可变的模板（基于 Dockerfile 构建） | 蛋糕模具 |
| **容器（Container）** | 镜像的运行实例 | 做好的蛋糕 |

**在 MiniFlow 项目中的具体需求**：
1. **后端服务**：Python + FastAPI 应用
2. **向量数据库**：ChromaDB 服务
3. **依赖关系**：后端依赖 ChromaDB
4. **配置管理**：环境变量、文件挂载
5. **网络通信**：容器间网络互通

## 3. Dockerfile 逐行详解

### 3.1 Dockerfile 基础概念

**Dockerfile 是什么**：
- 文本文件，包含构建 Docker 镜像的指令
- 每条指令创建一个镜像层（Layer）
- 层是只读的，可以缓存和复用
- 最终镜像 = 基础镜像 + 所有层

### 3.2 MiniFlow 的 Dockerfile 逐行解析

```dockerfile
# 第1行：注释，解释下一行指令的作用
# 使用 Python 3.12 作为基础镜像
FROM python:3.12-slim
```
**`FROM` 指令**：
- 指定基础镜像（起点）
- `python:3.12-slim`：官方 Python 镜像的轻量版本
- 包含 Python 3.12 解释器和基本系统工具
- `slim` 比完整版小很多（约 100MB vs 1GB）

```dockerfile
# 设置工作目录
WORKDIR /app
```
**`WORKDIR` 指令**：
- 设置容器内的工作目录
- 后续的 `RUN`、`COPY`、`CMD` 等命令都在此目录执行
- 相当于 `cd /app && ...`

```dockerfile
# 安装 uv 用于依赖管理
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
```
**多阶段构建技巧**：
- `COPY --from`：从另一个镜像复制文件
- `ghcr.io/astral-sh/uv:latest`：包含 uv 工具的镜像
- 只复制 `/uv` 和 `/uvx` 可执行文件到 `/bin/`
- 好处：不包含 uv 镜像的其他文件，减小最终镜像大小

```dockerfile
# 复制项目文件
COPY pyproject.toml .
COPY . .
```
**`COPY` 指令**：
- 将主机文件复制到镜像中
- `COPY pyproject.toml .`：先复制依赖声明文件
- `COPY . .`：复制所有其他文件
- **优化技巧**：先复制不常变的文件（如依赖声明），利用 Docker 缓存

```dockerfile
# 安装依赖
RUN uv sync --frozen --no-dev
```
**`RUN` 指令**：
- 在构建时执行的命令
- `uv sync`：使用 uv 安装依赖
- `--frozen`：严格使用锁定文件版本
- `--no-dev`：只安装生产依赖
- 此层会被缓存，除非 `pyproject.toml` 或 `uv.lock` 改变

```dockerfile
# 创建非 root 用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser
```
**安全最佳实践**：
- **问题**：默认以 root 用户运行容器，有安全隐患
- **解决**：创建专用用户 `appuser`
- `useradd -m -u 1000 appuser`：创建用户，UID 1000
- `chown -R appuser:appuser /app`：将应用目录所有权给该用户
- `USER appuser`：后续命令以 appuser 身份运行

```dockerfile
# 暴露端口
EXPOSE 8000
```
**`EXPOSE` 指令**：
- 声明容器监听的端口（文档作用）
- 实际端口映射在运行容器时指定
- FastAPI 默认运行在 8000 端口

```dockerfile
# 启动命令
CMD ["uv", "run", "python", "-m", "backend.app.main"]
```
**`CMD` 指令**：
- 容器启动时执行的默认命令
- **只能有一个 CMD**（多个则最后一个生效）
- `uv run python -m backend.app.main`：启动 FastAPI 应用
- 使用数组格式（推荐），避免 shell 解析问题

### 3.3 Dockerfile 构建过程

```bash
# 构建镜像
docker build -t miniflow:latest .

# 查看构建过程（层缓存）
docker history miniflow:latest

# 运行测试
docker run -p 8000:8000 miniflow:latest
```

**镜像层缓存机制**：
```
FROM python:3.12-slim           ← 基础层（从 Docker Hub 拉取）
COPY pyproject.toml .           ← 依赖层（缓存敏感）
RUN uv sync                     ← 安装层（依赖不变则缓存）
COPY . .                        ← 代码层（代码变则重建）
CMD [...]                       ← 启动层
```

## 4. docker-compose.yml 逐行详解

### 4.1 Docker Compose 基础概念

**解决的问题**：
- 手动管理多个容器：`docker run ... && docker run ...`
- 容器间网络配置复杂
- 依赖关系和启动顺序
- 环境变量和卷管理

**Docker Compose 的作用**：
- 使用 YAML 文件定义多容器应用
- 一键启动/停止所有服务
- 管理容器间网络和依赖

### 4.2 MiniFlow 的 docker-compose.yml 结构

```yaml
version: '3.8'  # Compose 文件版本（语法版本）
```

**版本说明**：
- 3.x：当前主流版本
- 不同版本支持不同功能
- 3.8 支持较新特性如 `replicas`

### 4.3 ChromaDB 服务定义

```yaml
services:
  chromadb:
    image: chromadb/chroma:0.5.21
    container_name: miniflow-chromadb
    ports:
      - "8000:8000"
```

**关键配置**：
- `image`: 使用预构建的官方 ChromaDB 镜像
- `container_name`: 指定容器名称（便于管理）
- `ports`: 端口映射 `主机端口:容器端口`
  - `"8000:8000"`: 主机 8000 → 容器 8000

```yaml
    environment:
      - IS_PERSISTENT=TRUE
      - PERSIST_DIRECTORY=/chroma/chroma
```

**环境变量**：
- `IS_PERSISTENT=TRUE`: 启用数据持久化
- `PERSIST_DIRECTORY`: 数据存储目录

```yaml
    volumes:
      - chroma_data:/chroma/chroma
    restart: unless-stopped
```

**数据持久化**：
- `volumes`: 卷挂载，数据保存在 Docker 卷中
- `chroma_data:/chroma/chroma`: 命名卷挂载到容器目录
- `restart: unless-stopped`: 自动重启策略（除非手动停止）

### 4.4 后端服务定义

```yaml
  backend:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: miniflow-backend
    ports:
      - "8001:8000"
```

**构建 vs 镜像**：
- `build`: 从 Dockerfile 构建镜像（而非使用预构建镜像）
- `context: .`: 构建上下文（当前目录）
- `dockerfile: Dockerfile`: Dockerfile 文件路径
- 端口 `"8001:8000"`: 避免与 ChromaDB 端口冲突

```yaml
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - TAVILY_API_KEY=${TAVILY_API_KEY}
      - CHROMADB_HOST=chromadb
      - CHROMADB_PORT=8000
```

**环境变量配置**：
- `${OPENAI_API_KEY}`: 从主机环境变量读取（安全）
- `CHROMADB_HOST=chromadb`: 使用服务名作为主机名（Docker 网络特性）

```yaml
    volumes:
      - ./workspace:/app/workspace
      - ./skills:/app/skills
      - ./config.yaml:/app/config.yaml
```

**绑定挂载（Bind Mount）**：
- `./workspace:/app/workspace`: 主机目录挂载到容器
- **开发模式**：代码变更立即生效（无需重建镜像）
- **生产模式**：应使用命名卷或复制文件

```yaml
    depends_on:
      - chromadb
    restart: unless-stopped
```

**依赖关系**：
- `depends_on`: 确保 chromadb 先启动
- **注意**：只控制启动顺序，不等待服务就绪

### 4.5 卷定义

```yaml
volumes:
  chroma_data:
```

**命名卷**：
- Docker 管理的持久化存储
- 数据保存在主机特定位置
- 容器删除后数据仍保留
- 可通过 `docker volume ls` 查看

## 5. Docker 工作原理与架构

### 5.1 Docker 核心概念

```mermaid
graph TB
    A[Dockerfile] --> B[构建]
    B --> C[镜像 Image]
    C --> D[运行]
    D --> E[容器 Container]
    
    F[docker-compose.yml] --> G[编排]
    G --> H[多容器应用]
    
    I[Docker Engine] --> J[容器运行时]
    I --> K[镜像管理]
    I --> L[网络管理]
    
    E --> M[应用进程]
    E --> N[文件系统]
    E --> O[网络接口]
```

### 5.2 容器 vs 虚拟机

| 方面 | 虚拟机（VM） | Docker 容器 |
|------|-------------|-------------|
| **隔离级别** | 硬件虚拟化（完全隔离） | 进程隔离（轻量） |
| **启动速度** | 分钟级 | 秒级 |
| **资源占用** | GB 级 | MB 级 |
| **镜像大小** | GB 级 | MB 级 |
| **性能损失** | 较高（15-30%） | 很低（1-5%） |
| **适用场景** | 不同操作系统、内核需求 | 相同内核的应用 |

### 5.3 Docker 网络模型

**默认网络**：
```bash
# 查看网络
docker network ls

# Docker Compose 创建的网络
miniflow_default  # 所有服务在此网络内互通

# 容器间通信
backend 容器 → chromadb:8000  # 使用服务名
```

**网络类型**：
- `bridge`：默认，容器通过网桥连接
- `host`：共享主机网络（性能最好）
- `none`：无网络
- `overlay`：多主机集群

## 6. 在 MiniFlow 项目中的实际应用

### 6.1 开发环境工作流

```bash
# 1. 启动所有服务
docker-compose up

# 2. 后台启动
docker-compose up -d

# 3. 查看日志
docker-compose logs -f
docker-compose logs -f backend  # 只看后端

# 4. 停止服务
docker-compose down

# 5. 清理数据
docker-compose down -v  # 删除卷
```

### 6.2 服务访问

| 服务 | 容器内访问 | 主机访问 | 说明 |
|------|------------|----------|------|
| **后端 API** | localhost:8000 | localhost:8001 | FastAPI 应用 |
| **ChromaDB** | chromadb:8000 | localhost:8000 | 向量数据库 |
| **前端** | 未实现 | localhost:8501 | Streamlit（计划中） |

### 6.3 调试与维护

```bash
# 进入容器 shell
docker-compose exec backend bash
docker-compose exec chromadb bash

# 查看容器状态
docker-compose ps
docker ps

# 查看资源使用
docker stats

# 复制文件
docker cp miniflow-backend:/app/logs ./logs

# 环境变量检查
docker-compose config  # 查看解析后的配置
```

### 6.4 生产环境考虑

```yaml
# docker-compose.prod.yml（生产配置）
version: '3.8'

services:
  backend:
    build:
      context: .
      dockerfile: Dockerfile.prod  # 多阶段构建
    environment:
      - ENV=production
      - LOG_LEVEL=WARNING
    restart: always  # 总是重启
    healthcheck:     # 健康检查
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    deploy:          # 部署配置（Docker Swarm/K8s）
      replicas: 2
      resources:
        limits:
          memory: 512M
```

## 7. 替代方案对比

### 7.1 容器编排方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **Docker Compose**（已选） | 简单、本地开发友好、YAML 配置 | 单机、不适合大规模部署 | 开发测试、小型部署 |
| **Docker Swarm** | 内置于 Docker、简单集群 | 功能有限、社区活跃度下降 | 小型集群、简单编排 |
| **Kubernetes（K8s）** | 行业标准、功能丰富、生态强大 | 复杂、学习曲线陡、资源需求高 | 生产环境、大规模微服务 |
| **Nomad** | 轻量、灵活、多云支持 | 生态相对小 | 混合云、简单工作负载 |

### 7.2 开发环境方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **纯 Docker** | 干净、可重复 | 手动管理多容器 | 简单项目 |
| **Docker Compose** | 编排方便、环境定义清晰 | 需要学习 YAML | 多服务项目（推荐） |
| **本地安装** | 无需 Docker、直接调试 | 环境不一致、依赖冲突 | 快速原型 |
| **云开发环境** | 随时随地、环境一致 | 需要网络、可能有成本 | 团队协作、远程开发 |

### 7.3 配置管理方案

| 方案 | Dockerfile 中 | docker-compose.yml 中 | 最佳实践 |
|------|--------------|----------------------|----------|
| **环境变量** | ENV 指令 | environment 部分 | 敏感信息、环境差异 |
| **配置文件** | COPY 文件 | volumes 挂载 | 复杂配置、开发热重载 |
| **构建时参数** | ARG 指令 | 不支持 | 构建时的变量 |
| **外部配置中心** | 应用代码处理 | 不支持 | 大规模动态配置 |

## 8. 最佳实践与踩坑记录

### 8.1 Dockerfile 最佳实践

1. **使用官方基础镜像**
   ```dockerfile
   # 好
   FROM python:3.12-slim
   
   # 不好
   FROM ubuntu:latest
   RUN apt update && apt install python3
   ```

2. **多阶段构建减小镜像**
   ```dockerfile
   # 构建阶段
   FROM python:3.12 AS builder
   RUN pip install --user -r requirements.txt
   
   # 运行阶段
   FROM python:3.12-slim
   COPY --from=builder /root/.local /root/.local
   ```

3. **合理利用层缓存**
   ```dockerfile
   # 好：依赖层单独缓存
   COPY requirements.txt .
   RUN pip install -r requirements.txt
   COPY . .
   
   # 不好：代码改变导致依赖重装
   COPY . .
   RUN pip install -r requirements.txt
   ```

4. **非 root 用户运行**
   ```dockerfile
   RUN useradd -m appuser
   USER appuser
   ```

5. **清理不必要的文件**
   ```dockerfile
   RUN apt update && apt install -y package \
       && apt clean \
       && rm -rf /var/lib/apt/lists/*
   ```

### 8.2 docker-compose.yml 最佳实践

1. **使用环境变量文件**
   ```yaml
   # docker-compose.yml
   services:
     backend:
       env_file:
         - .env.production
   
   # .env.production
   OPENAI_API_KEY=sk-...
   DATABASE_URL=postgresql://...
   ```

2. **命名规范和版本控制**
   ```yaml
   # 好：语义化版本
   version: '3.8'
   services:
     miniflow-backend:
       image: miniflow:${TAG:-latest}
   
   # 通过环境变量控制
   TAG=v1.0.0 docker-compose up
   ```

3. **网络配置明确**
   ```yaml
   networks:
     backend:
       driver: bridge
     frontend:
       driver: bridge
   
   services:
     api:
       networks:
         - backend
     web:
       networks:
         - frontend
         - backend  # 需要访问 API
   ```

4. **资源限制**
   ```yaml
   services:
     backend:
       deploy:
         resources:
           limits:
             cpus: '0.5'
             memory: 512M
           reservations:
             memory: 256M
     chromadb:
       mem_limit: 1g
       mem_reservation: 512m
   ```

### 8.3 常见问题与解决方案

1. **端口冲突**
   ```bash
   # 错误：端口已被占用
   docker-compose up  # Error: port 8000 already in use
   
   # 解决：修改端口映射
   ports:
     - "8002:8000"  # 改为其他端口
   ```

2. **文件权限问题**
   ```bash
   # 问题：容器内应用无法写入挂载目录
   # 原因：主机和容器用户 UID 不同
   
   # 解决1：调整主机目录权限
   chmod 777 ./workspace  # 不安全
   
   # 解决2：容器内使用相同 UID
   RUN useradd -u 1001 appuser  # 与主机用户 UID 匹配
   ```

3. **容器间网络不通**
   ```bash
   # 检查网络
   docker network inspect miniflow_default
   
   # 测试连通性
   docker-compose exec backend ping chromadb
   
   # 解决：确保服务在同一网络
   ```

4. **构建缓存问题**
   ```bash
   # 强制重建（不使用缓存）
   docker-compose build --no-cache
   
   # 清除特定镜像
   docker rmi miniflow-backend
   ```

5. **数据持久化丢失**
   ```yaml
   # 错误：使用匿名卷
   volumes:
     - /app/data  # 容器删除后数据丢失
   
   # 正确：使用命名卷
   volumes:
     - app_data:/app/data
   
   volumes:
     app_data:  # 定义命名卷
   ```

## 9. 学习资源与进阶

### 9.1 官方文档
- [Docker 官方文档](https://docs.docker.com/)
- [Dockerfile 参考](https://docs.docker.com/engine/reference/builder/)
- [Docker Compose 参考](https://docs.docker.com/compose/compose-file/)
- [Docker 最佳实践](https://docs.docker.com/develop/develop-images/dockerfile_best-practices/)

### 9.2 实践练习

1. **修改 Dockerfile**
   ```dockerfile
   # 尝试：添加健康检查
   HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
     CMD curl -f http://localhost:8000/health || exit 1
   
   # 尝试：多阶段构建
   FROM python:3.12 AS builder
   COPY requirements.txt .
   RUN pip install --user -r requirements.txt
   
   FROM python:3.12-slim
   COPY --from=builder /root/.local /root/.local
   COPY . .
   ```

2. **扩展 docker-compose.yml**
   ```yaml
   # 添加 Redis 缓存
   redis:
     image: redis:alpine
     ports:
       - "6379:6379"
   
   # 添加 PostgreSQL 数据库
   postgres:
     image: postgres:15
     environment:
       POSTGRES_PASSWORD: ${DB_PASSWORD}
     volumes:
       - postgres_data:/var/lib/postgresql/data
   ```

3. **创建生产配置**
   ```bash
   # docker-compose.prod.yml
   docker-compose -f docker-compose.yml -f docker-compose.prod.yml up
   ```

### 9.3 进阶方向

1. **CI/CD 集成**
   ```yaml
   # GitHub Actions 示例
   name: Build and Push
   jobs:
     build:
       runs-on: ubuntu-latest
       steps:
         - uses: docker/build-push-action@v4
           with:
             context: .
             push: true
             tags: user/app:latest
   ```

2. **监控与日志**
   ```yaml
   # 添加监控服务
   prometheus:
     image: prom/prometheus
   
   grafana:
     image: grafana/grafana
   
   # 日志收集
   backend:
     logging:
       driver: "json-file"
       options:
         max-size: "10m"
         max-file: "3"
   ```

3. **安全加固**
   ```dockerfile
   # 安全扫描
   docker scan miniflow:latest
   
   # 使用 distroless 镜像
   FROM gcr.io/distroless/python3
   COPY --from=builder /app /app
   ```

## 10. 总结

### Dockerfile 核心要点：
1. **镜像构建蓝图**：定义如何从零构建应用环境
2. **层缓存优化**：合理排序指令提高构建速度
3. **安全第一**：非 root 用户、最小权限原则
4. **镜像瘦身**：多阶段构建、清理不必要的文件

### docker-compose.yml 核心要点：
1. **服务编排**：定义多容器应用的整体架构
2. **环境抽象**：开发、测试、生产环境统一配置
3. **网络管理**：容器间通信、端口映射
4. **数据持久化**：卷管理、数据备份与恢复

### 在 MiniFlow 项目中的价值：
1. **开发效率**：一键启动完整环境（后端 + ChromaDB）
2. **环境一致性**：消除"在我机器上能运行"问题
3. **团队协作**：新成员快速搭建开发环境
4. **部署简化**：从开发到生产使用相同配置
5. **可扩展性**：未来添加新服务（前端、监控等）简单

通过掌握 Dockerfile 和 docker-compose.yml，你不仅能为 MiniFlow 项目构建可靠的容器化部署方案，还掌握了现代云原生应用开发的**核心技能**，这是当今软件工程师的必备能力。