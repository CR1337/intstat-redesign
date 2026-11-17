// Browser-side helpers: remembered settings, menu visibility per role, copying text.
(function () {
  // the corporate design is light only, whatever the system prefers
  document.documentElement.setAttribute("data-bs-theme", "light");

  const SETTINGS_KEY = "intstat2-settings";

  function loadSettings() {
    try {
      return JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
    } catch (e) {
      return {};
    }
  }

  $(document).on("shiny:connected", function () {
    Shiny.setInputValue("stored_settings", loadSettings());
  });

  // {user: "write-1", settings: {...}} -> merged into the settings of that user
  Shiny.addCustomMessageHandler("store-settings", function (message) {
    const all = loadSettings();
    all[message.user] = Object.assign(all[message.user] || {}, message.settings);
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(all));
    } catch (e) {
      // private windows may refuse storage; settings are then simply not remembered
    }
  });

  // {hidden: ["capture", "users"]} -> hides those navbar entries (by their value), shows all others
  Shiny.addCustomMessageHandler("set-nav-hidden", function (message) {
    document.querySelectorAll(".navbar [data-value]").forEach(function (link) {
      const item = link.closest("li") || link;
      item.classList.toggle("d-none", message.hidden.includes(link.dataset.value));
    });
  });

  // a page opened from elsewhere (e.g. the search) must not leave its menu open
  $(document).on("shown.bs.tab", ".navbar", function () {
    document.querySelectorAll(".navbar .dropdown-menu.show").forEach(function (menu) {
      const toggle = menu.parentElement.querySelector(".dropdown-toggle");
      if (toggle) {
        bootstrap.Dropdown.getOrCreateInstance(toggle).hide();
      }
      menu.classList.remove("show");
    });
  });

  // Enter in the login dialog logs in; the typed values are sent first, because text inputs
  // only report their value after a short pause and the click would otherwise overtake them
  $(document).on("keydown", "#login-user, #login-password", function (event) {
    if (event.key !== "Enter") {
      return;
    }
    event.preventDefault();
    Shiny.setInputValue("login-user", $("#login-user").val());
    Shiny.setInputValue("login-password", $("#login-password").val());
    $("#login-login").trigger("click");
  });

  // navigator.clipboard only exists on https and localhost; on a plain http intranet server
  // the old copy command is the only way
  function copyWithSelection(text) {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      document.execCommand("copy");
    } catch (e) {
      // the notification still shows the text, so it can be copied by hand
    }
    area.remove();
  }

  Shiny.addCustomMessageHandler("copy-text", function (text) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).catch(function () {
        copyWithSelection(text);
      });
    } else {
      copyWithSelection(text);
    }
  });
})();
