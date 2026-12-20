import { useEffect, useRef, useState } from "react"

const labels = {
  pending: "Pending", sending: "Sending", queued: "Queued", sent: "Sent",
  delivered: "Delivered", read: "Read", uncertain: "Needs review",
  failed: "Failed", suppressed: "Suppressed"
}
type Notice = {
  id: number
  request: number
  kind: string
  body: string
  recipient_hint: string
  state: keyof typeof labels
}
type Collection = { items: Notice[], page: number, has_more: boolean }

function pageLink(page: number) {
  const params = new URLSearchParams(location.search)
  params.set("page", String(page))
  return "?" + params.toString()
}

export default function Messages({ csrf }: { csrf: string }) {
  const [data, setData] = useState<Collection>()
  const [confirm, setConfirm] = useState<number>()
  const [review, setReview] = useState<number[]>([])
  const [feedback, setFeedback] = useState("")
  const [busy, setBusy] = useState(true)
  const lock = useRef(false)

  function checkSession(response: Response) {
    if (response.status === 401 || response.status === 403 || response.redirected) {
      setData(undefined)
      location.replace("/login/")
      throw new Error()
    }
  }

  async function load() {
    setBusy(true)
    setConfirm(undefined)
    try {
      const response = await fetch("/api/messages/" + location.search, {
        cache: "no-store", mode: "same-origin", signal: AbortSignal.timeout(15000)
      })
      checkSession(response)
      if (!response.ok) throw new Error()
      setData(await response.json())
      setFeedback("")
    } catch {
      setData(undefined)
      setFeedback("Messages are unavailable. Check with dispatch before trying again.")
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { void load() }, [])

  async function command(row: Notice, action: "send" | "refresh") {
    if (lock.current || busy || (action === "send" && confirm !== row.id)) return
    lock.current = true
    setBusy(true)
    setConfirm(undefined)
    setFeedback("")
    try {
      const response = await fetch("/messages/" + row.id + "/" + action + "/", {
        method: "POST", mode: "same-origin", signal: AbortSignal.timeout(20000),
        headers: { "X-CSRFToken": csrf, "Idempotency-Key": crypto.randomUUID() }
      })
      checkSession(response)
      if (response.status === 409) {
        setFeedback("This notice changed or has no provider reference. Reload and check with dispatch.")
        if (action === "send") setReview(previous => [...previous, row.id])
        return
      }
      if (!response.ok || (await response.json()).id !== row.id) throw new Error()
      await load()
    } catch {
      if (action === "send") {
        setReview(previous => [...previous, row.id])
        setFeedback("Send outcome unknown for request #" + row.request + ". Check provider before retrying.")
      } else {
        setFeedback("Could not refresh delivery status. No message was sent by this check.")
      }
    } finally {
      lock.current = false
      setBusy(false)
    }
  }

  const pendingCount = data?.items.filter(n => n.state === "pending" || n.state === "failed").length ?? 0
  const deliveredCount = data?.items.filter(n => n.state === "delivered" || n.state === "read").length ?? 0

  return <div className="msg-wrap">
    <div className="msg-header">
      <div>
        <h1>Messages</h1>
        <p className="msg-sub">Booking confirmations and WhatsApp delivery log. Review each preview before sending.</p>
      </div>
      <div className="msg-header-actions">
        <a className="msg-btn" href="/inbox/">WhatsApp inbox</a>
        <button type="button" className="msg-btn" disabled={busy} onClick={load}>Reload list</button>
      </div>
    </div>

    {data && <div className="msg-metrics">
      <div className="msg-metric"><span>On this page</span><strong>{data.items.length}</strong></div>
      <div className="msg-metric"><span>Pending / failed</span><strong>{pendingCount}</strong></div>
      <div className="msg-metric"><span>Delivered / read</span><strong>{deliveredCount}</strong></div>
    </div>}

    {feedback && <p role="alert" className="msg-alert">{feedback}</p>}
    {busy && <div role="status" className="msg-loading">Updating messages…</div>}

    {data && <div className="msg-list">
      {!data.items.length && <p className="msg-empty">No messages on this page.</p>}
      {data.items.map(row => {
        const unknown = review.includes(row.id) && ["pending", "failed"].includes(row.state)
        const state = unknown ? "uncertain" : row.state
        const sending = confirm === row.id
        return <article key={row.id} className="msg-card">
          <div className="msg-card-top">
            <div className="msg-card-title">
              <strong>Request #{row.request}</strong>
              <span className="msg-meta">Notice #{row.id} · {row.kind} · To {row.recipient_hint}</span>
            </div>
            <span className={"msg-badge " + state}>{labels[state]}</span>
          </div>
          <p className="msg-body" lang="hi">{row.body}</p>
          {(state === "uncertain" || state === "sending") &&
            <p className="msg-note warn">Do not resend. Check the provider console with dispatch if delivery remains unknown.</p>}
          {state === "failed" &&
            <p className="msg-note warn">Delivery failed. Verify the recipient contact and opt-in status before retrying.</p>}
          <div className="msg-card-actions">
            {["booking","confirmation","change","cancel"].includes(row.kind) && (state === "pending" || state === "failed") &&
              (sending ? <>
                <span className="msg-confirm-text">Send to {row.recipient_hint} now?</span>
                <button type="button" className="msg-btn" disabled={busy} onClick={() => setConfirm(undefined)}>Cancel</button>
                <button type="button" className="msg-btn primary" disabled={busy} onClick={() => command(row, "send")}>Confirm send</button>
              </> : <button type="button" className="msg-btn primary" disabled={busy} onClick={() => setConfirm(row.id)}>Send</button>)}
            {["queued", "sent", "delivered", "uncertain"].includes(state) &&
              <button type="button" className="msg-btn" disabled={busy} onClick={() => command(row, "refresh")}>Refresh status</button>}
          </div>
        </article>
      })}
      {(data.page > 1 || data.has_more) && <nav className="msg-pager" aria-label="Message pages">
        <span>Page {data.page}</span>
        <div className="msg-pager-links">
          {data.page > 1 && <a className="msg-btn" href={pageLink(data.page - 1)}>Previous</a>}
          {data.has_more && <a className="msg-btn" href={pageLink(data.page + 1)}>Next</a>}
        </div>
      </nav>}
    </div>}
  </div>
}
