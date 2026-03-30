from flask import Flask, request, jsonify, send_from_directory
from queue_manager import TaskQueue

app = Flask(__name__, static_folder="static")
queue = TaskQueue()

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    tasks = queue.load_queue()
    return jsonify(tasks)

@app.route("/api/tasks", methods=["POST"])
def add_task():
    data = request.json
    task_desc = data.get("task", "").strip()
    priority = data.get("priority", "normal")
    if not task_desc:
        return jsonify({"error": "Task description is required"}), 400
    queue.push_task(task_desc, priority)
    return jsonify({"message": "ok"})

@app.route("/api/tasks/<int:task_id>/message", methods=["POST"])
def send_message(task_id):
    """向任务发送交互消息（支持运行中、已完成、已失败的任务）"""
    data = request.json
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"error": "Message is required"}), 400

    tasks = queue.load_queue()
    if task_id < 0 or task_id >= len(tasks):
        return jsonify({"error": "Invalid task ID"}), 404

    status = tasks[task_id]["status"]

    if status == "running":
        # 正在运行 -> 直接插话，agent 会杀进程并带上下文重启
        queue.add_user_message(task_id, message)
        queue.append_log(task_id, "user", message)
    elif status in ("completed", "failed"):
        # 已完成/已失败 -> 续话：写入消息并将状态改回 pending，agent 会重新拾取
        queue.add_user_message(task_id, message)
        queue.append_log(task_id, "user", f"[续话] {message}")
        queue.reopen_task(task_id)
    else:
        # pending 状态 -> 追加消息即可
        queue.add_user_message(task_id, message)
        queue.append_log(task_id, "user", message)

    return jsonify({"message": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
