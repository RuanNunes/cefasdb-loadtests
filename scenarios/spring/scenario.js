import { check, sleep } from 'k6';
import exec from 'k6/execution';
import http from 'k6/http';
import { baseUrl, jsonBody, requestParams } from './config.js';

export { options } from './config.js';

const productsUrl = `${baseUrl(8081)}/products`;

export function setup() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function (runId) {
  const product = {
    id: `k6-${runId}-${exec.scenario.iterationInTest}`,
    name: 'Load test pen',
    priceCents: 299,
  };
  const created = http.post(productsUrl, JSON.stringify(product), {
    ...requestParams('POST /products'),
    headers: { 'Content-Type': 'application/json' },
  });
  if (check(created, { 'product created (201)': (res) => res.status === 201 })) {
    const loaded = http.get(`${productsUrl}/${product.id}`, requestParams('GET /products/:id'));
    check(loaded, {
      'product loaded (200)': (res) => res.status === 200,
      'product matches the write': (res) => {
        const body = jsonBody(res);
        return body?.id === product.id && body.name === product.name && body.priceCents === product.priceCents;
      },
    });
  }
  sleep(0.2);
}
