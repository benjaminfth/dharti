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

  return <>
    <div className="toolbar">
      <div><small>WhatsApp</small><h1>Messages</h1></div>
      <button disabled={busy} onClick={load}>Reload list</button>
    </div>
    <p>Check the preview and booking contact before sending.</p>
    {feedback && <p role="alert">{feedback}</p>}
    <div role="status">{busy && "Updating messages…"}</div>
    {data && <>
      {!data.items.length && <p>No messages on this page.</p>}
      {data.items.map(row => {
        const unknown = review.includes(row.id) && ["pending", "failed"].includes(row.state)
        const state = unknown ? "uncertain" : row.state
        const sending = confirm === row.id
        return <article key={row.id}>
          <div className="line">
            <strong>Request #{row.request}</strong>
            <span className={"badge " + state}>{labels[state]}</span>
          </div>
          <div className="meta">{row.kind} · Notice #{row.id} · To {row.recipient_hint}</div>
          <p lang="hi">{row.body}</p>
          {(state === "uncertain" || state === "sending") &&
            <p className="warning">Do not resend. Check the provider console with dispatch if delivery remains unknown.</p>}
          {state === "failed" && <p>Delivery failed. Check the contact and sandbox membership before retrying.</p>}
          {["booking","confirmation","change","cancel"].includes(row.kind) && (state === "pending" || state === "failed") &&
            (sending ? <div className="actions">
              <span>Send to {row.recipient_hint} now?</span>
              <button disabled={busy} onClick={() => setConfirm(undefined)}>Cancel</button>
              <button className="primary" disabled={busy} onClick={() => command(row, "send")}>Confirm send</button>
            </div> : <button className="primary" disabled={busy} onClick={() => setConfirm(row.id)}>Send</button>)}
          {["queued", "sent", "delivered", "uncertain"].includes(state) &&
            <button disabled={busy} onClick={() => command(row, "refresh")}>Refresh status</button>}
        </article>
      })}
      <nav aria-label="Message pages">
        {data.page > 1 && <a href={pageLink(data.page - 1)}>Previous</a>}
        <span>Page {data.page}</span>
        {data.has_more && <a href={pageLink(data.page + 1)}>Next</a>}
      </nav>
    </>}
  </>
}
