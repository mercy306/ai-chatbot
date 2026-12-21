
// Chat elements
const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const chatMessages = document.getElementById("chat-messages");

let conversationId = null;

// Get Django CSRF token
function getCSRFToken() {
    return document.cookie
        .split("; ")
        .find(row => row.startsWith("csrftoken="))
        ?.split("=")[1];
}

// Display messages
function addMessage(text, sender) {
    const messageElement = document.createElement("div");

    messageElement.classList.add("message", sender);
    if (sender === "assistant") {
    messageElement.innerHTML = DOMPurify.sanitize(
        marked.parse(text)
    );
} else {
    messageElement.textContent = text;
}

    chatMessages.appendChild(messageElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return messageElement;
}

// Send chat messages

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();

    if (!message) return;

    addMessage(message, "user");
    messageInput.value = "";

    const thinkingMessage = addMessage("", "assistant");
    let assistantText = "";

    try {
        const response = await fetch("/api/chat/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken()
            },
            credentials: "same-origin",
            body: JSON.stringify({
                message: message,
                conversation_id: conversationId
            })
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.error || "Something went wrong.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });

            const lines = buffer.split("\n");
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.trim()) continue;

                const data = JSON.parse(line);

                if (data.error) {
                    throw new Error(data.error);
                }

                if (data.text) {

                    assistantText += data.text;

                     thinkingMessage.innerHTML = DOMPurify.sanitize(
                           marked.parse(assistantText)
           );
                    
                  chatMessages.scrollTop = chatMessages.scrollHeight;
                    if (data.conversation_id) {
    conversationId = data.conversation_id;
}
                }
            }
        }

        buffer += decoder.decode();

        if (buffer.trim()) {
            const data = JSON.parse(buffer);
            if (data.error) throw new Error(data.error);
            if (data.text) {
    assistantText += data.text;

    thinkingMessage.innerHTML = DOMPurify.sanitize(
        marked.parse(assistantText)
    );
}
        }

    } catch (error) {
        thinkingMessage.textContent = error.message;
    }
});

// Login elements



