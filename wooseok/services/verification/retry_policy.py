import httpx
import requests
from langgraph.types import RetryPolicy
from openai import APIConnectionError, APITimeoutError


MAX_SEARCH_RETRIES = 1
MAX_VERIFICATION_RETRIES = 2
MAX_API_ATTEMPTS = 3


def is_retryable_error(error: Exception) -> bool:
    if isinstance(error, (APIConnectionError, APITimeoutError, httpx.TransportError,
                          requests.exceptions.ConnectionError, requests.exceptions.Timeout)):
        return True
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    return isinstance(status, int) and (status == 429 or 500 <= status <= 599)


API_RETRY_POLICY = RetryPolicy(
    max_attempts=MAX_API_ATTEMPTS,
    initial_interval=1.0,
    backoff_factor=2.0,
    max_interval=10.0,
    jitter=True,
    retry_on=is_retryable_error,
)
