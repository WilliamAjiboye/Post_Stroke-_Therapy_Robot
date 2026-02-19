function setText(id, value) {
    const elem = document.getElementById(id);
    if (elem) elem.textContent = value;
}

function getCsrfToken() {
    const elem = document.querySelector('meta[name="csrf-token"]');
    return elem ? elem.getAttribute("content") : "";
}

function showMessage(message, isError = false) {
    const elem = document.getElementById("profile-message");
    if (!elem) return;
    elem.textContent = message;
    elem.style.color = isError ? "#fca5a5" : "#7d9ab5";
}

async function postJSON(url, payload = {}) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": getCsrfToken()
        },
        body: JSON.stringify(payload)
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.ok === false) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body;
}

function bindAccountForm() {
    const form = document.getElementById("account-form");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const data = new FormData(form);
        const payload = {
            username: (data.get("username") || "").toString(),
            email: (data.get("email") || "").toString(),
        };
        try {
            const result = await postJSON("/api/profile/account", payload);
            showMessage(result.message, false);
            setText("profile-username", result.username);
            setText("profile-email", result.email);
            setText("display-name", `Hi ${result.display_name}`);
            setText("avatar-initial", result.avatar_initial);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}

function bindPasswordForm() {
    const form = document.getElementById("password-form");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const data = new FormData(form);
        const payload = {
            current_password: (data.get("current_password") || "").toString(),
            new_password: (data.get("new_password") || "").toString(),
            confirm_password: (data.get("confirm_password") || "").toString(),
        };
        try {
            const result = await postJSON("/api/profile/password", payload);
            showMessage(result.message, false);
            form.reset();
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}

function bindVerifyForm() {
    const form = document.getElementById("verify-form");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const data = new FormData(form);
        const payload = {password: (data.get("password") || "").toString()};
        try {
            const result = await postJSON("/api/profile/verify", payload);
            showMessage(result.message, false);
            setText("account-status", "Verified");
            form.reset();
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}

bindAccountForm();
bindPasswordForm();
bindVerifyForm();
