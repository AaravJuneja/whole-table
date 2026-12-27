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
