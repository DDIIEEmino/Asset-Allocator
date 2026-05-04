# SubAgentQueue 使用指南

## 概述

`SubAgentQueue` 是一个子 agents 串行执行队列，用于避免并发请求过多触发 API rate limit。

## 核心特性

- **串行执行**：一次最多启动 2 个子 agents
- **批次控制**：自动控制批次间延迟（默认 5 秒）
- **状态监控**：实时监控子 agents 运行状态
- **结果收集**：自动收集所有子 agents 的执行结果

## 安装

无需额外安装，Python 3.7+ 即可使用。

## 基本使用

### 1. 创建队列

```python
from subagent_queue import SubAgentQueue

# 创建队列，最多 2 个并发，批次间延迟 5 秒
queue = SubAgentQueue(max_concurrent=2, batch_delay=5.0)
```

### 2. 添加任务

```python
# 添加任务到队列
tasks = [
    {'label': '市场研究', 'task': '分析当前宏观经济环境'},
    {'label': '基金筛选', 'task': '筛选优质基金'},
    {'label': '风险评估', 'task': '评估组合风险'},
    {'label': '收益测算', 'task': '计算预期收益'},
]

for task in tasks:
    queue.add_task(**task)
```

### 3. 处理所有任务

```python
# 处理队列中的所有任务
results = queue.process_all()

# results 包含所有子 agents 的结果
for result in results:
    print(f"{result['label']}: {result['status']}")
```

## 完整示例

```python
from subagent_queue import SubAgentQueue

def main():
    # 创建队列
    queue = SubAgentQueue(max_concurrent=2, batch_delay=5.0)

    # 添加任务
    tasks = [
        {'label': '市场研究', 'task': '分析当前宏观经济环境'},
        {'label': '基金筛选', 'task': '筛选优质基金'},
        {'label': '风险评估', 'task': '评估组合风险'},
        {'label': '收益测算', 'task': '计算预期收益'},
    ]

    for task in tasks:
        queue.add_task(**task)

    # 处理所有任务
    results = queue.process_all()

    # 打印结果
    print("\n" + "="*60)
    print("Final Results:")
    print("="*60)
    for result in results:
        print(f"✅ {result['label']}: {result['status']}")

if __name__ == "__main__":
    main()
```

## 在 OpenClaw Skill 中使用

### 在 asset-allocator skill 中

在 `SKILL.md` 中已经添加了详细的说明，参考：

```markdown
## 并发执行控制（CRITICAL - 避免API速率限制）

### ⚠️ 问题背景
OpenClaw 的子 agents 默认会并发启动多个子代理，导致：
1. **API 速率限制**：短时间内大量并发请求触发 rate limit
2. **资源竞争**：多个子 agents 同时访问网络、文件系统
3. **成本增加**：不必要的重复计算

### ✅ 解决方案：串行执行

**规则：一次最多启动 1-2 个子 agents**
```

### 实际调用示例

```python
# 在主 skill 中串行启动子 agents
def run_subagents_serially(tasks):
    """串行执行子 agents，一次最多启动 2 个"""
    results = []
    batch_size = 2  # 一次最多启动 2 个

    for i in range(0, len(tasks), batch_size):
        batch = tasks[i:i + batch_size]

        # 启动当前批次的子 agents
        for task in batch:
            subagent = sessions_spawn(
                task=task['task'],
                label=task['label'],
                runtime='subagent',
                mode='run',
                timeoutSeconds=300  # 5分钟超时
            )
            results.append(subagent)
            time.sleep(10)  # 等待 10 秒再启动下一个

        # 等待当前批次完成
        for subagent in results[-len(batch):]:
            poll_result = process(
                action='poll',
                sessionId=subagent['sessionId'],
                timeout=10000
            )
            # 收集结果

    return aggregate_results(results)
```

## 参数说明

### SubAgentQueue 构造函数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_concurrent` | int | 2 | 最大并发数（子 agents） |
| `batch_delay` | float | 5.0 | 批次间延迟（秒） |

### 添加任务

| 参数 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `label` | str | 是 | 任务标签（用于日志和结果标识） |
| `task` | str | 是 | 任务描述 |
| `**kwargs` | dict | 否 | 传递给 sessions_spawn 的其他参数 |

## 输出格式

### 结果格式

```python
{
    'label': '任务标签',
    'sessionId': '会话ID',
    'status': 'completed' | 'failed',
    'timestamp': '2026-03-28T10:00:00'
}
```

### 日志输出

```
============================================================
SubAgentQueue: Processing 5 tasks (max 2 concurrent)
============================================================

[START] 任务1
        Task: 测试任务1
        Session ID: mock_任务1
        Running...

[START] 任务2
        Task: 测试任务2
        Session ID: mock_任务2
        Running...

⏸️  Pausing 2.0s before next batch...

⏳ Waiting for 2 active sessions to complete...
[DONE] 任务1
[DONE] 任务2

[START] 任务3
...
```

## 最佳实践

### 1. 设置合理的延迟

- **批次间延迟**：5-10 秒，避免 API rate limit
- **轮询间隔**：2-5 秒，平衡响应速度和资源使用

### 2. 设置超时

```python
subagent = sessions_spawn(
    task=task['task'],
    runtime='subagent',
    mode='run',
    timeoutSeconds=300  # 5分钟超时
)
```

### 3. 监控进度

```python
# 定期检查活跃会话
while active_sessions:
    status = process(action='poll', sessionId=session_id)
    if status:
        break
    time.sleep(2)
```

### 4. 错误处理

```python
try:
    subagent = sessions_spawn(...)
except Exception as e:
    print(f"Failed to spawn subagent: {e}")
    continue
```

## 测试

运行测试脚本：

```bash
python scripts/test_queue.py
```

## 注意事项

1. **串行执行**：确保使用串行队列，不要直接使用 `sessions_spawn` 并发调用
2. **延迟设置**：根据 API rate limit 调整 `batch_delay`
3. **超时设置**：设置合理的 `timeoutSeconds`，避免无限等待
4. **结果收集**：确保收集所有子 agents 的结果，不要遗漏

## 性能影响

### 优点

- ✅ 避免触发 API rate limit
- ✅ 减少资源竞争
- ✅ 更稳定的执行
- ✅ 更低的成本

### 缺点

- ⚠️ 执行速度较慢（串行执行）
- ⚠️ 总体耗时增加（批量间延迟）

### 适用场景

- **适合**：需要调用外部 API 的任务、大量网络请求的任务
- **不适合**：完全独立的任务（可以使用并行）

## 常见问题

### Q: 为什么选择 2 个并发？

A: 根据实际测试，2 个并发既能保证效率，又能避免触发大多数 API rate limit。

### Q: 如何调整延迟时间？

A: 根据你的 API provider 的 rate limit 调整。如果仍然触发 rate limit，增加延迟时间。

### Q: 可以使用并行执行吗？

A: 可以，但需要根据 API rate limit 调整并发数和延迟时间。通常串行执行更稳定。

## 更新日志

### v1.0.0 (2026-03-28)

- 初始版本
- 支持串行执行队列
- 支持批次控制
- 支持状态监控
