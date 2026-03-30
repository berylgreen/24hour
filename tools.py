import subprocess
import os

class Toolset:
    @staticmethod
    def run_bash(command: str, timeout: int = 120) -> str:
        """Runs a bash command and returns the output."""
        try:
            result = subprocess.run(
                command,
                shell=True,
                check=False,
                timeout=timeout,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[STDERR]\n{result.stderr}"
            return output[:4000] # Limiting size
        except subprocess.TimeoutExpired:
            return "Error: Command timed out."

    @staticmethod
    def read_file(filepath: str) -> str:
        if not os.path.exists(filepath):
            return "Error: File does not exist."
        with open(filepath, "r") as f:
            return f.read()[:8000]

    @staticmethod
    def write_file(filepath: str, content: str) -> str:
        with open(filepath, "w") as f:
            f.write(content)
        return "File updated successfully."
