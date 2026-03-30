import json
import os
from datetime import datetime

QUEUE_FILE = "/root/code/24hour/task_queue.json"

class TaskQueue:
    def __init__(self, file_path=QUEUE_FILE):
        self.file_path = file_path
        if not os.path.exists(self.file_path):
            with open(self.file_path, "w") as f:
                json.dump([], f)

    def load_queue(self):
        with open(self.file_path, "r") as f:
            return json.load(f)

    def save_queue(self, q):
        with open(self.file_path, "w") as f:
            json.dump(q, f, indent=4, ensure_ascii=False)

    def push_task(self, task_description, priority="normal"):
        q = self.load_queue()
        q.append({
            "task": task_description,
            "status": "pending",
            "priority": priority,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "started_at": None,
            "finished_at": None,
            "logs": [],
            "result": None,
            "user_messages": []
        })
        self.save_queue(q)

    def get_next_task(self):
        q = self.load_queue()
        for i, item in enumerate(q):
            if item["status"] == "pending":
                return item, i
        return None, -1

    def mark_task_running(self, index):
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index]["status"] = "running"
            q[index]["started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.save_queue(q)

    def append_log(self, index, role, content):
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index].setdefault("logs", []).append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "role": role,
                "content": content[:500]
            })
            self.save_queue(q)

    def add_user_message(self, index, message):
        """用户通过 Web 发送的交互消息"""
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index].setdefault("user_messages", []).append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "content": message
            })
            self.save_queue(q)

    def get_pending_user_messages(self, index):
        """获取并清空待读取的用户消息"""
        q = self.load_queue()
        if 0 <= index < len(q):
            msgs = q[index].get("user_messages", [])
            if msgs:
                q[index]["user_messages"] = []
                self.save_queue(q)
            return msgs
        return []

    def mark_task_done(self, index, result):
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index]["status"] = "completed"
            q[index]["result"] = result
            q[index]["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.save_queue(q)

    def mark_task_failed(self, index, reason):
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index]["status"] = "failed"
            q[index]["reason"] = reason
            q[index]["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.save_queue(q)

    def reopen_task(self, index):
        """将已完成/已失败的任务重新设为 pending，让 agent 带着历史上下文继续处理"""
        q = self.load_queue()
        if 0 <= index < len(q):
            q[index]["status"] = "pending"
            q[index]["finished_at"] = None
            self.save_queue(q)
