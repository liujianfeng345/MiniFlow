# auto_cleanup_hours 配置详解 - 2026-04-08

## 1. 任务概述
回答用户问题：如何配置 `auto_cleanup_hours` 字段实现沙箱数据的自动清理。

## 2. 设计决策

### 为什么沙箱需要自动清理机制？
- **资源管理**：每个会话创建独立工作目录，长期运行会累积大量临时文件
- **磁盘空间优化**：自动清理过期会话，避免磁盘空间被占满
- **隐私安全**：敏感数据不应永久保留，需要自动清理策略
- **运维简化**：无需手动清理，降低维护成本

### 为什么选择基于时间的清理策略？
- **简单直观**：用户容易理解“N小时后清理”的概念
- **实现简单**：只需记录最后访问时间，计算时间差即可
- **可预测性**：清理时间点明确，便于调试和监控

### 替代方案对比
| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **基于时间（已选）** | 简单、可预测、实现成本低 | 可能清理仍需使用的会话 | 大多数临时工作空间场景 |
| **基于磁盘使用量** | 精准控制磁盘空间 | 实现复杂、需要实时监控 | 磁盘空间严格限制的环境 |
| **基于会话数量** | 控制并发会话数 | 不直接解决磁盘空间问题 | 并发控制优先的场景 |
| **手动清理** | 完全控制、不会误删 | 运维负担重、易忘记 | 数据极其敏感的场景 |

## 3. 实现原理

### 3.1 配置加载流程
```mermaid
graph LR
    A[config.yaml] --> B[load_config]
    B --> C[SandboxConfig]
    C --> D[LocalSandbox.__init__]
    D --> E[self.config.sandbox.local]
```

### 3.2 核心代码解析
`backend/sandbox/local_sandbox.py:233-243`：
```python
def __exit__(self, exc_type, exc_val, exc_tb):
    # 可选：自动清理（基于配置）
    # 检查配置中是否有自动清理设置
    auto_clean = None
    if hasattr(self.config.sandbox, "local") and isinstance(
        self.config.sandbox.local, dict
    ):
        auto_clean = self.config.sandbox.local.get("auto_cleanup_hours")
    if auto_clean:
        self.cleanup(max_age_hours=auto_clean)
```

**关键点**：
1. **触发时机**：在 `__exit__` 方法中调用，即沙箱上下文管理器退出时
2. **条件检查**：仅当配置中存在 `auto_cleanup_hours` 且为有效值时执行
3. **清理逻辑**：调用 `self.cleanup(max_age_hours=auto_clean)`，基于最后访问时间判断

### 3.3 清理算法详解
`cleanup` 方法（同文件第158-179行）：
```python
def cleanup(self, max_age_hours: Optional[int] = None, force: bool = False):
    if max_age_hours:
        # 基于年龄的清理
        last_accessed = datetime.fromisoformat(self.session_info["last_accessed"])
        age_hours = (datetime.now() - last_accessed).total_seconds() / 3600
        
        if age_hours > max_age_hours:
            if self.session_dir.exists():
                shutil.rmtree(self.session_dir)
                print(f"沙箱已清理（年龄 {age_hours:.1f} 小时）: {self.session_id}")
```

**算法步骤**：
1. 从会话信息读取 `last_accessed`（最后访问时间）
2. 计算当前时间与最后访问时间的时间差（小时）
3. 如果时间差超过 `max_age_hours`，则删除整个会话目录
4. 使用 `shutil.rmtree` 递归删除，确保彻底清理

### 3.4 数据流图
```
用户请求 → 创建沙箱会话 → 执行操作 → 更新最后访问时间
    ↓
会话结束 → 检查 auto_cleanup_hours → [是] → 计算年龄 → [超时] → 清理目录
    ↓                                     ↓
    [否]                               [未超时]
    ↓                                     ↓
保留目录                              保留目录
```

## 4. 配置示例与验证

### 4.1 完整配置示例
```yaml
sandbox:
  mode: "local"
  workspace_root: "./workspace"
  local:
    timeout_seconds: 30
    memory_limit_mb: 512
    auto_cleanup_hours: 24     # 24小时后自动清理
    # auto_cleanup_hours: 0.5  # 30分钟后自动清理
    # auto_cleanup_hours: 168  # 一周后自动清理
```

### 4.2 配置验证方法
```python
# 验证配置是否正确加载
from backend.config.config import load_config

config = load_config()
print(config.sandbox.local.get("auto_cleanup_hours"))  # 应输出配置的值

# 测试清理功能
from backend.sandbox.local_sandbox import LocalSandbox

with LocalSandbox("test_session") as sandbox:
    sandbox.write_file("test.txt", "hello")
    # 退出上下文管理器后，如果超过配置时间，会自动清理
```

