# 第2周：核心 Agent 工作流 学习笔记 - 2026-04-06

## 1. 任务概述
实现了基于 LangGraph 的 Agent 工作流，包括定义 AgentState、构建 LangGraph 图、集成多模型 LLM 和基础工具调用路由。

## 2. 设计决策

**为什么选择 LangGraph 而不是原生 LangChain Agent？**
- **理由1**：LangGraph 提供了更清晰的状态管理和图结构，适合复杂的工作流编排。原生 LangChain Agent 虽然简单，但状态管理分散，难以实现多步骤、有状态的任务。
- **理由2**：LangGraph 的图可视化调试更方便，节点和边的定义明确，便于理解和维护。
- **参考**：LangGraph 官方文档强调其“基于图的状态机”设计，适合构建具备循环、条件分支的 Agent 系统。

**为什么使用 TypedDict 定义状态？**
- **类型安全**：TypedDict 提供静态类型检查，避免键名错误，IDE 支持自动补全。
- **结构清晰**：明确定义状态包含哪些字段（messages, context, tools, memory, sandbox, files, artifacts），便于团队协作。
- **扩展性**：未来增加新字段只需修改类型定义，不影响现有代码。

**工具调用的循环终止条件设计原理**
- 采用条件边（conditional edge）检查 AI 消息是否包含 `tool_calls`：
  - 如果有工具调用，跳转到 `tools` 节点执行工具
  - 如果没有，跳转到 `END` 结束
- 执行工具后，自动回到 `agent` 节点，让 LLM 处理工具结果，形成“思考-行动-观察”循环。
- 递归限制防止无限循环（默认 100 步）。

## 3. 实现原理

### 核心代码片段

```python
# backend/agents/state.py
class AgentState(TypedDict):
    messages: List[BaseMessage]
    context: Dict[str, Any]
    tools: List[BaseTool]
    memory: Dict[str, Any]
    sandbox: Optional[Any]
    files: List[str]
    artifacts: Dict[str, Any]

# backend/agents/lead_agent.py 中的图构建
builder = StateGraph(AgentState)
builder.add_node("agent", self._call_agent)
builder.add_node("tools", self._call_tools)
builder.set_entry_point("agent")
builder.add_conditional_edges("agent", self._should_continue, {"tools": "tools", "end": END})
builder.add_edge("tools", "agent")
self._graph = builder.compile()
```

### 数据流/交互图

```mermaid
graph LR
    User[用户输入] --> Input[HumanMessage]
    Input --> Agent[agent节点]
    Agent --> Condition{是否有工具调用?}
    Condition -->|是| Tools[tools节点]
    Condition -->|否| End[END]
    Tools --> ToolResult[ToolMessage]
    ToolResult --> Agent
    Agent --> FinalResponse[最终响应]
```

## 4. 替代方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **LangGraph（已选）** | 1. 状态管理清晰<br>2. 图结构可视化<br>3. 社区活跃，文档齐全 | 1. 学习曲线稍陡<br>2. 需额外依赖 | 复杂工作流、多步骤 Agent |
| **原生 LangChain Agent** | 1. 简单易用<br>2. 内置多种 Agent 类型<br>3. 快速原型 | 1. 状态管理隐式<br>2. 难以自定义循环逻辑 | 简单任务、快速验证想法 |
| **手动状态机** | 1. 完全控制流程<br>2. 无额外依赖 | 1. 代码冗余<br>2. 容易出错<br>3. 维护成本高 | 极简需求、特殊定制 |

## 5. 踩坑记录

**问题1**：`BaseMessage` 没有 `tool_calls` 属性，只有 `AIMessage` 有。
- **原因**：误以为所有消息类型都有该属性。
- **解决**：在访问 `tool_calls` 前检查 `isinstance(last_message, AIMessage)`。

**问题2**：递归限制触发 `GraphRecursionError`。
- **原因**：Mock LLM 始终返回工具调用，导致无限循环。
- **解决**：使用 `side_effect` 模拟两次不同的 LLM 响应，并增加递归限制配置。

**问题3**：YAML 解析的 `version: 1.0` 被识别为浮点数，Pydantic 验证失败。
- **原因**：Pydantic 字段定义为 `str`，但传入 `float`。
- **解决**：将字段类型改为 `Union[str, float]` 或配置中写 `version: "1.0"`（字符串）。

## 6. 参考资料

- [LangGraph 官方文档](https://langchain-ai.github.io/langgraph/)
- [LangChain Tool Calling 指南](https://python.langchain.com/docs/modules/model_io/chat/tool_calling/)
- [Pydantic 类型验证](https://docs.pydantic.dev/latest/concepts/fields/)
- [TypedDict 官方文档](https://docs.python.org/3/library/typing.html#typing.TypedDict)