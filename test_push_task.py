import sys
from queue_manager import TaskQueue

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_push_task.py 'Your task description'")
        sys.exit(1)

    task_desc = sys.argv[1]
    q = TaskQueue()
    q.push_task(task_desc)
    print(f"Task pushed successfully! Queue length: {len(q.load_queue())}")
