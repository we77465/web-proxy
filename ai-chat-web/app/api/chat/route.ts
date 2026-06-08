import { NextRequest, NextResponse } from 'next/server'

const ALLOWED_EMAIL = 'kenandme87@gmail.com'

export async function POST(req: NextRequest) {
  const auth = req.headers.get('authorization') || ''
  const token = auth.replace('Bearer ', '')

  try {
    const decoded = Buffer.from(token, 'base64').toString()
    if (!decoded.startsWith(ALLOWED_EMAIL)) {
      return new Response('Unauthorized', { status: 401 })
    }
  } catch {
    return new Response('Unauthorized', { status: 401 })
  }

  const { messages, systemPrompt } = await req.json()

  // 直接呼叫 Anthropic API，不透過 SDK（避免相容性問題）
  const body = {
    model: 'claude-sonnet-4-6',
    max_tokens: 4096,
    system: systemPrompt || 'You are a helpful assistant.',
    messages: messages.map((m: { role: string; content: string }) => ({
      role: m.role,
      content: m.content,
    })),
    stream: true,
  }

  const res = await fetch(`${process.env.ANTHROPIC_BASE_URL}/v1/messages`, {
    method: 'POST',
    headers: {
      'x-api-key': process.env.ANTHROPIC_API_KEY!,
      'anthropic-version': '2023-06-01',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })

  if (!res.ok) {
    const err = await res.text()
    return NextResponse.json({ error: err }, { status: res.status })
  }

  // 把 Anthropic SSE stream 轉成純文字 stream
  const stream = new ReadableStream({
    async start(controller) {
      const reader = res.body!.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const chunk = decoder.decode(value)
        const lines = chunk.split('\n')

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6)
            if (data === '[DONE]') continue
            try {
              const json = JSON.parse(data)
              if (json.type === 'content_block_delta' && json.delta?.text) {
                controller.enqueue(new TextEncoder().encode(json.delta.text))
              }
            } catch {}
          }
        }
      }
      controller.close()
    }
  })

  return new Response(stream, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  })
}
