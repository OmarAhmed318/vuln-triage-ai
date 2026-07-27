import requests

class KaggleClient:
    def __init__(self, base_url: str):
        # Remove trailing slash if present, to avoid double-slash issues
        self.base_url = base_url.rstrip("/")

    def health_check(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    def assess_vulnerability(self, query: str) -> dict:
        response = requests.post(
            f"{self.base_url}/assess",
            json={"query": query},
            timeout=90  # generation can take 15-30 sec
        )
        response.raise_for_status()
        return response.json()

    def rank_vulnerabilities(self, cve_ids: list) -> dict:
        response = requests.post(
            f"{self.base_url}/rank",
            json={"cve_ids": cve_ids},
            timeout=90
        )
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    # Quick manual test — replace with your current ngrok URL
    KAGGLE_URL = "https://your-subdomain.ngrok-free.dev"
    client = KaggleClient(KAGGLE_URL)

    print("Health check:", client.health_check())

    result = client.assess_vulnerability("Apache Struts remote code execution")
    print(result)