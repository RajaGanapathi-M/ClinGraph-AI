import os
from pathlib import Path
from urllib.parse import urlsplit

import requests
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class LLMError(RuntimeError):
    pass


class CloudLLMClient:

    def __init__(self):

        self.enabled = os.getenv("ENABLE_LLM", "0") == "1"
        self.provider = os.getenv(
            "LLM_PROVIDER", "openai_compatible"
        )

        self.base_url = os.getenv(
            "LLM_BASE_URL", ""
        ).strip().rstrip("/")

        self.api_key = os.getenv(
            "LLM_API_KEY", ""
        ).strip()

        self.model = os.getenv(
            "LLM_MODEL", ""
        ).strip()

        self.timeout = float(
            os.getenv("LLM_TIMEOUT", "60")
        )

        self.temperature = float(
            os.getenv("LLM_TEMPERATURE", "0.0")
        )

        self.max_tokens = int(
            os.getenv("LLM_MAX_TOKENS", "1024")
        )

    def is_configured(self):

        url = urlsplit(self.base_url)

        return (
            self.enabled
            and self.provider == "openai_compatible"
            and bool(self.api_key)
            and bool(self.model)
            and url.scheme == "https"
            and bool(url.hostname)
            and not url.username
            and not url.password
            and not url.query
            and not url.fragment
        )

    def generate(self, messages):

        if not self.is_configured():
            raise LLMError("Cloud LLM is not configured")

        endpoint = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False
        }

        try:

            response = requests.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=self.timeout,
                allow_redirects=False
            )

            if response.status_code == 401:
                raise LLMError("API authentication failed")

            if response.status_code == 403:
                raise LLMError("API access denied")

            if response.status_code == 429:
                raise LLMError("API quota or rate limit exceeded")

            if not 200 <= response.status_code < 300:
                print("Gemini status:", response.status_code)
                print("Gemini response:", response.text[:2000])
                print("Retry-After:", response.headers.get("Retry-After"))

                raise LLMError(
                    f"Gemini HTTP error: {response.status_code}"
                )

            result = response.json()

            answer = result["choices"][0]["message"]["content"]

            if not isinstance(answer, str) or not answer.strip():
                raise LLMError("Empty LLM response")

            return {
                "status": "success",
                "provider": self.provider,
                "model": self.model,
                "content": answer.strip()
            }

        except requests.exceptions.Timeout:
            raise LLMError("Cloud LLM request timed out") from None

        except requests.exceptions.RequestException:
            raise LLMError("Cloud LLM connection failed") from None

        except (KeyError, IndexError, TypeError, ValueError):
            raise LLMError("Invalid provider response") from None