# 第5周学习笔记 - API 与前端 - 2026-04-06

## 1. 任务概述
实现完整的 Web 交互界面：FastAPI 后端提供 RESTful API 和 SSE 流式响应，Streamlit 前端提供聊天界面、文件上传、技能选择和会话管理功能。

## 2. 设计决策

### 为什么选择 SSE 而不是 WebSocket 进行流式响应？

**选择 SSE (Server-Sent Events) 的理由：**
1. **单向通信足够**：Agent 响应是单向的（服务器推送到客户端），无需客户端到服务器的双向通信。
2. **简单易用**：SSE 基于 HTTP，无需额外协议，前端使用 EventSource API 即可接收。
3. **自动重连**：SSE 内置重连机制，连接断开时会自动尝试重新连接。
4. **HTTP 兼容**：与现有 HTTP 基础设施（负载均衡、认证、CORS）完全兼容。

**与 WebSocket 对比：**
- **WebSocket**：双向全双工通信，适合实时聊天应用（如 Slack），但需要额外协议和更复杂的实现。
- **SSE**：单向服务器推送，适合通知、日志流、AI 响应流式传输。

**决策**：对于 AI Agent 的流式响应，SSE 在简单性和功能完整性之间提供了最佳平衡。

### 为什么选择 Streamlit 而不是 React/Vue？

**选择 Streamlit 的理由：**
1. **开发速度极快**：Python 脚本直接生成 Web 应用，无需前端框架知识。
2. **内置组件丰富**：聊天组件、文件上传器、侧边栏等常用 UI 元素开箱即用。
3. **状态管理简单**：基于 session_state 的状态管理，无需复杂的状态库。
4. **数据科学友好**：与 Python 数据科学生态系统无缝集成。

**缺点**：
- **性能限制**：每次交互都会重新运行整个脚本，不适合超大型应用。
- **定制性有限**：相比 React，UI 定制能力较弱。
- **并发限制**：Streamlit 的架构对高并发支持有限。

**决策**：对于 MVP 项目，快速原型和简洁实现优先，Streamlit 是最佳选择。

### FastAPI 路由组织模式

采用模块化路由设计：
```
backend/app/routers/
├── chat.py      # 聊天相关端点
├── upload.py    # 文件上传
├── skills.py    # 技能管理
└── memory.py    # 记忆查询
```

**优点**：
- **关注点分离**：每个路由模块处理单一领域。
- **易于维护**：路由更改仅影响单个模块。
- **可测试性**：可以独立测试每个路由模块。

## 3. 实现原理

### 3.1 FastAPI SSE 流式响应

```python
@router.post("/stream")
async def chat_stream(request: ChatRequest):
    async def event_generator():
        result = agent.invoke(input_text=request.message, session_id=session_id)
        response_text = result.get("response", "")
        
        # 分块发送
        for i in range(0, len(response_text), chunk_size):
            chunk = response_text[i:i + chunk_size]
            data = {"chunk": chunk, "done": False}
            yield f"data: {json.dumps(data)}\n\n"
        
        # 发送完成信号
        data = {"chunk": "", "done": True, "tool_calls": result.get("tool_calls", [])}
        yield f"data: {json.dumps(data)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )
```

**关键点**：
- **媒体类型**：`text/event-stream` 告知客户端这是 SSE 流。
- **数据格式**：每行以 `data: ` 开头，以两个换行符结束。
- **保持连接**：`Connection: keep-alive` 保持 HTTP 连接开放。

### 3.2 Streamlit 会话状态管理

```python
# 初始化 session state
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# 使用 session state
st.session_state.chat_history.append({
    "user": prompt,
    "assistant": response,
    "tool_calls": tool_calls
})
```

**Streamlit 状态机制**：
- **基于会话**：每个浏览器会话有独立的状态。
- **脚本重运行**：每次交互都会重新运行整个脚本，但 session_state 保持不变。
- **序列化限制**：存储在 session_state 中的对象必须可序列化。

### 3.3 CORS 配置

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**安全考虑**：
- **限制源**：仅允许前端运行的域名（localhost:8501）。
- **生产环境**：应配置实际域名，避免使用通配符。

### 3.4 文件上传处理

