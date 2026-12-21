const themeToggle = document.getElementById("themeToggle");
const themeIcon = document.getElementById("themeIcon");
const themeLabel = document.getElementById("themeLabel");

function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    if (themeIcon && themeLabel) {
        if (theme === "light") {
            themeIcon.textContent = "☾";
            themeLabel.textContent = "Sombre";
        } else {
            themeIcon.textContent = "☀";
            themeLabel.textContent = "Clair";
        }
    }
}

applyTheme(localStorage.getItem("fakemarket-theme") || "dark");

if (themeToggle) {
    themeToggle.addEventListener("click", function () {
        const current = document.documentElement.getAttribute("data-theme");
        const next = current === "dark" ? "light" : "dark";
        localStorage.setItem("fakemarket-theme", next);
        applyTheme(next);
    });
}
