import { expect, test } from 'bun:test';
import worker from './worker.js';

const site = 'https://site.test', pages = ['/', '/method/', '/art/knit0.avif'];
const ASSETS = {fetch: async request => new Response('', {status: pages.includes(new URL(request.url ?? request).pathname) ? 200 : 404})};
const open = (path, headers = {}) => worker.fetch(new Request(site + path, {headers: {Accept: 'text/html', ...headers}}), {ASSETS});
const target = async (path, headers) => (await open(path, headers)).headers.get('Location');

test('a missing page goes back to the page that linked to it', async () => {
  expect(await target('/gone/', {Referer: `${site}/method/`})).toBe(`${site}/method/`);
});

test('a missing page goes home without a usable last page', async () => {
  expect(await target('/gone/')).toBe(`${site}/`);
  expect(await target('/gone/', {Referer: 'https://other.test/method/'})).toBe(`${site}/`);
  expect(await target('/gone/', {Referer: `${site}/gone/`})).toBe(`${site}/`);
  expect(await target('/gone/', {Referer: `${site}/art/knit0.avif`})).toBe(`${site}/`);
  expect(await target('/gone/', {Referer: 'nonsense'})).toBe(`${site}/`);
});

test('real pages open and missing files stay missing', async () => {
  expect((await open('/method/')).status).toBe(200);
  expect((await open('/art/gone.css', {Accept: 'text/css'})).status).toBe(404);
});

const packed = {fetch: async request => {
  const br = new URL(request.url).pathname.endsWith('.br'), tag = br ? '"br"' : '"plain"';
  if (request.method === 'POST') return new Response(null, {status: 405});
  return request.headers.get('If-None-Match') === tag ? new Response(null, {status: 304, headers: {ETag: tag}}) : new Response(tag, {headers: {ETag: tag}});
}};
const send = (encoding, init = {}, path = '/method/') => {
  const request = new Request(site + path, init);
  Object.defineProperty(request, 'cf', {value: {clientAcceptEncoding: encoding}});
  return worker.fetch(request, {ASSETS: packed});
};

test('Brotli goes only to browsers that accept it', async () => {
  for (const [encoding, tag] of [['gzip, br', '"br"'], ['br;q=0.5', '"br"'], ['gzip, br;q=0', '"plain"'], ['br;q=0.000, gzip', '"plain"'], ['gzip', '"plain"'], ['', '"plain"']]) {
    for (const path of ['/method/', '/art/motion.css']) {
      const response = await send(encoding, {}, path);
      expect([encoding, response.headers.get('ETag'), response.headers.get('Vary')]).toEqual([encoding, tag, 'Accept-Encoding']);
      const again = await send(encoding, {headers: {'If-None-Match': tag}}, path);
      expect([again.status, again.headers.get('Vary')]).toEqual([304, 'Accept-Encoding']);
    }
  }
});

test('other methods are refused', async () => {
  expect((await send('br', {method: 'POST', body: 'x'})).status).toBe(405);
});
