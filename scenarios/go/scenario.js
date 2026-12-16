import { check, sleep } from 'k6';
import http from 'k6/http';
import { baseUrl, jsonBody, requestParams } from './config.js';

export { options } from './config.js';

const auditUrl = `${baseUrl(8083)}/audit`;

export default function () {
  const response = http.get(auditUrl, requestParams('GET /audit'));
  check(response, {
    'timeline returned (200)': (res) => res.status === 200,
    'timeline contains only the two expected events in order': (res) => {
      const events = jsonBody(res);
      return Array.isArray(events) && events.length === 2
        && events[0]?.tenant === 'acme' && events[0].action === 'login' && events[0].at === '2026-01-10T10:00:00Z'
        && events[1]?.tenant === 'acme' && events[1].action === 'export' && events[1].at === '2026-01-10T11:00:00Z';
    },
  });
  sleep(0.2);
}
