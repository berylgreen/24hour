import os
import time
import logging
from anthropic import Anthropic, RateLimitError, APIError, AuthenticationError

logger = logging.getLogger("24H-Agent")

class LLMClient:
    def __init__(self):
        # Allow connecting to a local proxy if BASE_URL is provided, 
        # or use standard Anthropic if base_url is omitted.
        api_key = os.getenv("ANTHROPIC_API_KEY", "dummy_key_if_local")
        base_url = os.getenv("ANTHROPIC_BASE_URL")
        
        args = {"api_key": api_key}
        if base_url:
            args["base_url"] = base_url
            
        self.client = Anthropic(**args)
        self.model = os.getenv("MODEL_NAME", "claude-3-haiku-20240307")

    def call_llm(self, system_prompt: str, messages: list) -> str:
        """
        Calls the LLM. If a RateLimitError is hit (Token Limited),
        it sleeps for 1 hour (3600 seconds) and then retries automatically.
        """
        while True:
            try:
                logger.info(f"Calling Claude LLM ({self.model})...")
                response = self.client.messages.create(
                    model=self.model,
                    system=system_prompt,
                    messages=messages,
                    max_tokens=4096,
                )
                return response.content[0].text
            except RateLimitError as e:
                logger.warning(f"Rate Limit / Token Quota Exceeded! Error: {e}")
                logger.warning("Sleeping for 1 hour before retrying...")
                time.sleep(3600)  # 3600 seconds = 1 hour
            except AuthenticationError as e:
                logger.error(f"Authentication Error! Please check your API key.")
                raise e
            except APIError as e:
                logger.error(f"API Error encountered: {e}")
                # For non-rate-limit errors, sleep briefly and retry
                logger.info("Sleeping for 60 seconds before retrying...")
                time.sleep(60)
            except Exception as e:
                logger.error(f"Unknown error calling LLM: {e}")
                raise e