**后端处理流程**：
1. **大小验证**：检查文件是否超过配置限制。
2. **类型验证**：验证文件扩展名是否在白名单中。
3. **路径安全**：使用沙箱解析路径，防止目录遍历。
4. **保存文件**：写入沙箱工作目录。

**前端限制**：
- Streamlit 文件上传器返回 BytesIO 对象，需要转换为后端期望的格式。
- 实际实现需要 multipart/form-data 编码和分块上传支持。

## 4. 替代方案对比

### 流式传输方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **SSE（已选）** | 简单，HTTP 原生，自动重连 | 单向，不支持二进制数据 | 文本流，服务器推送 |
| **WebSocket** | 双向，支持二进制，低延迟 | 复杂，需要额外协议 | 实时聊天，游戏 |
| **长轮询** | 兼容性极好 | 高延迟，服务器压力大 | 老旧浏览器支持 |
| **HTTP/2 Server Push** | 性能好，多路复用 | 实现复杂，浏览器支持一般 | 静态资源推送 |

### 前端框架方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **Streamlit（已选）** | 开发快，Python 全栈，组件丰富 | 性能限制，定制性弱 | 数据科学应用，MVP |
| **React + FastAPI** | 性能好，生态丰富，高度定制 | 学习曲线陡，需要 JS 技能 | 生产级 Web 应用 |
| **Vue.js** | 渐进式，易上手，文档好 | 生态相对较小 | 中小型应用 |
| **Gradio** | 更简单的 AI 界面 | 定制性极弱，功能有限 | 演示和原型 |

### API 认证方案

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **Bearer Token** | 简单，标准，易于实现 | 令牌管理，需要 HTTPS | 内部 API，简单认证 |
| **JWT** | 无状态，可自包含信息 | 令牌撤销复杂，安全性依赖实现 | 分布式系统 |
| **OAuth 2.0** | 行业标准，支持第三方 | 复杂，过度设计 | 公开 API，第三方集成 |
| **API Key** | 极简单，易于理解 | 安全性低，难以轮换 | 机器对机器通信 |

## 5. 踩坑记录

### 问题1：Streamlit 文件上传器与 FastAPI 期望格式不匹配
**问题**：Streamlit 的 `st.file_uploader` 返回 BytesIO 对象，而 FastAPI 期望 `UploadFile` 对象。
**解决**：在前端代码中模拟上传，实际实现需要转换或使用直接的多部分表单提交。

### 问题2：SSE 流式响应在 Streamlit 中集成复杂
**问题**：Streamlit 没有内置的 EventSource 支持，需要自定义组件或使用 JavaScript。
**解决**：暂时使用非流式响应，流式端点作为备用。

### 问题3：CORS 预检请求处理
**问题**：浏览器发送 OPTIONS 预检请求，需要正确响应。
**解决**：FastAPI CORSMiddleware 自动处理 OPTIONS 请求。

### 问题4：session_state 的持久化
**问题**：Streamlit 应用重启后 session_state 丢失。
**解决**：将会话 ID 存储在 URL 参数或本地存储中，或使用外部存储（数据库）。

## 6. 验证结果

**API 端点验证**：
- [x] `POST /chat`：非流式聊天响应正常
- [x] `POST /chat/stream`：SSE 流式端点可访问（模拟）
- [x] `POST /upload`：文件上传端点结构就绪
- [x] `GET /skills`：返回技能列表
- [x] `GET /memory/{session_id}`：返回会话记忆
- [x] `DELETE /memory/{session_id}`：清除会话记忆

**前端功能验证**：
- [x] 聊天界面：显示历史消息，发送新消息
- [x] 会话管理：新建会话，清空聊天
- [x] 技能选择：显示技能列表，选择技能
- [x] 文件上传：界面组件就绪（功能需后端配合）
- [x] 记忆查询：查看会话记忆

**集成验证**：
- [x] 前后端通信：CORS 配置正确
- [x] 会话一致性：前后端使用相同 session_id
- [ ] 端到端流程：完整的上传-处理-响应流程（待完整测试）

## 7. 参考资料

- [FastAPI 官方文档](https://fastapi.tiangolo.com/)
- [Streamlit 文档](https://docs.streamlit.io/)
- [Server-Sent Events 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html)
- [CORS 详解](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [RESTful API 设计最佳实践](https://restfulapi.net/)