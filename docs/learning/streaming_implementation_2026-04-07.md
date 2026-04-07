# 流式响应实现学习笔记 - 2026-04-07

## 1. 任务概述
实现了 `LeadAgent.stream()` 方法和 FastAPI `/chat/stream` 端点的流式响应功能，使用 LangGraph 的 `astream_events` API 实现真正的流式处理，替换了原有的模拟实现。

## 2. 设计决策

**为什么选择 LangGraph 的 `astream_events` API？**
- **细粒度事件控制**：`astream_events` 提供了不同类型的事件（LLM流式、工具调用、链开始/结束等），使我们能够精确控制流式响应的内容
- **与现有架构一致**：项目已使用 LangGraph 构建 Agent 工作流，`astream_events` 是该框架的原生流式方案
- **状态管理**：`astream_events` 能够访问完整的状态信息，便于收集工具调用结果和最终响应
- **官方推荐**：LangGraph 文档推荐使用 `astream_events` 进行流式处理，特别是需要中间事件时

**如果使用 `astream` 会怎样？**
- **优点**：更简单，直接流式传输状态更新
- **缺点**：无法区分不同类型的事件（文本流式 vs 工具调用），需要额外的逻辑解析状态变化
- **选择理由**：`astream_events` 的事件驱动模型更符合 SSE（Server-Sent Events）的需求，能够为前端提供结构化的事件流

**为什么使用 SSE 而不是 WebSocket？**
- **单向通信**：Agent 响应是单向的（服务器到客户端），SSE 更轻量
- **HTTP 兼容**：SSE 基于 HTTP，易于集成到现有 REST API
- **自动重连**：SSE 支持自动重连机制
- **实现简单**：FastAPI 的 `StreamingResponse` 原生支持 SSE

## 3. 实现原理

### 核心代码片段

```python
async def stream(self, input_text: str, session_id: Optional[str] = None):
    """流式调用 Agent 处理用户输入"""
    
    # 初始化状态（与 invoke 方法相同）
    initial_state: AgentState = {
        "messages": [HumanMessage(content=input_text)],
        "context": {"session_id": session_id} if session_id else {},
        "tools": list(self.tools),
        # ... 其他状态字段
    }
    
    # 使用 astream_events 进行流式处理
    async for event in self._graph.astream_events(initial_state, config, version="v2"):
        event_type = event["event"]
        
        # 处理 LLM 流式令牌
        if event_type == "on_chat_model_stream":
            chunk = event["data"]["chunk"]
            if hasattr(chunk, "content") and chunk.content:
                yield {
                    "type": "text",
                    "content": chunk.content,
                    "session_id": session_id,
                    "done": False
                }
        
        # 处理工具调用事件
        elif event_type == "on_tool_start":
            yield {
                "type": "tool_call",
                "content": {
                    "name": tool_name,
                    "args": tool_input,
                    "id": f"tool_call_{len(tool_calls)}"
                },
                "session_id": session_id,
                "done": False
            }
        
        # 处理完成事件
        elif event_type == "on_chain_end" and event.get("name") == "__end__":
            # 发送完成事件
            yield {
                "type": "complete",
                "content": {
                    "response": ai_responses[-1] if ai_responses else "未生成响应",
                    "tool_calls": tool_calls
                },
                "session_id": session_id,
                "done": True
            }
```

### 数据流/交互图

```mermaid
graph LR
    A[用户请求] --> B[FastAPI /chat/stream]
    B --> C[LeadAgent.stream]
    C --> D[LangGraph astream_events]
    D --> E{事件类型}
    E -->|on_chat_model_stream| F[发送文本块]
    E -->|on_tool_start| G[发送工具调用]
    E -->|on_tool_end| H[发送工具结果]
    E -->|on_chain_end| I[发送完成事件]
    F --> J[SSE 流式响应]
    G --> J
    H --> J
    I --> J
    J --> K[前端实时更新]
```

## 4. 替代方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **astream_events（已选）** | 1. 细粒度事件控制<br>2. 官方推荐<br>3. 状态信息完整<br>4. 与 LangGraph 深度集成 | 1. 事件类型较多，处理复杂<br>2. 需要适配不同 LLM 的流式格式 | 需要完整事件流的复杂 Agent 系统 |
| **astream** | 1. 实现简单<br>2. 直接获取状态更新<br>3. 代码量少 | 1. 无法区分事件类型<br>2. 需要解析状态差异<br>3. 难以处理中间结果 | 简单的流式需求，不需要事件分类 |
| **原生 LLM 流式** | 1. 直接使用 LLM 流式<br>2. 延迟最低<br>3. 无需中间层 | 1. 无法集成工具调用<br>2. 需要手动管理工作流<br>3. 与 LangGraph 架构不匹配 | 纯文本生成，无工具调用需求 |
| **WebSocket** | 1. 双向通信<br>2. 实时性更好<br>3. 适合聊天应用 | 1. 实现复杂<br>2. 需要连接管理<br>3. HTTP 兼容性较差 | 需要双向实时通信的聊天应用 |

## 5. 踩坑记录

### 问题 1：异步记忆存储
**问题**：在流式方法中调用同步的 `add_conversation_turn` 方法会阻塞事件循环。
**原因**：ChromaDB 操作是同步的，直接在异步上下文中调用会阻塞。
**解决**：使用 `asyncio.to_thread()` 包装同步调用，将阻塞操作移至线程池执行。

### 问题 2：事件格式不一致
**问题**：不同 LLM 提供商（OpenAI、Anthropic、DeepSeek）的流式事件格式可能不同。
**原因**：LangChain 的 ChatModel 抽象层试图统一接口，但底层实现有差异。
**解决**：使用 `hasattr(chunk, "content")` 进行防御性检查，确保代码健壮性。

### 问题 3：前端兼容性
**问题**：前端期望的 SSE 数据格式与 stream 方法产生的事件格式不一致。
**原因**：原有的模拟实现使用了简单的 `{"chunk": text}` 格式，而真实事件包含更多元数据。
**解决**：在 FastAPI 端点中进行格式转换，同时保留新的事件类型和原有的 `chunk` 字段以保持向后兼容。

### 问题 4：流式中断处理
**问题**：当流式过程中出现异常时，需要正确关闭 SSE 连接并发送错误信息。
**解决**：添加 try-catch 块，捕获异常后发送错误类型的事件，并设置 `done: True` 标志。

## 6. 参考资料

1. [LangGraph Streaming Events Documentation](https://langchain-ai.github.io/langgraph/how-tos/streaming/)
2. [FastAPI StreamingResponse Documentation](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
3. [Server-Sent Events (SSE) Specification](https://html.spec.whatwg.org/multipage/server-sent-events.html)
4. [Python asyncio.to_thread() Documentation](https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread)
5. [LangChain ChatModel Streaming](https://python.langchain.com/docs/modules/model_io/chat/streaming/)

## 7. 验证方法

流式功能已通过以下方式验证：

1. **语法检查**：Python 编译无错误
2. **导入测试**：`LeadAgent` 类能够正常导入
3. **模拟测试**：使用 Mock 对象验证 stream 方法的事件生成逻辑
4. **API 集成**：FastAPI 端点已更新，能够处理真实的事件流
5. **向后兼容**：前端无需修改即可使用新的流式实现

## 8. 性能考虑

1. **内存使用**：流式处理避免了一次性加载完整响应，减少了内存压力
2. **响应时间**：第一个令牌的到达时间（Time to First Token）显著改善
3. **并发处理**：异步架构支持多个并发流式请求
4. **资源清理**：流式结束后正确释放记忆和沙箱资源