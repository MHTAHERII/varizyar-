(function () {
  "use strict";

  var cfg = window.VarizYarPaymentConfig;
  if (!cfg) return;

  var countdownEl = document.getElementById("varizyar-countdown");
  var bannerEl = document.getElementById("varizyar-status-banner");
  var statusTextEl = document.getElementById("varizyar-status-text");
  var expiredActionsEl = document.getElementById("varizyar-expired-actions");

  function toPersianDigits(str) {
    var fa = ["۰", "۱", "۲", "۳", "۴", "۵", "۶", "۷", "۸", "۹"];
    return String(str).replace(/\d/g, function (d) {
      return fa[Number(d)];
    });
  }

  // Copy buttons (FR-27)
  document.querySelectorAll(".varizyar-copy-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var val = btn.getAttribute("data-copy") || "";
      var original = btn.textContent;

      function markCopied() {
        btn.classList.add("is-copied");
        btn.textContent = "کپی شد ✓";
        window.setTimeout(function () {
          btn.classList.remove("is-copied");
          btn.textContent = original;
        }, 1600);
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(val).then(markCopied).catch(function () {
          fallbackCopy(val, markCopied);
        });
      } else {
        fallbackCopy(val, markCopied);
      }
    });
  });

  function fallbackCopy(text, onDone) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      onDone();
    } finally {
      document.body.removeChild(ta);
    }
  }

  var pollTimer = null;
  var countdownTimer = null;
  var finished = false;

  function setBanner(kind, message) {
    if (!bannerEl || !statusTextEl) return;
    bannerEl.className = "varizyar-status-banner varizyar-status-banner--" + kind;
    var spinner = bannerEl.querySelector(".varizyar-spinner");
    if (spinner) {
      spinner.style.display = kind === "pending" ? "inline-block" : "none";
    }
    statusTextEl.textContent = message;
  }

  // Live countdown timer (FR-27)
  var expiresMs = cfg.expiresAt ? Date.parse(cfg.expiresAt) : NaN;
  function tickCountdown() {
    if (!countdownEl || Number.isNaN(expiresMs)) return;
    var diffSec = Math.max(0, Math.floor((expiresMs - Date.now()) / 1000));
    var mins = Math.floor(diffSec / 60);
    var secs = diffSec % 60;
    var formatted =
      String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
    countdownEl.textContent = toPersianDigits(formatted);

    if (diffSec === 0 && !finished) {
      setBanner(
        "expired",
        "مهلت پرداخت این مبلغ یکتا به پایان رسید. اگر قبلاً واریز کرده‌اید چند لحظه صبر کنید یا مبلغ یکتای جدید بگیرید."
      );
      if (expiredActionsEl) expiredActionsEl.hidden = false;
    }
  }

  tickCountdown();
  countdownTimer = window.setInterval(tickCountdown, 1000);

  // Secure server-side polling using ONLY order_id and WooCommerce order_key (FR-28)
  function pollStatus() {
    if (finished) return;
    var sep = cfg.pollUrl.indexOf("?") === -1 ? "?" : "&";
    var url =
      cfg.pollUrl +
      sep +
      "order_id=" +
      encodeURIComponent(cfg.orderId) +
      "&key=" +
      encodeURIComponent(cfg.orderKey) +
      "&nonce=" +
      encodeURIComponent(cfg.nonce || "");

    fetch(url, { credentials: "same-origin", cache: "no-store" })
      .then(function (res) {
        return res.json();
      })
      .then(function (payload) {
        if (!payload || !payload.success || !payload.data) return;
        var st = payload.data.status;

        if (st === "confirmed") {
          if (expiredActionsEl) expiredActionsEl.hidden = true;

          var orderStatus = payload.data.order_status;
          if (orderStatus === "processing" || orderStatus === "completed") {
            finished = true;
            if (pollTimer) window.clearInterval(pollTimer);
            if (countdownTimer) window.clearInterval(countdownTimer);
            setBanner(
              "confirmed",
              "پرداخت شما با موفقیت تأیید شد! در حال انتقال به صفحه رسید سفارش..."
            );
            window.setTimeout(function () {
              window.location.href = payload.data.redirect_url || cfg.returnUrl;
            }, 1200);
          } else {
            // Webhook in flight (milliseconds away) — keep polling until WC updates order
            setBanner(
              "confirmed",
              "واریز شما شناسایی شد؛ در حال ثبت نهایی سفارش..."
            );
          }
        } else if (st === "expired") {
          setBanner(
            "expired",
            "مهلت پرداخت این مبلغ یکتا منقضی شده است. می‌توانید مبلغ یکتای جدید دریافت کنید."
          );
          if (expiredActionsEl) expiredActionsEl.hidden = false;
        }
      })
      .catch(function () {
        // Transient network hiccup; retry on next poll tick
      });
  }

  pollTimer = window.setInterval(pollStatus, cfg.pollInterval || 3000);
  pollStatus();
})();
