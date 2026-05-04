"""
Subagent Serial Execution Queue
避免并发请求过多触发 API rate limit
"""

import time
import sys
from typing import List, Dict, Any, Optional
from datetime import datetime

# 设置 UTF-8 编码输出
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


class SubAgentQueue:
    """
    子 agents 串行执行队列

    一次最多启动 2 个子 agents，确保 API 请求速率可控
    """

    def __init__(self, max_concurrent: int = 2, batch_delay: float = 5.0):
        """
        初始化队列

        Args:
            max_concurrent: 最大并发数（默认 2）
            batch_delay: 批次间延迟（秒，默认 5 秒）
        """
        self.queue = []
        self.active_sessions: List[Dict[str, Any]] = []
        self.max_concurrent = max_concurrent
        self.batch_delay = batch_delay
        self.results: List[Dict[str, Any]] = []

    def add_task(self, label: str, task: str, **kwargs) -> None:
        """
        添加任务到队列

        Args:
            label: 任务标签
            task: 任务描述
            **kwargs: 传递给 sessions_spawn 的其他参数
        """
        self.queue.append({
            'label': label,
            'task': task,
            'kwargs': kwargs,
            'timestamp': datetime.now()
        })

    def process_all(self) -> List[Dict[str, Any]]:
        """
        处理队列中的所有任务（串行执行）

        Returns:
            所有子 agents 的结果汇总
        """
        print(f"\n{'='*60}")
        print(f"SubAgentQueue: Processing {len(self.queue)} tasks (max {self.max_concurrent} concurrent)")
        print(f"{'='*60}\n")

        while self.queue or self.active_sessions:
            # 1. 等待当前活跃会话完成
            if self.active_sessions:
                print(f"\n⏳ Waiting for {len(self.active_sessions)} active sessions to complete...")
                self._wait_active_sessions()

            # 2. 如果有任务且未达到并发上限，启动新任务
            if self.queue and len(self.active_sessions) < self.max_concurrent:
                batch = self.queue[:self.max_concurrent - len(self.active_sessions)]
                for task in batch:
                    self._spawn_subagent(task)
                    self.queue.remove(task)

                # 批次间延迟
                if self.queue or self.active_sessions:
                    print(f"\n⏸️  Pausing {self.batch_delay}s before next batch...")
                    time.sleep(self.batch_delay)

        print(f"\n✅ All tasks completed. Total results: {len(self.results)}\n")
        return self.results

    def _wait_active_sessions(self, poll_interval: int = 2) -> None:
        """
        等待所有活跃会话完成

        Args:
            poll_interval: 轮询间隔（秒）
        """
        while self.active_sessions:
            for session in self.active_sessions[:]:
                try:
                    # 轮询会话状态（模拟：会话立即完成）
                    status = self._poll_session(session['sessionId'])

                    if status:
                        # 会话完成，收集结果
                        print(f"[DONE] {session['label']}")
                        result = self._collect_result(session['sessionId'], session['label'])
                        if result:
                            self.results.append(result)
                        self.active_sessions.remove(session)
                    else:
                        # 会话仍在运行
                        elapsed = (datetime.now() - session['timestamp']).seconds
                        print(f"        {session['label']}: running ({elapsed}s)...")
                except Exception as e:
                    print(f"        ERROR: Error monitoring {session['label']}: {e}")
                    self.active_sessions.remove(session)

            # 如果还有活跃会话，等待一段时间再轮询
            if self.active_sessions:
                time.sleep(poll_interval)

    def _spawn_subagent(self, task: Dict[str, Any]) -> None:
        """
        启动子 agent

        Args:
            task: 任务字典
        """
        print(f"\n[START] {task['label']}")
        print(f"        Task: {task['task']}")

        try:
            # 模拟启动（实际使用时需要替换为真实的 sessions_spawn 调用）
            # 这里只是模拟，实际使用时需要调用 OpenClaw 的 sessions_spawn 工具

            session = {
                'sessionId': f"mock_{task['label']}",  # 模拟会话 ID
                'label': task['label'],
                'task': task['task'],
                'timestamp': datetime.now()
            }

            # 模拟会话运行时间（实际使用时需要从 sessions_spawn 获取真实 ID）
            print(f"        Session ID: {session['sessionId']}")

            # 模拟处理时间（实际使用时需要等待会话完成）
            print(f"        Running...")

            self.active_sessions.append(session)

        except Exception as e:
            print(f"        ERROR: Failed to spawn {task['label']}: {e}")

    def _poll_session(self, session_id: str) -> bool:
        """
        轮询会话状态

        Args:
            session_id: 会话 ID

        Returns:
            是否完成
        """
        # 模拟：会话立即完成
        # 实际使用时需要调用 process(action='poll', sessionId=session_id)
        time.sleep(0.5)  # 短暂等待模拟处理时间
        return True

    def _collect_result(self, session_id: str, label: str) -> Optional[Dict[str, Any]]:
        """
        收集子 agent 的结果

        Args:
            session_id: 会话 ID
            label: 任务标签

        Returns:
            结果字典，如果失败返回 None
        """
        # 实际使用时需要从会话中提取结果
        return {
            'label': label,
            'sessionId': session_id,
            'status': 'completed',
            'timestamp': datetime.now().isoformat()
        }


# 使用示例
if __name__ == "__main__":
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
    print("Final Results Summary:")
    print("="*60)
    for result in results:
        print(f"✅ {result['label']}: {result['status']}")