### 4.3 不同场景的配置建议
| 使用场景 | 推荐值 | 理由 |
|----------|--------|------|
| **开发测试** | 2-4 小时 | 快速迭代，不需要长期保留 |
| **生产环境** | 24-72 小时 | 平衡资源使用和用户可能需要的时间 |
| **敏感数据处理** | 1-2 小时 | 快速清理，减少安全风险 |
| **长期任务** | 168 小时（一周）| 复杂任务可能需要长时间运行 |

## 5. 高级用法与扩展

### 5.1 批量清理所有会话
除了自动清理，还可以手动调用批量清理：
```python
from backend.sandbox.local_sandbox import LocalSandbox

# 清理所有超过24小时的会话
LocalSandbox.cleanup_all(max_age_hours=24)
```

### 5.2 定时清理任务
创建定时任务，定期清理所有过期会话：
```python
# cleanup_scheduler.py
import schedule
import time
from backend.sandbox.local_sandbox import LocalSandbox

def daily_cleanup():
    """每天凌晨2点清理所有超过24小时的会话"""
    LocalSandbox.cleanup_all(max_age_hours=24)
    print(f"[{time.ctime()}] 完成沙箱自动清理")

# 每天2:00执行
schedule.every().day.at("02:00").do(daily_cleanup)

while True:
    schedule.run_pending()
    time.sleep(60)
```

### 5.3 监控与日志
```python
# 在 cleanup 方法中添加监控点
def cleanup(self, max_age_hours: Optional[int] = None, force: bool = False):
    if max_age_hours and age_hours > max_age_hours:
        # 记录清理事件
        import logging
        logger = logging.getLogger("sandbox")
        logger.info(f"清理沙箱 {self.session_id}，年龄 {age_hours:.1f} 小时")
        
        # 记录磁盘空间变化
        import shutil
        total, used, free = shutil.disk_usage(self.session_dir)
        logger.info(f"磁盘使用情况：{used/(1024**3):.1f}GB/{total/(1024**3):.1f}GB")
        
        shutil.rmtree(self.session_dir)
```

## 6. 踩坑记录

### 6.1 时间计算精度问题
**问题**：使用 `datetime.now()` 计算时间差，可能受系统时钟调整影响
**解决方案**：使用 `time.time()` 获取时间戳进行计算，精度更高

### 6.2 目录删除权限问题
**问题**：`shutil.rmtree` 可能因文件权限或锁导致删除失败
**解决方案**：添加异常处理，记录失败原因
```python
try:
    shutil.rmtree(self.session_dir)
except PermissionError as e:
    logger.error(f"权限不足无法删除 {self.session_dir}: {e}")
except OSError as e:
    logger.error(f"删除失败 {self.session_dir}: {e}")
```

### 6.3 并发访问竞争条件
**问题**：自动清理时用户可能仍在访问会话目录
**解决方案**：使用文件锁或标志文件，标记正在清理的目录
```python
# 创建清理标志文件
lock_file = self.session_dir / ".cleaning.lock"
with open(lock_file, "w") as f:
    f.write("cleaning")
try:
    shutil.rmtree(self.session_dir)
finally:
    lock_file.unlink(missing_ok=True)
```

## 7. 性能与安全考虑

### 7.1 性能优化
- **延迟清理**：不在每次会话结束时立即检查，避免影响响应时间
- **批量操作**：使用 `cleanup_all` 一次性处理多个目录，减少IO操作
- **异步执行**：将清理任务放到后台线程执行

### 7.2 安全加固
- **权限检查**：确保只有沙箱进程有权删除目录
- **路径验证**：双重验证删除路径在 workspace_root 内
- **备份机制**：重要数据可先压缩备份再删除

## 8. 参考资料
- [Python shutil 模块文档](https://docs.python.org/3/library/shutil.html)
- [datetime 时间计算最佳实践](https://docs.python.org/3/library/datetime.html)
- [文件系统操作安全指南](https://docs.python.org/3/library/os.path.html)
- [MiniFlow 沙箱设计文档](mini-flow.md#沙箱设计)

## 9. 总结
`auto_cleanup_hours` 是一个简单但实用的配置项，通过时间驱动的方式自动管理沙箱资源。它的设计体现了 MiniFlow 的"配置驱动"理念，用户无需修改代码即可调整清理策略。在实际使用中，建议根据具体场景调整清理时间，并考虑结合定时任务实现更完善的资源管理。