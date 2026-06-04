'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'

export default function Home() {
  const [url, setUrl] = useState('')
  const router = useRouter()

  const go = () => {
    if (!url.trim()) return
    const clean = url.trim().replace(/^https?:\/\//, '')
    router.push(`/proxy/${clean}`)
  }

  const shortcuts = [
    { label: 'GitHub', url: 'github.com' },
    { label: 'Google', url: 'google.com' },
    { label: 'YouTube', url: 'youtube.com' },
    { label: 'Wikipedia', url: 'wikipedia.org' },
    { label: 'Reddit', url: 'reddit.com' },
  ]

  return (
    <main className="min-h-screen bg-gray-950 text-white flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-xl">
        <h1 className="text-3xl font-bold mb-2 text-center">🌐 Web Proxy</h1>
        <p className="text-gray-400 text-sm text-center mb-8">輸入網址，透過此站瀏覽</p>

        <div className="flex gap-2 mb-4">
          <input
            className="flex-1 bg-gray-800 rounded-xl px-4 py-3 outline-none focus:ring-2 focus:ring-blue-500 text-base"
            placeholder="github.com 或 https://github.com"
            value={url}
            onChange={e => setUrl(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && go()}
            autoFocus
          />
          <button
            onClick={go}
            className="bg-blue-600 hover:bg-blue-500 px-6 py-3 rounded-xl font-medium active:scale-95 transition-all"
          >
            前往
          </button>
        </div>

        <div className="flex flex-wrap gap-2 justify-center mt-6">
          {shortcuts.map(s => (
            <button
              key={s.label}
              onClick={() => router.push(`/proxy/${s.url}`)}
              className="bg-gray-800 hover:bg-gray-700 px-4 py-2 rounded-full text-sm transition-all active:scale-95"
            >
              {s.label}
            </button>
          ))}
        </div>

        <p className="text-center text-gray-600 text-xs mt-8">
          部分需要登入的網站可能無法正常運作
        </p>
      </div>
    </main>
  )
}
