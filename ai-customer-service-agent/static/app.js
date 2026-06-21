let currentSessionId = null;

const chatForm = document.querySelector("#chatForm");
const questionInput = document.querySelector("#questionInput");
const chatMessages = document.querySelector("#chatMessages");

const metaPanel = document.querySelector("#metaPanel");
const categoryText = document.querySelector("#categoryText");
const humanText = document.querySelector("#humanText");
const missingText = document.querySelector("#missingText");
const llmText = document.querySelector("#llmText");

function createMessageElement(role) {
  const message = document.createElement("article");
  message.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  message.appendChild(bubble);
  chatMessages.appendChild(message);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return bubble;
}

function setLoading(isLoading) {
  const button = chatForm.querySelector("button");
  button.disabled = isLoading;
  questionInput.disabled = isLoading;
  button.textContent = isLoading ? "发送中" : "发送";
}

function updateMeta(data) {
  metaPanel.hidden = false;
  categoryText.textContent = data.category || "-";
  humanText.textContent = data.need_human ? "是" : "否";
  missingText.textContent =
    data.missing_fields && data.missing_fields.length > 0
      ? data.missing_fields.join("、")
      : "无";
  llmText.textContent = data.llm_used ? "大模型" : "本地兜底";
}

// ── Non-streaming (fallback for older browsers) ───────────────────────

async function sendQuestion(question) {
  const body = { question };
  if (currentSessionId) {
    body.session_id = currentSessionId;
  }

  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(errorText || "请求失败");
  }

  return response.json();
}

// ── SSE streaming ─────────────────────────────────────────────────────

function supportsSSE() {
  return typeof ReadableStream !== "undefined" && typeof TextDecoder !== "undefined";
}

async function sendQuestionStream(question) {
  const body = { question };
  if (currentSessionId) {
    body.session_id = currentSessionId;
  }

  const response = await fetch("/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(errorText || "请求失败");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const assistantBubble = createMessageElement("assistant");
  assistantBubble.textContent = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Process complete SSE events (delimited by double newline)
    const parts = buffer.split("\n\n");
    buffer = parts.pop(); // keep incomplete part in buffer

    for (const part of parts) {
      const lines = part.split("\n");
      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;

        try {
          const event = JSON.parse(line.slice(6));

          switch (event.type) {
            case "status":
              updateMeta(event);
              break;

            case "token":
              assistantBubble.textContent += event.content;
              chatMessages.scrollTop = chatMessages.scrollHeight;
              break;

            case "done":
              // Ensure final text is complete
              if (event.answer) {
                assistantBubble.textContent = event.answer;
              }
              updateMeta(event);
              if (event.session_id) {
                currentSessionId = event.session_id;
              }
              chatMessages.scrollTop = chatMessages.scrollHeight;
              break;

            case "error":
              assistantBubble.textContent = event.message || "服务暂时不可用，请稍后重试。";
              chatMessages.scrollTop = chatMessages.scrollHeight;
              break;
          }
        } catch (e) {
          // Ignore malformed events
          console.warn("Failed to parse SSE event:", line, e);
        }
      }
    }
  }
}

// ── Form handler ───────────────────────────────────────────────────────

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const question = questionInput.value.trim();
  if (!question) return;

  createMessageElement("user").textContent = question;
  questionInput.value = "";
  setLoading(true);

  try {
    if (supportsSSE()) {
      await sendQuestionStream(question);
    } else {
      const data = await sendQuestion(question);
      createMessageElement("assistant").textContent = data.answer;
      updateMeta(data);
      if (data.session_id) {
        currentSessionId = data.session_id;
      }
    }
  } catch (error) {
    createMessageElement("assistant").textContent =
      "抱歉，服务暂时不可用，请稍后重试。";
    console.error(error);
  } finally {
    setLoading(false);
    questionInput.focus();
  }
});

questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
