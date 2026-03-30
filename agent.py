import time
import logging
import subprocess
import threading
import signal
import os
from queue_manager import TaskQueue

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("24H-Agent")

class HeadlessAgent:
    def __init__(self):
        self.queue = TaskQueue()
        self.current_process = None

    def _build_command(self, prompt, cli_bin="claude"):
        """构造 CLI 命令"""
        # 转义单引号防止shell注入
        safe_prompt = prompt.replace("'", "'\\''")
        if cli_bin == "codex":
            return f"{cli_bin} '{safe_prompt}'"
        else:
            return f"IS_SANDBOX=1 {cli_bin} -p '{safe_prompt}' --dangerously-skip-permissions"

    def _read_output(self, process, output_lines, cli_bin, index):
        """在子线程中读取子进程输出，避免阻塞主循环"""
        try:
            for line in process.stdout:
                line_str = line.strip()
                if line_str:
                    logger.info(f"[{cli_bin.upper()}]: {line_str}")
                    self.queue.append_log(index, "ai", line_str[:300])
                    output_lines.append(line_str)
        except Exception as e:
            logger.warning(f"Output reader stopped: {e}")

    def run_cli_with_interaction(self, task_text, index):
        """
        运行 CLI 并支持交互：
        - 在子线程中持续读取 AI 的输出
        - 主线程每 2 秒检查一次是否有用户发来的新消息
        - 如果有用户消息，杀掉当前进程，将之前的上下文 + 用户新指令拼合，重新启动
        """
        # 决定使用 claude 还是 codex
        if task_text.lower().startswith("codex "):
            cli_bin = "codex"
            prompt = task_text[6:].strip()
        else:
            cli_bin = "claude"
            prompt = task_text

        # 累积完整对话上下文（用于断点续跑）
        context_history = []
        round_num = 0
        max_rounds = 10  # 最多交互 10 轮防止无限循环

        # 如果任务有历史日志（续话场景），从日志中构建上下文
        existing_logs = task_data.get("logs", [])
        if existing_logs:
            ai_lines = [l["content"] for l in existing_logs if l.get("role") == "ai"]
            user_lines = [l["content"] for l in existing_logs if l.get("role") == "user"]
            if ai_lines:
                context_history.append(f"[之前 AI 的输出]:\n" + "\n".join(ai_lines[-15:]))
            if user_lines:
                # 最后一条用户消息就是续话的新指令
                prompt = user_lines[-1].replace("[续话] ", "")

        while round_num < max_rounds:
            round_num += 1

            # 构造本轮 prompt
            if context_history:
                full_prompt = (
                    "以下是之前的对话上下文：\n"
                    + "\n".join(context_history)
                    + f"\n\n用户最新指令: {prompt}\n请继续执行。"
                )
            else:
                full_prompt = prompt

            command = self._build_command(full_prompt, cli_bin)
            logger.info(f"[Round {round_num}] Executing: {command[:200]}...")
            self.queue.append_log(index, "system",
                f"{'引擎启动' if round_num == 1 else '用户交互后重启'} -> {cli_bin.upper()} (第{round_num}轮)")

            # 启动子进程
            env = os.environ.copy()
            env["IS_SANDBOX"] = "1"
            self.current_process = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE,
                text=True,
                env=env
            )

            output_lines = []
            reader_thread = threading.Thread(
                target=self._read_output,
                args=(self.current_process, output_lines, cli_bin, index),
                daemon=True
            )
            reader_thread.start()

            # 主线程：轮询检查用户消息
            interrupted_by_user = False
            user_msg_content = None

            while self.current_process.poll() is None:
                # 每 2 秒检查一次用户消息
                time.sleep(2)
                msgs = self.queue.get_pending_user_messages(index)
                if msgs:
                    user_msg_content = msgs[-1]["content"]  # 取最新的一条
                    logger.info(f"User interaction received: {user_msg_content}")
                    self.queue.append_log(index, "user", user_msg_content)

                    # 杀掉当前子进程
                    try:
                        self.current_process.kill()
                        self.current_process.wait(timeout=5)
                    except Exception:
                        pass

                    interrupted_by_user = True
                    self.queue.append_log(index, "system", "用户介入，正在收集上下文并重启 AI...")
                    break

            # 等待 reader 线程退出
            reader_thread.join(timeout=5)
            self.current_process = None

            if interrupted_by_user and user_msg_content:
                # 更新上下文，将之前 AI 输出和用户新消息记录下来，用于下一轮
                ai_output_so_far = "\n".join(output_lines[-20:])  # 只保留最后20行避免 token 爆炸
                context_history.append(f"[原始任务]: {prompt}")
                context_history.append(f"[AI 之前的输出]:\n{ai_output_so_far}")
                context_history.append(f"[用户新指令]: {user_msg_content}")
                # 用用户的新消息替换 prompt 进入下一轮
                prompt = user_msg_content
                continue
            else:
                # 正常完成（没有被用户打断）
                if self.current_process is None:
                    # 进程已被 kill 后 poll 返回了
                    pass
                return output_lines

        self.queue.append_log(index, "system", "达到最大交互轮数，任务结束")
        return output_lines if 'output_lines' in dir() else []

    def run_cycle(self):
        logger.info("Waking up to check queue...")
        task_data, index = self.queue.get_next_task()

        if not task_data:
            logger.info("No pending tasks. Going to sleep for 60 seconds.")
            time.sleep(60)
            return

        task_text = task_data['task']
        logger.info(f"Starting Task: {task_text}")
        self.queue.mark_task_running(index)

        try:
            output_lines = self.run_cli_with_interaction(task_text, index)

            if output_lines:
                final_result = "成功: " + output_lines[-1][:100]
            else:
                final_result = "任务执行完毕（无输出）"

            logger.info(f"Task completed.")
            self.queue.append_log(index, "system", "任务已顺利完成")
            self.queue.mark_task_done(index, final_result)

        except Exception as e:
            logger.error(f"Task exception: {e}")
            self.queue.append_log(index, "system", f"系统调用异常: {e}")
            self.queue.mark_task_failed(index, f"System Exception: {e}")


if __name__ == "__main__":
    agent = HeadlessAgent()
    while True:
        try:
            agent.run_cycle()
        except KeyboardInterrupt:
            logger.info("Agent manual shutdown.")
            break
        except Exception as e:
            logger.error(f"Critical error in main loop: {e}")
            time.sleep(120)
