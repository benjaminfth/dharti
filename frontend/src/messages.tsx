import { createRoot } from "react-dom/client"
import Messages from "../../desk/whatsapp/ui/Messages"
import "../../desk/whatsapp/ui/messages.css"

const token = document.querySelector<HTMLInputElement>('[name="csrfmiddlewaretoken"]')!.value
createRoot(document.getElementById("messages")!).render(<Messages csrf={token} />)
window.addEventListener("pagehide", () => { document.body.hidden = true })
window.addEventListener("pageshow", event => { if (event.persisted) location.reload() })
