
function parseApiBaseUrl(raw: string) {
  try {
    const url = new URL(raw)

    if (
      !['http:', 'https:'].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.search ||
      url.hash
    ) {
      return null
    }

    return url.href.replace(/\/+$/, '')
  } catch {
    return null
  }
}

export const config = {
  apiBaseUrl: parseApiBaseUrl(
    import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000',
  ),
  apiPrefix: '/api/v1',
  requestTimeoutMs: 90_000,
}
