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

// Block future dates in the date picker. Any date input with data-no-future
// gets max set to today's local date, so later days cannot be selected.
(function () {
    var now = new Date();
    var pad = function (n) { return String(n).padStart(2, "0"); };
    var today = now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-" + pad(now.getDate());
    document.querySelectorAll('input[type="date"][data-no-future]').forEach(function (input) {
        input.max = today;
    });
})();

// Ask for confirmation before submitting. Any form with data-confirm="<message>"
// is blocked unless the user clicks OK in the dialog.
document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form.dataset || !form.dataset.confirm) return;
    if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
    }
});
