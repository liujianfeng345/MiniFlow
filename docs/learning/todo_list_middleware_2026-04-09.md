# TodoListMiddleware 学习笔记 - 2026-04-09

## 1. 任务概述
实现了 TodoListMiddleware 功能，使 AI Agent 能够自动扫描工作空间中的文件列表，并在处理用户请求时提供文件上下文，解决“上传单个文件后 AI 不知道分析哪个文件”的问题。

## 2. 设计决策

**为什么选择在 LeadAgent 中添加文件上下文方法，而不是创建独立的中间件？**

- **架构一致性**：现有系统已采用 `skill_integrator` 和 `memory` 中间件模式，在 `_call_agent` 中集中处理消息增强，保持统一处理流程。
- **状态访问便捷性**：文件扫描需要 `sandbox` 实例（包含会话目录路径），而 `sandbox` 已存储在 `AgentState` 中，`LeadAgent` 可直接访问。
- **最小侵入性**：仅在 `_call_agent` 中添加几行代码，不影响其他组件，避免引入新的抽象层。
- **性能考虑**：文件扫描是轻量级操作（仅读取目录结构），无需异步或复杂生命周期管理。

**如果创建独立中间件会怎样？**

- **优点**：
  - 职责分离更清晰，符合单一职责原则
  - 可配置启用/禁用，灵活性更高
  - 便于单元测试和替换实现
- **缺点**：
  - 增加系统复杂度，需要新的注册/管理机制
  - 需要传递 `sandbox` 实例，增加依赖注入复杂度
  - 对于当前简单需求，显得过度设计

**为什么扫描整个会话目录而不仅仅是根目录？**

- 用户可能上传嵌套目录结构的项目（如 Python 包）
- 提供完整的文件视图有助于 AI 理解项目结构
- 递归扫描成本低（文件数量有限）

## 3. 实现原理

### 核心代码片段
```python
def _add_file_context_to_messages(self, state: AgentState, messages: List[BaseMessage]) -> List[BaseMessage]:
    sandbox = state.get("sandbox")
    if not sandbox:
        return messages
    
    try:
        session_dir = sandbox.session_dir
        if not session_dir.exists():
            return messages
        
        file_list = []
        for root, dirs, files in os.walk(session_dir):
            rel_root = os.path.relpath(root, session_dir)
            if rel_root == ".":
                rel_root = ""
            for file in files:
                file_path = os.path.join(rel_root, file) if rel_root else file
                full_path = os.path.join(root, file)
                size = os.path.getsize(full_path)
                file_list.append((file_path, size))
        
        if not file_list:
            return messages
        
        file_list_text = "工作空间文件列表:\n"
        for i, (file_path, size) in enumerate(file_list, 1):
            file_list_text += f"{i}. {file_path} ({size} 字节)\n"
        
        from langchain_core.messages import SystemMessage
        file_system_message = SystemMessage(content=file_list_text)
        return [file_system_message] + messages
    except Exception as e:
        print(f"警告: 添加文件上下文失败: {e}")
        return messages
```

### 数据流/交互图
```mermaid
graph LR
    A[用户输入] --> B[StateManager.create_initial_state]
    B --> C[创建 sandbox 实例]
    C --> D[LeadAgent._call_agent]
    D --> E[调用 _prepare_messages_with_skills]
    E --> F[调用 _add_file_context_to_messages]
    F --> G[扫描会话目录文件]
    G --> H[生成文件列表系统消息]
    H --> I[添加到消息列表开头]
    I --> J[LLM 处理增强后的消息]
    J --> K[生成响应]
```

### 集成点
在 `_call_agent` 方法中，文件上下文被添加到技能提示词之后、记忆上下文之前：
```python
enhanced_messages = self._prepare_messages_with_skills(state)
enhanced_messages = self._add_file_context_to_messages(state, enhanced_messages)
```

## 4. 替代方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **方案A（已选）**<br>LeadAgent 内嵌方法 | 实现简单，性能好，与现有架构无缝集成 | 职责耦合，不易单独测试 | 小型到中型项目，功能稳定 |
| **方案B**<br>独立 Middleware 类 | 职责清晰，可测试性强，易于扩展 | 增加系统复杂度，需要额外注册机制 | 大型项目，需要灵活配置中间件 |
| **方案C**<br>修改 SkillIntegrator | 复用现有技能集成管道 | 技能和文件关注点混合，违反单一职责 | 文件列表作为特殊技能的场景 |
| **方案D**<br>客户端预处理 | 减少服务端负载，客户端可定制文件过滤 | 依赖客户端实现，不一致性风险 | 客户端可控的桌面应用 |

## 5. 踩坑记录

- **问题1**：`os` 模块未导入导致 LSP 错误
  - **原因**：新方法使用 `os.walk` 但文件顶部未导入 `os`
  - **解决**：在导入部分添加 `import os`
  
- **问题2**：路径处理中的 Windows/Unix 兼容性
  - **原因**：`os.path.relpath` 在 Windows 上使用反斜杠，影响可读性
  - **解决**：保留原样，AI 能理解两种路径格式
  
- **问题3**：大文件扫描性能
  - **原因**：`os.path.getsize` 对于大文件可能较慢
  - **解决**：当前场景文件数量少，性能可接受；可考虑异步扫描或缓存

## 6. 参考资料
- [LangGraph 中间件文档](https://langchain-ai.github.io/langgraph/concepts/middleware/)
- [Python os.walk 官方文档](https://docs.python.org/3/library/os.html#os.walk)
- [MiniFlow 架构设计 mini-flow.md](mini-flow.md)
- [Agent 状态管理 state_manager.py](../backend/agents/state_manager.py)