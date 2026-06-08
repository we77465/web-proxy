import { createAnthropic } from '@ai-sdk/anthropic'
import { streamText } from 'ai'
import { NextRequest } from 'next/server'

const ALLOWED_EMAIL = 'kenandme87@gmail.com'

export async function POST(req: NextRequest) {
  const auth = req.headers.get('authorization') || ''
  const token = auth.replace('Bearer ', '')

  // 驗證 token
  try {
    const decoded = Buffer.from(token, 'base64').toString()
    if (!decoded.startsWith(ALLOWED_EMAIL)) {
      return new Response('Unauthorized', { status: 401 })
    }
  } catch {
    return new Response('Unauthorized', { status: 401 })
  }

  const { messages, systemPrompt, model } = await req.json()

  const anthropic = createAnthropic({
    apiKey: process.env.ANTHROPIC_API_KEY!,
    baseURL: process.env.ANTHROPIC_BASE_URL,
  })

  const result = streamText({
    model: anthropic(model || 'claude-opus-4-5'),
    system: systemPrompt || 'You are a helpful assistant.',
    messages,
  })

  return result.toTextStreamResponse()
}
