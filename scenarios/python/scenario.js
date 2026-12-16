import { check, sleep } from 'k6';
import http from 'k6/http';
import { baseUrl, jsonBody, requestParams } from './config.js';

export { options } from './config.js';

const inventoryUrl = `${baseUrl(8085)}/inventory`;

export default function () {
  const found = http.get(`${inventoryUrl}?sku=PEN-01`, requestParams('GET /inventory (known SKU)'));
  check(found, {
    'known SKU returned (200)': (res) => res.status === 200,
    'known SKU matches the seeded inventory': (res) => {
      const rows = jsonBody(res);
      return Array.isArray(rows) && rows.length === 1
        && rows[0]?.sku?.S === 'PEN-01' && rows[0]?.name?.S === 'Blue pen' && rows[0]?.quantity?.N === '12';
    },
  });
  const missing = http.get(`${inventoryUrl}?sku=UNKNOWN`, requestParams('GET /inventory (unknown SKU)'));
  check(missing, {
    'unknown SKU lookup succeeds (200)': (res) => res.status === 200,
    'unknown SKU returns an empty array': (res) => {
      const rows = jsonBody(res);
      return Array.isArray(rows) && rows.length === 0;
    },
  });
  sleep(0.2);
}
