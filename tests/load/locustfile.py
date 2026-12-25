"""Locust staged load test for Karnatik Organics (alternative to k6).

Run ONLY against an isolated staging/test server populated with synthetic data.

Usage:
    locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 100 -r 10 -t 1m
    locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 500 -r 25 -t 1m
    locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 1000 -r 50 -t 1m
    locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 5000 -r 100 -t 1m
"""

from locust import HttpUser, between, task


class StorefrontUser(HttpUser):
    wait_time = between(1.0, 3.0)

    @task(4)
    def load_homepage_apis(self) -> None:
        self.client.get("/api/v1/public/store-info", name="/api/v1/public/store-info")
        self.client.get("/api/v1/public/home-banners", name="/api/v1/public/home-banners")
        self.client.get("/api/v1/public/ticker", name="/api/v1/public/ticker")
        self.client.get("/api/v1/public/home-videos", name="/api/v1/public/home-videos")
        self.client.get("/api/v1/products?featured=true", name="/api/v1/products?featured=true")

    @task(2)
    def browse_shop(self) -> None:
        self.client.get("/api/v1/categories", name="/api/v1/categories")
        self.client.get("/api/v1/products?page=1&page_size=20", name="/api/v1/products?page=1")

    @task(1)
    def view_product_detail(self) -> None:
        self.client.get("/api/v1/products/coconut-radiance", name="/api/v1/products/:slug")

    @task(1)
    def health_check(self) -> None:
        self.client.get("/api/v1/health/live", name="/api/v1/health/live")
