// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
// Cloudflare compresses a page only if it may also add its bot script to it.
// build.ts compresses the pages and styles instead, and this sends those copies.
export default {
  async fetch(request, {ASSETS}) {
    const url = new URL(request.url);
    const packable = ['GET', 'HEAD'].includes(request.method) && /(?:\/|\.css)$/.test(url.pathname);
    // `br;q=0` means the browser refuses Brotli.
    const brotli = (request.cf?.clientAcceptEncoding ?? '').split(',').some(e => /^\s*br\s*(?:;(?!\s*q=0(?:\.0*)?\s*$).*)?$/i.test(e));
    if (brotli && packable) {
      const css = url.pathname.endsWith('.css');
      url.pathname += css ? '.br' : 'index.html.br';
      const packed = await ASSETS.fetch(new Request(url, request));
      if (packed.status === 200 || packed.status === 304) {
        const headers = new Headers(packed.headers);
        headers.set('Content-Encoding', 'br');
        headers.set('Content-Type', css ? 'text/css; charset=utf-8' : 'text/html; charset=utf-8');
        headers.set('Vary', 'Accept-Encoding');
        return new Response(packed.body, {status: packed.status, headers, encodeBody: 'manual'});
      }
    }
    let response = await ASSETS.fetch(request);
    if (packable && response.status !== 404) {
      response = new Response(response.body, response);
      response.headers.set('Vary', 'Accept-Encoding');
    }
    if (response.status !== 404 || !request.headers.get('Accept')?.includes('text/html')) return response;
    // There's no 404 page. Go back to the page with the broken link, or home if there isn't one.
    const {origin} = new URL(request.url);
    const from = URL.parse(request.headers.get('Referer') ?? '');
    const back = from?.origin === origin && from.pathname.endsWith('/') && (await ASSETS.fetch(from)).ok;
    return Response.redirect(back ? from.href : `${origin}/`, 302);
  },
};
