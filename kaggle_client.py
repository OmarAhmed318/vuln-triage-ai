import os

import requests


class KaggleClient:
    """HTTP client for the Kaggle-hosted FastAPI server (exposed through ngrok)."""

    def __init__(self, base_url: str, api_key: str = ""):
        # Remove trailing slash if present, to avoid double-slash issues
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def health_check(self) -> bool:
        """True if the server is reachable. /health is public, so this does not validate the API key."""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    def assess_vulnerability(self, query: str) -> dict:
        response = requests.post(
            f"{self.base_url}/assess",
            json={"query": query},
            headers=self.headers,
            timeout=90,  # generation can take 15-30 sec
        )
        response.raise_for_status()
        return response.json()

    def rank_vulnerabilities(self, cve_ids: list) -> dict:
        response = requests.post(
            f"{self.base_url}/rank",
            json={"cve_ids": cve_ids},
            headers=self.headers,
            timeout=90,
        )
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    # Quick manual test: set VULN_API_URL and VULN_API_KEY in your environment first
    client = KaggleClient(os.environ["VULN_API_URL"], os.environ.get("VULN_API_KEY", ""))
    print("Health check:", client.health_check())
    print(client.assess_vulnerability("Apache Struts remote code execution"))
