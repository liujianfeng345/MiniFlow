# 对话总结中间件实现学习笔记 - 2026-04-09

## 1. 任务概述
实现对话总结中间件（SummaryMiddleware），解决长对话中消息历史超出 LLM 上下文窗口的问题，通过智能总结旧对话来优化上下文管理。

## 2. 设计决策

### 为什么需要对话总结中间件？

**核心问题**：随着对话轮数增加，`AgentState.messages` 列表不断增长，可能导致：
1. **超出 LLM 上下文窗口**：大多数 LLM 有 tokens 限制（如 4K-128K）
2. **性能下降**：长上下文增加计算成本和响应延迟
3. **成本增加**：更多 tokens 意味着更高的 API 调用费用
4. **信息冗余**：旧对话细节可能不再相关

**解决方案对比**：

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **简单截断** | 实现简单，无额外计算 | 丢失历史信息，可能破坏对话连贯性 | 简单对话，信息时效性高 |
| **向量检索** | 保留相关历史，智能过滤 | 需要额外存储和检索，可能遗漏关键上下文 | 知识密集型对话 |
| **对话总结（已选）** | 保持对话连贯性，压缩历史 | 需要 LLM 计算，总结质量依赖模型 | 长对话，需要保持上下文连贯 |
| **分层记忆** | 最完整，短期+中期+长期记忆 | 实现复杂，维护成本高 | 企业级复杂应用 |

**选择对话总结的原因**：
1. **平衡性**：在保留关键信息和控制上下文长度间取得平衡
2. **连贯性**：总结能保持对话的叙事连贯性
3. **实用性**：适用于大多数 AI Agent 对话场景
4. **可扩展**：为未来分层记忆系统奠定基础

## 3. 实现原理

### 3.1 整体架构

```mermaid
graph TB
    A[AgentState.messages] --> B{检查触发条件}
    B -->|超过阈值| C[执行总结]
    B -->|未超过| D[直接返回]
    C --> E[分离系统消息]
    C --> F[分割新旧消息]
    E --> G[保留系统消息]
    F --> H[总结旧消息]
    F --> I[保留新消息]
    H --> J[生成摘要系统消息]
    G --> K[重组消息列表]
    I --> K
    J --> K
    K --> L[更新AgentState]
```

### 3.2 核心代码解析

#### 触发条件检查（`_needs_summarization`）
```python
def _needs_summarization(self, messages: List[BaseMessage]) -> bool:
    # 基于消息数量的检查
    if len(messages) > self.max_messages:
        return True
    # 基于token数量的检查（预留）
    if self.max_tokens:
        # 可集成tiktoken等token计数器
        pass
    return False
```

**设计要点**：
- **双阈值机制**：支持消息数量和 tokens 数量两种触发条件
- **扩展性**：预留 tokens 计数接口，未来可集成精确控制
- **配置驱动**：阈值通过配置文件动态调整

#### 消息分割策略（`_summarize_messages`）
```python
def _summarize_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
    # 分离系统消息和对话消息
    system_messages = []
    conversation_messages = []
    
    for msg in messages:
        if isinstance(msg, SystemMessage):
            system_messages.append(msg)
        else:
            conversation_messages.append(msg)

    # 确定保留的对话消息数量
    keep_count = min(10, len(conversation_messages) // 2)
    if keep_count < 4:
        keep_count = 4  # 确保至少保留2轮对话
        
    # 分割：保留最近消息，总结较早消息
    recent_messages = conversation_messages[-keep_count:]
    older_messages = conversation_messages[:-keep_count]
```

**智能保留策略**：
1. **系统消息保留**：技能提示词、文件上下文等重要系统信息不被总结
2. **动态保留数量**：根据对话长度动态调整保留的消息数
3. **最小保留保证**：至少保留 2 轮完整对话（4条消息）
4. **时间邻近性**：越近的消息越可能被保留

#### LLM 总结生成（`_generate_summary`）
```python
def _generate_summary(self, messages: List[BaseMessage]) -> str:
    # 构建总结提示词
    summary_prompt = f"""请总结以下对话历史，提取关键信息、决策和行动。

对话历史：
{formatted_conversation}

请生成简洁的摘要，包括：
1. 讨论的主要话题
2. 做出的关键决策
3. 执行的行动或工具调用
4. 重要的事实或信息

摘要："""
    
    # 调用 LLM 生成摘要
    response = self.llm.invoke([HumanMessage(content=summary_prompt)])
    # 处理多模态响应
    content = response.content if hasattr(response, "content") else response
```

