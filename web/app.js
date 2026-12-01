const conversation = document.querySelector("#conversation");
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message");
const role = document.querySelector("#role");
const status = document.querySelector("#status");
const history = [];

function addBubble(text, owner, citations = []) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${owner}`;
  bubble.textContent = text;
  if (citations.length) {
    const refs = document.createElement("span");
    refs.className = "citations";
    refs.textContent = `Sources: ${citations.map((item) => item.id).join(", ")}`;
    bubble.append(refs);
  }
  conversation.append(bubble);
  conversation.scrollTop = conversation.scrollHeight;
}

fetch("/healthz")
  .then((response) => response.json())
  .then((data) => {
    status.textContent = `Mode: ${data.mode}`;
  })
  .catch(() => {
    status.textContent = "Offline";
  });

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  addBubble(message, "user");
  input.value = "";
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Demo-Role": role.value,
      },
      body: JSON.stringify({ message, history }),
    });
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    const data = await response.json();
    addBubble(data.answer, "assistant", data.citations);
    history.push({ role: "user", content: message }, { role: "assistant", content: data.answer });
  } catch (error) {
    addBubble(error.message, "assistant");
  } finally {
    button.disabled = false;
    input.focus();
  }
});
