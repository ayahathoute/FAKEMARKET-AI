const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");
const chatSuggestions = document.getElementById("chatSuggestions");
const clearChatBtn = document.getElementById("clearChatBtn");

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[ch]);
}

function getStoredContext() {
    try {
        const raw = sessionStorage.getItem("fakemarket_last_analysis");
        return raw ? JSON.parse(raw) : null;
    } catch (e) {
        return null;
    }
}

function appendChatMessage(text, sender) {
    const div = document.createElement("div");
    div.className = sender === "user" ? "user-message" : "bot-message";
    div.innerHTML = escapeHTML(text).replace(/\n/g, "<br>");
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendChatQuestion(question) {
    const trimmed = question.trim();
    if (!trimmed) return;

    appendChatMessage(trimmed, "user");
    chatInput.value = "";

    const typingDiv = document.createElement("div");
    typingDiv.className = "bot-message typing-indicator";
    typingDiv.textContent = "FakeMarket AI réfléchit...";
    chatMessages.appendChild(typingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                message: trimmed,
                context: getStoredContext()
            })
        });
        const data = await response.json();
        typingDiv.remove();
        appendChatMessage(data.reply || "Désolé, je n'ai pas pu répondre.", "bot");
    } catch (error) {
        typingDiv.remove();
        appendChatMessage("Erreur de connexion avec l'assistant IA.", "bot");
    }
}

if (chatForm) {
    chatForm.addEventListener("submit", function (event) {
        event.preventDefault();
        sendChatQuestion(chatInput.value);
    });
}

if (chatSuggestions) {
    chatSuggestions.addEventListener("click", function (event) {
        const btn = event.target.closest(".suggestion-chip");
        if (btn && btn.dataset.question) {
            sendChatQuestion(btn.dataset.question);
        }
    });
}

if (clearChatBtn) {
    clearChatBtn.addEventListener("click", function () {
        chatMessages.innerHTML = `
            <div class="bot-message">
                Discussion réinitialisée ! Posez-moi une nouvelle question sur un téléphone, un prix ou votre dernière analyse.
            </div>
        `;
    });
}
