import time
import requests
from config import DEFAULT_DELAY


class RateLimiter:
    """Handles request throttling and exponential backoff."""

    def __init__(self, delay=DEFAULT_DELAY, max_retries=3):
        self.delay = delay
        self.max_retries = max_retries
        self._last_request_time = 0

    def wait(self):
        """Wait the configured delay since the last request."""
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.time()

    def request_with_retry(self, method, url, **kwargs):
        """Execute an HTTP request with exponential backoff on failures.

        Returns the response object on success, raises on final failure.
        """
        last_error = None
        for attempt in range(self.max_retries):
            self.wait()
            try:
                response = requests.request(method, url, **kwargs)
                if response.status_code == 200:
                    return response
                if response.status_code == 429:
                    # Rate limited — back off
                    backoff = (2 ** attempt) * 2
                    time.sleep(backoff)
                    last_error = f"HTTP 429: Rate limited (attempt {attempt + 1})"
                    continue
                if response.status_code >= 500:
                    # Server error — back off
                    backoff = (2 ** attempt) * 2
                    time.sleep(backoff)
                    last_error = f"HTTP {response.status_code}: Server error (attempt {attempt + 1})"
                    continue
                # Client error (4xx except 429) — don't retry
                response.raise_for_status()
            except requests.exceptions.ConnectionError as e:
                backoff = (2 ** attempt) * 2
                time.sleep(backoff)
                last_error = f"Connection error: {e} (attempt {attempt + 1})"
                continue
            except requests.exceptions.Timeout as e:
                backoff = (2 ** attempt) * 2
                time.sleep(backoff)
                last_error = f"Timeout: {e} (attempt {attempt + 1})"
                continue

        raise requests.exceptions.RequestException(
            f"Failed after {self.max_retries} retries. Last error: {last_error}"
        )
