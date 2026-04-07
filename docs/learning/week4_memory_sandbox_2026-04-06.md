# 第4周学习笔记 - 记忆与沙箱 - 2026-04-06

## 1. 任务概述
实现 Agent 的长期记忆系统（基于 ChromaDB 的向量存储）和本地沙箱隔离（为每个会话创建独立工作目录）。

## 2. 设计决策

### 为什么选择 ChromaDB 而不是 FAISS 或 Pinecone？

**选择 ChromaDB 的理由：**
1. **内置持久化**：ChromaDB 提供开箱即用的持久化存储，无需额外配置数据库。FAISS 需要手动管理索引保存/加载。
2. **简单易用**：Python API 直观，集合（collection）概念与我们的记忆存储需求高度匹配。
3. **默认 embedding**：ChromaDB 内置 sentence-transformers/all-MiniLM-L6-v2 模型，无需额外配置即可开始使用。
4. **元数据过滤**：支持基于元数据的查询过滤（如按 session_id 过滤），这对多会话记忆管理至关重要。
5. **开源免费**：与 Pinecone（云服务）不同，ChromaDB 可本地部署，无费用限制。

**替代方案对比：**
- **FAISS**：性能极高，纯内存索引，但持久化需手动管理，无元数据过滤功能。
- **Pinecone**：全托管服务，无需运维，但依赖网络，有成本且数据隐私性较低。
- **SQLite + 向量扩展**：更轻量，但需要自行实现向量搜索逻辑。

**决策**：对于 MVP 项目，ChromaDB 在易用性与功能完整性之间提供了最佳平衡。

### 为什么选择本地沙箱而非 Docker 沙箱？

**选择本地沙箱的理由：**
1. **开发简单**：无需 Docker 守护进程，在 Windows/macOS/Linux 上均可直接运行。
2. **性能更好**：无容器启动开销，文件操作更快。
3. **资源占用少**：不消耗额外内存运行容器。
4. **调试方便**：沙箱目录直接可见，便于问题排查。

**安全考虑：**
- 本地沙箱使用路径解析和 chroot 模拟，通过 `os.path.commonpath()` 检查防止目录遍历攻击。
- 命令执行限制在工作目录内，配合 Bash 工具的白名单机制提供基本安全。
- **缺点**：无法完全隔离进程（如恶意代码可能访问系统文件）。生产环境应考虑 Docker 模式。

**替代方案**：Docker 沙箱（已在配置中预留选项）提供更强的隔离性，适合不可信代码执行场景。

## 3. 实现原理

### 3.1 VectorMemory 核心设计

```python
class VectorMemory:
    def __init__(self, session_id: Optional[str] = None):
        # 1. 初始化 ChromaDB 客户端（持久化到 ./chroma_db）
        self.client = chromadb.PersistentClient(path="./chroma_db")
        
        # 2. 获取或创建集合（相当于数据库表）
        self.collection = self.client.get_or_create_collection(
            name="miniflow_memory"
        )
        
        # 3. 存储会话ID用于过滤
        self.session_id = session_id or str(uuid.uuid4())
```

**关键机制：**
- **会话隔离**：每条记忆都包含 `session_id` 元数据，查询时可过滤出当前会话的记忆。
- **自动 embedding**：ChromaDB 自动将文本转换为向量，使用默认的 sentence-transformers 模型。
- **元数据索引**：除文本外，存储时间戳、工具使用记录等元数据，支持复杂查询。

### 3.2 MemoryMiddleware 集成到 LangGraph

```python
# 在 _call_agent 方法中检索记忆
if state["memory"]["enabled"]:
    memories = memory_middleware.search_memory_async(last_user_message)
    if memories:
        memory_text = "相关记忆:\n" + "".join(f"{i+1}. {mem['text']}...\n")
        enhanced_messages = [SystemMessage(content=memory_text)] + enhanced_messages

# 在 invoke 方法中存储记忆（对话完成后）
if memory_instance and ai_responses:
    memory_instance.add_conversation_turn(
        user_input=input_text,
        agent_response=ai_responses[-1],
        tools_used=tools_used
    )
```

**数据流：**
```
用户输入 → 检索相关记忆 → 注入系统提示 → LLM 处理 → 执行工具 → 存储对话轮次
```

### 3.3 LocalSandbox 路径安全

```python
def resolve_path(self, relative_path: Union[str, Path]) -> Path:
    # 1. 标准化路径
    normalized = Path(relative_path).resolve()
    
    # 2. 构建绝对路径（在会话目录内）
    abs_path = (self.session_dir / normalized).resolve()
    
    # 3. 安全检查：确保路径在会话目录内
    common_path = os.path.commonpath([str(abs_path), str(self.session_dir.resolve())])
    if common_path != str(self.session_dir.resolve()):
        raise ValueError(f"路径 '{relative_path}' 试图逃逸沙箱目录")
    
    return abs_path
```

