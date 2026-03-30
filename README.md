# 24H Autonomous AI Agent

This tool runs a 24-hour continuous AI agent. It is designed to work as long as it has tasks pending in its queue. It includes specific logic to detect rate limits from AI providers (like Claude) and gracefully sleep for exactly 1 hour before automatically retrying.

## Getting Started

1. **Configure Environment Variables**
   Rename `.env.template` (already done basically) and update your `.env` file:
   ```bash
   nano .env
   ```
   If you want to use a local proxy passing Claude-like responses, uncomment `ANTHROPIC_BASE_URL` and specify your URL.

2. **Run the Background Agent**
   Make sure you are in the python virtual environment, then start the agent:
   ```bash
   source venv/bin/activate
   python agent.py
   ```
   *Tip: To keep it running truly 24/7 without being attached to your terminal, you can run it via `tmux` or `nohup python agent.py &`!*

3. **Push Tasks**
   While the agent is running (or even when it's asleep), push tasks to the queue:
   ```bash
   python test_push_task.py "Please summarize the current directory's files to summary.txt"
   ```

## Architecture

- **`agent.py`**: The core loop. Fetches tasks, maintains active conversation history, parses tool actions, and handles LLM loops until max turns or completion.
- **`llm_client.py`**: The Claude API integrator. Holds the `RateLimitError` detection and 1-hour sleep logic you requested.
- **`queue_manager.py`**: Basic SQLite-free JSON queue. Allows adding/marking tasks from out-of-band processes.
- **`tools.py`**: Contains strictly the sandbox tools for the AI `run_bash`, `read_file`, `write_file`.

## Future Improvements

- Switch the JSON state format to a proper SQLite schema if the queue gets massive.
- Add Chroma/Qdrant Vector DB for long-term memory sharing instead of resetting after each task.
