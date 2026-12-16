import { check, sleep } from 'k6';
import http from 'k6/http';
import { baseUrl, jsonBody, requestParams } from './config.js';

export { options } from './config.js';

const preferencesUrl = `${baseUrl(8084)}/preferences`;

export default function () {
  const response = http.get(preferencesUrl, requestParams('GET /preferences'));
  check(response, {
    'preferences returned (200)': (res) => res.status === 200,
    'stored false and missing user are distinguishable': (res) => {
      const body = jsonBody(res);
      return body?.saved?.theme === 'dark' && body.saved.emailDigest === false && body.missing === null;
    },
  });
  sleep(0.2);
}
