import { NextRequest, NextResponse } from 'next/server'

// 允許的國家/地區代碼
const ALLOWED_COUNTRIES = ['TW', 'HK', 'MO'] // 台灣、香港、澳門

export function middleware(req: NextRequest) {
  // 只限制非 API 的頁面請求（API 由 token 保護）
  const { pathname } = req.nextUrl

  // Vercel 提供的地理位置 header
  const country = req.headers.get('x-vercel-ip-country') || ''

  // 跳過 API routes（由 token 驗證保護）
  if (pathname.startsWith('/api/')) {
    return NextResponse.next()
  }

  // 本機開發跳過
  if (!country || country === '') {
    return NextResponse.next()
  }

  // 不在允許清單 → 回傳 403
  if (!ALLOWED_COUNTRIES.includes(country)) {
    return new NextResponse(
      `<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Access Denied</title></head>
<body style="background:#0a0a0a;color:#fff;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;font-family:sans-serif;">
  <div style="text-align:center">
    <div style="font-size:3rem;margin-bottom:1rem">🚫</div>
    <h1 style="margin:0 0 0.5rem">Access Denied</h1>
    <p style="color:#666;margin:0">This service is not available in your region.</p>
    <p style="color:#444;font-size:0.8rem;margin-top:1rem">${country}</p>
  </div>
</body>
</html>`,
      {
        status: 403,
        headers: { 'Content-Type': 'text/html; charset=utf-8' },
      }
    )
  }

  return NextResponse.next()
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
}