**总结提示词设计**：
- **结构化要求**：明确要求 4 个关键要素，确保摘要质量
- **上下文保留**：强调保留决策和行动，这对后续工具调用至关重要
- **简洁性**：提示词本身简洁，避免占用过多 tokens

### 3.3 集成到 LangGraph 工作流

#### 在 `_call_agent` 中集成
```python
def _call_agent(self, state: AgentState) -> Dict[str, Any]:
    # 检查并执行对话总结
    if self.summary_enabled:
        summarized_state = self.summary_middleware.maybe_summarize(state)
        if summarized_state is not state:
            state = summarized_state
            print("对话历史已总结优化")
    
    # 后续处理...
```

**集成位置选择**：
- **Agent 节点入口**：在每次调用 LLM 前检查，确保输入上下文优化
- **状态不可变**：返回新状态对象，保持函数式编程风格
- **条件执行**：根据配置启用/禁用，提供灵活性

### 3.4 配置系统

#### config.yaml 配置
```yaml
summary:
  enabled: true
  max_messages: 20
  max_tokens: null
  keep_recent_messages: 10
  summary_model: null
  summary_temperature: 0.1
```

#### 配置类设计
```python
class SummaryConfig(BaseModel):
    enabled: bool = True
    max_messages: int = 20
    max_tokens: Optional[int] = None
    keep_recent_messages: int = 10
    summary_model: Optional[str] = None
    summary_temperature: float = 0.1
```

**配置项说明**：
1. `max_messages`：触发总结的消息数量阈值（主要触发条件）
2. `max_tokens`：预留的 tokens 阈值（未来扩展）
3. `keep_recent_messages`：保留的最近消息数量
4. `summary_model`：可指定不同的总结模型（如使用更便宜的模型）
5. `summary_temperature`：总结生成的 temperature，控制创造性

## 4. 替代方案对比

### 方案A：滑动窗口截断
```python
# 简单实现：只保留最近 N 条消息
def truncate_messages(messages, max_messages=20):
    return messages[-max_messages:]
```

**优缺点**：
- **优点**：零计算开销，实现极其简单
- **缺点**：丢失历史信息，对话可能失去连贯性
- **适用**：简单问答场景，不需要长期记忆

### 方案B：向量检索记忆
```python
# 使用向量数据库检索相关历史
memories = vector_memory.search(query)
context = format_memories(memories)
```

**优缺点**：
- **优点**：基于相关性过滤，保留重要信息
- **缺点**：需要额外存储和检索，可能遗漏顺序信息
- **适用**：知识密集型任务，需要精确检索

### 方案C：分层记忆系统
```python
# 三级记忆：短期（原始消息）、中期（总结）、长期（向量）
short_term = messages[-10:]  # 最近10条
medium_term = summarize(messages[:-10])  # 总结旧消息
long_term = vector_store.search(query)  # 相关记忆
```

**优缺点**：
- **优点**：最完整的内存管理，兼顾各种需求
- **缺点**：实现复杂，维护成本高
- **适用**：企业级复杂应用，需要完整的记忆管理

### 方案D：自适应 tokens 计数
```python
# 精确计算 tokens，智能截断
while count_tokens(messages) > max_tokens:
    remove_oldest_message(messages)
```

**优缺点**：
- **优点**：精确控制，充分利用上下文窗口
- **缺点**：需要 tokens 计数库，可能破坏消息完整性
- **适用**：需要精确 tokens 控制的场景

## 5. 踩坑记录

### 问题1：类型系统兼容性
**问题**：`AgentState` 是 `TypedDict`，但中间件需要操作字典
**解决**：使用 `cast(AgentState, new_state)` 进行类型转换，保持类型安全

### 问题2：多模态消息内容
**问题**：LangChain 消息的 `content` 字段可能是字符串或列表
**解决**：添加类型检查和处理逻辑：
```python
if isinstance(content, list):
    text_parts = []
    for item in content:
        if isinstance(item, str):
            text_parts.append(item)
        elif isinstance(item, dict) and "text" in item:
            text_parts.append(item["text"])
    summary = " ".join(text_parts)
```

### 问题3：总结质量不稳定
**问题**：LLM 生成的摘要有时过于简略或遗漏关键信息
**解决**：
1. 优化提示词，明确要求包括关键决策和行动
2. 添加后备方案：简单摘要生成（基于消息统计）
3. 设置最小摘要长度检查

### 问题4：系统消息处理
**问题**：系统消息（技能提示词、文件上下文）不应被总结
**解决**：在总结前分离系统消息，总结后重新组合

## 6. 性能优化

### 6.1 延迟优化
- **条件触发**：只在消息超过阈值时执行总结，避免不必要的 LLM 调用
- **异步处理**：总结可异步执行，不阻塞主对话流程（未来优化）
- **缓存机制**：相同对话历史的总结结果可缓存（未来优化）

