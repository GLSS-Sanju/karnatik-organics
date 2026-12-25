/**
 * k6 staged load test for Karnatik Organics (100 -> 500 -> 1,000 -> 5,000 concurrent users).
 *
 * Run ONLY against an isolated staging/test server populated with synthetic data
 * (backend/scripts/seed_load_test_data.py).
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:8080 k6 run tests/load/load_test.js
 *   BASE_URL=http://127.0.0.1:8080 k6 run --summary-export=load_summary.json tests/load/load_test.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const errorRate = new Rate('errors');

export const options = {
  stages: [
    // Step 1: 100 concurrent users
    { duration: '30s', target: 100 },
    { duration: '1m', target: 100 },
    // Step 2: 500 concurrent users
    { duration: '30s', target: 500 },
    { duration: '1m', target: 500 },
    // Step 3: 1,000 concurrent users
    { duration: '30s', target: 1000 },
    { duration: '1m', target: 1000 },
    // Step 4: 5,000 concurrent users (find breaking point)
    { duration: '1m', target: 5000 },
    { duration: '1m', target: 5000 },
    // Ramp down
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1500'],
    errors: ['rate<0.02'],
  },
};

export default function () {
  const responses = http.batch([
    ['GET', `${BASE_URL}/api/v1/health/live`],
    ['GET', `${BASE_URL}/api/v1/public/store-info`],
    ['GET', `${BASE_URL}/api/v1/public/home-banners`],
    ['GET', `${BASE_URL}/api/v1/public/ticker`],
    ['GET', `${BASE_URL}/api/v1/public/home-videos`],
    ['GET', `${BASE_URL}/api/v1/categories`],
    ['GET', `${BASE_URL}/api/v1/products?page=1&page_size=20`],
  ]);

  let ok = true;
  for (const res of responses) {
    const passed = check(res, {
      'status is 200': (r) => r.status === 200,
    });
    if (!passed) ok = false;
  }
  errorRate.add(!ok);

  // Brief realistic think time before browsing a product detail page
  sleep(Math.random() * 2 + 1);

  if (Math.random() < 0.4) {
    const detail = http.get(`${BASE_URL}/api/v1/products/coconut-radiance`);
    const passed = check(detail, { 'product detail 200': (r) => r.status === 200 });
    errorRate.add(!passed);
  }

  sleep(Math.random() * 2 + 0.5);
}
