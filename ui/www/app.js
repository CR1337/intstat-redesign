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

  // "?" buttons (help.py): the explanation is in the button's data attributes and opens in a Bootstrap popover.
  // A second click, ✕, Escape or a click elsewhere closes it, and opening one closes the others.
  const HELP_ALLOW = Object.assign({}, bootstrap.Popover.Default.allowList, {
    button: ["type", "aria-label"],
  });

  function escapeHtml(text) {
    const element = document.createElement("span");
    element.textContent = text;
    return element.innerHTML;
  }

  function helpPopover(button) {
    return bootstrap.Popover.getOrCreateInstance(button, {
      trigger: "manual",
      html: true,
      placement: "auto",
      container: "body",
      customClass: "help-popover",
      allowList: HELP_ALLOW,
      title: function () {
        return escapeHtml(button.dataset.helpTitle) +
          '<button type="button" class="btn-close help-close" aria-label="' + escapeHtml(button.dataset.helpClose) + '"></button>';
      },
      content: function () {
        return button.dataset.helpContent;
      },
    });
  }

  function hideHelp(except) {
    document.querySelectorAll(".help-btn[aria-describedby]").forEach(function (button) {
      const popover = button === except ? null : bootstrap.Popover.getInstance(button);
      if (popover) {
        popover.hide();
      }
    });
    // a popover whose button was re-rendered by Shiny has no button any more
    document.querySelectorAll(".popover.help-popover").forEach(function (tip) {
      if (!document.querySelector('.help-btn[aria-describedby="' + tip.id + '"]')) {
        tip.remove();
      }
    });
  }

  document.addEventListener("click", function (event) {
    if (event.target.closest(".help-close")) {
      hideHelp(null);
      return;
    }
    const button = event.target.closest(".help-btn");
    if (button) {
      // inside a label, the click must not also open or tick the input
      event.preventDefault();
      hideHelp(button);
      helpPopover(button).toggle();
      return;
    }
    if (!event.target.closest(".popover")) {
      hideHelp(null);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && document.querySelector(".popover.help-popover")) {
      hideHelp(null);
    }
  });
})();