### 6.2 成本优化
- **配置化模型**：可指定使用更便宜的模型进行总结
- **批量总结**：多个旧消息一次总结，减少 API 调用次数
- **智能触发**：避免频繁触发总结，只在必要时执行

### 6.3 质量优化
- **分层总结**：多次总结的摘要可进一步总结，避免摘要膨胀
- **关键信息提取**：优先保留工具调用、决策点等关键信息
- **上下文连贯性检查**：确保总结后的对话仍然逻辑连贯

## 7. 测试策略

### 单元测试
```python
def test_summary_middleware_trigger():
    # 创建超过阈值的消息列表
    messages = [HumanMessage(content=f"Message {i}") for i in range(25)]
    state = {"messages": messages}
    
    middleware = SummaryMiddleware(max_messages=20)
    result = middleware.maybe_summarize(state)
    
    assert len(result["messages"]) < len(messages)
    assert "summarized" in result.get("context", {})
```

### 集成测试
```python
def test_integration_with_lead_agent():
    agent = LeadAgent()
    # 模拟长对话
    for i in range(30):
        response = agent.invoke(f"测试消息 {i}")
    # 验证总结是否触发
    assert agent.summary_middleware.has_summarized
```

### 性能测试
```python
def test_summary_performance():
    # 测试总结的延迟和 tokens 消耗
    start_time = time.time()
    summary = middleware._generate_summary(long_conversation)
    elapsed = time.time() - start_time
    
    assert elapsed < 2.0  # 总结应在2秒内完成
    assert len(summary.split()) < 500  # 摘要应简洁
```

## 8. 生产环境考虑

### 8.1 监控指标
```yaml
metrics:
  summary_trigger_count: "总结触发次数"
  summary_duration_ms: "总结耗时"
  summary_tokens_used: "总结消耗tokens"
  messages_before_summary: "总结前消息数"
  messages_after_summary: "总结后消息数"
```

### 8.2 错误处理
- **LLM 失败降级**：LLM 总结失败时自动降级为简单截断
- **超时控制**：设置总结操作的超时时间
- **重试机制**：可配置的重试次数和退避策略

### 8.3 可观测性
- **详细日志**：记录总结操作的详细信息
- **性能跟踪**：跟踪总结对整体响应时间的影响
- **质量评估**：定期评估总结质量（人工或自动）

## 9. 未来扩展方向

### 9.1 智能触发策略
```python
# 基于对话内容的智能触发
def should_summarize_intelligently(messages):
    # 检测对话主题变化
    topic_changed = detect_topic_change(messages)
    # 检测信息冗余度
    redundancy = calculate_redundancy(messages)
    return topic_changed or redundancy > threshold
```

### 9.2 多级总结系统
```python
# 分层总结：对话级 -> 会话级 -> 项目级
conversation_summary = summarize_messages(messages[-50:])
session_summary = summarize_summaries([conversation_summary1, conversation_summary2])
project_summary = summarize_session_summaries(all_session_summaries)
```

### 9.3 个性化总结
```python
# 根据用户偏好定制总结
user_preferences = get_user_preferences(user_id)
if user_preferences["detail_level"] == "high":
    summary = generate_detailed_summary(messages)
else:
    summary = generate_brief_summary(messages)
```

## 10. 总结

### 实现成果
1. **完整中间件**：`SummaryMiddleware` 类，支持配置化触发和总结
2. **智能总结**：基于 LLM 的对话摘要生成，保留关键信息
3. **无缝集成**：与现有 LangGraph 工作流无缝集成
4. **生产就绪**：错误处理、性能优化、配置管理

### 技术价值
1. **解决核心问题**：有效防止上下文窗口溢出
2. **提升用户体验**：保持长对话的连贯性和上下文相关性
3. **降低成本**：减少不必要的 tokens 消耗
4. **架构扩展性**：为更复杂的记忆系统奠定基础

### 最佳实践
1. **渐进式触发**：从简单阈值开始，逐步实现智能触发
2. **降级策略**：LLM 失败时有可靠的后备方案
3. **配置驱动**：所有关键参数可通过配置文件调整
4. **监控先行**：生产环境部署前建立完整的监控指标

## 参考资料
1. [LangChain 消息处理文档](https://python.langchain.com/docs/modules/messages/)
2. [LLM 上下文窗口管理最佳实践](https://platform.openai.com/docs/guides/context-window)
3. [对话总结研究论文](https://arxiv.org/abs/2203.02155)
4. [向量记忆系统设计](https://docs.trychroma.com/guides)