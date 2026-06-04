import { NextRequest, NextResponse } from 'next/server'

export async function GET(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params
  return handleProxy(req, path)
}

export async function POST(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params
  return handleProxy(req, path)
}

async function handleProxy(req: NextRequest, pathParts: string[]) {
  try {
    const targetUrl = pathParts.join('/')
    const searchParams = req.nextUrl.searchParams.toString()
    const fullUrl = searchParams ? `${targetUrl}?${searchParams}` : targetUrl
    const normalizedUrl = fullUrl.startsWith('http') ? fullUrl : `https://${fullUrl}`

    const headers = new Headers()
    headers.set('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    headers.set('Accept', req.headers.get('accept') || '*/*')
    headers.set('Accept-Language', 'zh-TW,zh;q=0.9,en;q=0.8')

    const fetchOptions: RequestInit = { method: req.method, headers, redirect: 'follow' }
    if (req.method === 'POST') fetchOptions.body = await req.text()

    const response = await fetch(normalizedUrl, fetchOptions)
    const contentType = response.headers.get('content-type') || ''

    if (contentType.includes('text/html')) {
      let html = await response.text()

      const interceptScript = `
<script>
(function() {
  const PROXY = '/proxy/';
  function toProxy(url) {
    if (!url || url.startsWith('#') || url.startsWith('javascript') || url.startsWith('mailto')) return url;
    try {
      const abs = new URL(url, '${normalizedUrl}').href;
      return PROXY + abs.replace(/^https?:\\/\\//, '');
    } catch(e) { return url; }
  }
  document.addEventListener('click', function(e) {
    const a = e.target.closest('a');
    if (a && a.href && !a.href.startsWith(location.origin + PROXY)) {
      e.preventDefault();
      location.href = toProxy(a.getAttribute('href'));
    }
  }, true);
  document.addEventListener('submit', function(e) {
    const form = e.target;
    if (form.action && !form.action.startsWith(location.origin + PROXY)) {
      e.preventDefault();
      const url = toProxy(form.action);
      if (form.method.toLowerCase() === 'get') {
        const data = new FormData(form);
        location.href = url + '?' + new URLSearchParams(data).toString();
      }
    }
  }, true);
})();
</script>`

      html = html.replace('</body>', `${interceptScript}</body>`)
      const baseTag = `<base href="${normalizedUrl}">`
      html = html.replace('<head>', `<head>${baseTag}`)

      return new NextResponse(html, {
        status: response.status,
        headers: { 'Content-Type': 'text/html; charset=utf-8' },
      })
    }

    const buffer = await response.arrayBuffer()
    return new NextResponse(buffer, {
      status: response.status,
      headers: { 'Content-Type': contentType, 'Cache-Control': 'public, max-age=3600' },
    })

  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e)
    return new NextResponse(`代理失敗：${msg}`, { status: 500 })
  }
}
