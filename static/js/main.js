// main.js — students will add JavaScript here as features are built

// Show/hide password toggle. Any button with data-password-toggle="<input id>"
// flips its input between type="password" and type="text".
document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
        var input = document.getElementById(button.dataset.passwordToggle);
        if (!input) return;

        var showing = input.type === "password";
        input.type = showing ? "text" : "password";
        button.setAttribute("aria-pressed", String(showing));
        button.setAttribute("aria-label", showing ? "Hide password" : "Show password");
    });
});
