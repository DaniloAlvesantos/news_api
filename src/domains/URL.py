import re

URL_REGEX = re.compile(
    r"^(?:http|https)://"  # Scheme (http or https)
    r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|"  # Domain
    r"localhost|"  # localhost
    r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"  # IPv4 address
    r"(?::\d+)?"  # Optional port
    r"(?:/?|[/?]\S+)$",
    re.IGNORECASE,
)

class URL:
    def __init__(self, url: str):
        match = URL_REGEX.fullmatch(url.strip())
        self._url = match.group(0) if match else None

    @property
    def url(self) -> str | None:
        return self._url