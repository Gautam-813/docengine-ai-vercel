/**
 * k6 Load Test - Authentication Endpoint
 *
 * Tests the login endpoint under load:
 * - 50 concurrent users
 * - 2 minute duration
 * - Measures p95 latency, error rate, throughput
 *
 * Run: k6 run tests/performance/load_test.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Custom metrics
const errorRate = new Rate('errors');
const loginDuration = new Trend('login_duration', true);
const requestCount = new Counter('total_requests');

// Test configuration
export const options = {
  stages: [
    { duration: '30s', target: 10 },   // Ramp up to 10 users
    { duration: '1m', target: 50 },     // Ramp up to 50 users
    { duration: '30s', target: 50 },    // Stay at 50 users
    { duration: '30s', target: 0 },     // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<2000'],  // 95% of requests under 2s
    errors: ['rate<0.1'],               // Error rate under 10%
    login_duration: ['p(95)<1500'],     // Login under 1.5s
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

// Test users
const testUsers = [];
for (let i = 0; i < 100; i++) {
  testUsers.push({
    email: `loadtest${i}@example.com`,
    password: 'testpassword123',
  });
}

export function setup() {
  // Register test users if needed
  const registerPayload = JSON.stringify({
    name: 'Load Test User',
    email: testUsers[0].email,
    password: testUsers[0].password,
  });

  http.post(`${BASE_URL}/api/v1/auth/register`, registerPayload, {
    headers: { 'Content-Type': 'application/json' },
  });

  return { users: testUsers };
}

export default function (data) {
  const user = data.users[__VU % data.users.length];

  // Test 1: Login
  const loginPayload = JSON.stringify({
    email: user.email,
    password: user.password,
  });

  const loginStart = Date.now();
  const loginRes = http.post(`${BASE_URL}/api/v1/auth/login`, loginPayload, {
    headers: { 'Content-Type': 'application/json' },
    tags: { name: 'login' },
  });
  loginDuration.add(Date.now() - loginStart);
  requestCount.add(1);

  const loginSuccess = check(loginRes, {
    'login status is 200': (r) => r.status === 200,
    'login has access_token': (r) => JSON.parse(r.body).access_token !== undefined,
  });

  errorRate.add(!loginSuccess);

  if (!loginSuccess) {
    sleep(1);
    return;
  }

  const tokens = JSON.parse(loginRes.body);
  const authHeaders = {
    headers: {
      'Authorization': `Bearer ${tokens.access_token}`,
      'Content-Type': 'application/json',
    },
  };

  // Test 2: Get user profile
  const meRes = http.get(`${BASE_URL}/api/v1/auth/me`, authHeaders);
  requestCount.add(1);
  errorRate.add(check(meRes, { 'me status is 200': (r) => r.status === 200 }));

  // Test 3: List documents
  const docsRes = http.get(`${BASE_URL}/api/v1/documents`, authHeaders);
  requestCount.add(1);
  errorRate.add(check(docsRes, { 'documents status is 200': (r) => r.status === 200 }));

  sleep(1);
}

export function handleSummary(data) {
  return {
    'tests/performance/summary.json': JSON.stringify(data, null, 2),
    stdout: textSummary(data, { indent: ' ', enableColors: true }),
  };
}
