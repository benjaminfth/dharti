export class RequestError extends Error {
  constructor(readonly status: number, message: string, readonly fields: Record<string,string> = {}) {
    super(message)
  }
}

export function expire() {
  document.body.replaceChildren()
  location.replace('/login/')
}

export const csrf = document.querySelector<HTMLMetaElement>('meta[name=csrf-token]')!.content

async function send<T>(path: string, options: RequestInit): Promise<T> {
  const url = new URL(path, location.origin)
  if (url.origin !== location.origin) throw new Error('Expected a local endpoint')
  const response = await fetch(url, { ...options, mode: 'same-origin', credentials: 'same-origin',
    cache: 'no-store', redirect: 'error' })
  if (response.status === 401 || response.status === 403) {
    expire()
    throw new RequestError(response.status, 'Sign in again.')
  }
  const body = await response.json()
  if (!response.ok) throw new RequestError(response.status, body.message, body.fields)
  return body as T
}

export const read = <T,>(path: string, signal: AbortSignal) => send<T>(path, {signal})

// A deliberate retry invokes the same closure. Edits require a new command.
export function jsonCommand<T>(path: string, payload: unknown) {
  const body = JSON.stringify(payload)
  const headers = {'Content-Type':'application/json', 'X-CSRFToken': csrf,
    'Idempotency-Key': crypto.randomUUID()}
  return () => send<T>(path, {method:'POST', headers, body})
}