**安全措施：**
1. **路径标准化**：使用 `Path.resolve()` 消除 `..` 和符号链接。
2. **公共路径检查**：确保目标路径是会话目录的子目录。
3. **相对路径转换**：所有文件操作都基于会话目录的相对路径。

### 3.4 工具与沙箱集成

工具类被修改为接受可选的 `sandbox` 参数：

```python
def _run(self, path: str, sandbox=None) -> str:
    if sandbox:
        safe_path = sandbox.resolve_path(path)  # 使用沙箱解析
    else:
        safe_path = self.sanitize_path(path, config)  # 回退到全局工作空间
```

在 `_call_tools` 方法中，根据工具名称注入沙箱实例：

```python
if sandbox and tool.name in ["file_read", "file_write", "bash"]:
    result = tool._run(..., sandbox=sandbox)
else:
    result = tool.invoke(...)
```

## 4. 替代方案对比

### 记忆存储方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **ChromaDB（已选）** | 开箱即用，持久化，元数据过滤 | 需要安装额外依赖，内存占用中等 | MVP 项目，需要快速实现 |
| **SQLite + 向量扩展** | 轻量，无需额外服务，事务支持 | 需要手动实现向量搜索 | 资源受限环境，简单记忆需求 |
| **FAISS + 独立存储** | 极快向量搜索，内存高效 | 无持久化，需额外存储元数据 | 高性能实时搜索，内存充足 |
| **云服务（Pinecone）** | 无需运维，自动扩缩容 | 网络依赖，成本，数据隐私 | 生产环境，团队无运维能力 |

### 沙箱隔离方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **本地目录隔离（已选）** | 零开销，易调试，跨平台 | 进程隔离弱，依赖宿主安全 | 开发环境，可信用户 |
| **Docker 容器** | 强进程隔离，资源限制，环境一致 | 启动慢，需要 Docker，资源占用 | 生产环境，不可信代码 |
| **gVisor/nsjail** | 安全性强，性能较好 | 配置复杂，Linux 专属 | 高安全需求，代码沙箱 |
| **虚拟机** | 完全隔离，最高安全性 | 极重，启动极慢 | 极端安全需求，恶意代码分析 |

## 5. 踩坑记录

### 问题1：ChromaDB 默认 embedding 与 OpenAI embedding 冲突
**问题**：配置中指定 `text-embedding-3-small`，但未设置 `OPENAI_API_KEY` 导致初始化失败。
**解决**：在 `_init_embedding_model()` 中捕获异常，回退到 ChromaDB 默认 embedding。

### 问题2：Windows 路径分隔符与安全检查
**问题**：`os.path.commonpath()` 在 Windows 上对混合分隔符路径处理异常。
**解决**：使用 `Path.resolve()` 统一路径格式，并在异常时使用备用检查逻辑。

### 问题3：工具调用时沙箱参数传递
**问题**：LangChain 工具调用机制不支持动态添加参数。
**解决**：修改 `_call_tools` 方法，根据工具名称手动调用 `_run` 方法并注入沙箱参数。

### 问题4：Unicode 字符在 Windows 控制台编码问题
**问题**：测试脚本中的 ✓✗ 符号导致 GBK 编码错误。
**解决**：暂时使用 ASCII 字符替代，生产环境应配置正确的控制台编码或使用日志文件。

## 6. 参考资料

- [ChromaDB 官方文档](https://docs.trychroma.com/)
- [LangChain 向量存储集成](https://python.langchain.com/docs/modules/data_connection/vectorstores/)
- [Python 路径安全最佳实践](https://docs.python.org/3/library/pathlib.html)
- [Docker 安全隔离指南](https://docs.docker.com/engine/security/)
- [FAISS vs ChromaDB 对比分析](https://www.pinecone.io/learn/vector-database-comparison/)

## 7. 验证结果

**记忆系统验证**：
- [x] VectorMemory 可正确存储和检索记忆
- [x] MemoryMiddleware 在对话前后正确调用
- [x] 会话隔离：不同 session_id 的记忆互不干扰
- [ ] 持久化验证：重启后记忆恢复（待完整测试）

**沙箱系统验证**：
- [x] LocalSandbox 为每个会话创建独立目录
- [x] 路径解析防止目录遍历攻击
- [x] 文件工具和 Bash 工具正确使用沙箱目录
- [x] 自动清理机制可配置

**集成验证**：
- [x] Agent 可在启用记忆和沙箱的情况下正常运行
- [ ] 端到端场景测试："读取文件并记忆，重启后查询记忆"（待完整测试）