(() => {
  "use strict";

  const $ = id => document.getElementById(id);
  let csrf = sessionStorage.getItem("astra_csrf") || "";

  const statusLabels = {
    new: "Nowe",
    reviewed: "Wstępnie przejrzane",
    proposal: "Oferta przygotowana",
    won: "Przyjęte",
    lost: "Zamknięte"
  };

  const statusTransitions = {
    new: ["reviewed", "lost"],
    reviewed: ["proposal", "lost"],
    proposal: ["won", "lost"],
    won: [],
    lost: []
  };

  const headers = () => ({
    "Content-Type": "application/json",
    "X-CSRF-Token": csrf
  });

  async function api(path, options = {}) {
    const response = await fetch(path, {
      credentials: "same-origin",
      ...options
    });
    let data = {};
    try {
      data = await response.json();
    } catch {
      // Keep the generic error below for non-JSON responses.
    }
    if (!response.ok) {
      throw new Error(data.error || "Błąd połączenia z serwerem.");
    }
    return data;
  }

  function addDetail(list, label, value) {
    if (value === null || value === undefined || value === "") return;
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = label;
    description.textContent = String(value);
    row.append(term, description);
    list.append(row);
  }

  function formatMoney(minor) {
    if (!Number.isSafeInteger(minor) || minor < 0) return "—";
    return new Intl.NumberFormat("pl-PL", {
      style: "currency",
      currency: "PLN"
    }).format(minor / 100);
  }

  function buildReviewDetails(review) {
    if (!review || typeof review !== "object" || Array.isArray(review)) return null;
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    const list = document.createElement("dl");
    summary.textContent = "Wstępna analiza zgłoszenia";
    const actions = {
      manual_scope_review: "Wymaga ręcznego doprecyzowania zakresu.",
      prepare_human_approved_proposal: "Można przygotować projekt oferty do zatwierdzenia."
    };
    addDetail(list, "Następny krok", actions[review.next_action] || "Wymaga ręcznej weryfikacji.");
    if (Array.isArray(review.missing_information) && review.missing_information.length) {
      addDetail(list, "Brakujące informacje", review.missing_information.join(", "));
    } else {
      addDetail(list, "Brakujące informacje", "Nie wykryto brakujących pól formularza.");
    }
    addDetail(list, "Zakres", review.execution_policy === "no_customer_code_execution_no_ai_no_external_contact"
      ? "Analiza formularza bez uruchamiania kodu klienta, bez AI i bez kontaktu zewnętrznego."
      : "Analiza wymaga ręcznego sprawdzenia.");
    details.append(summary, list);
    return details;
  }

  function buildOrderDetails(order, role) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    const list = document.createElement("dl");
    summary.textContent = "Szczegóły zamówienia";
    addDetail(list, "Usługa", order.service);
    addDetail(list, "Rodzaj", order.detail);
    addDetail(list, "Styl", order.style);
    addDetail(list, "Złożoność", order.complexity);
    addDetail(list, "Opis", order.description);
    if (role === "admin") addDetail(list, "E-mail klienta", order.email);

    if (order.requirements && typeof order.requirements === "object" && !Array.isArray(order.requirements)) {
      for (const [key, value] of Object.entries(order.requirements)) {
        addDetail(list, "Wymagania — " + key, value);
      }
    }

    if (Number.isSafeInteger(order.estimate_min_minor) && Number.isSafeInteger(order.estimate_max_minor)) {
      addDetail(list, "Orientacyjny przedział", formatMoney(order.estimate_min_minor) + " – " + formatMoney(order.estimate_max_minor));
    }

    if (order.payment && typeof order.payment === "object") {
      addDetail(list, "Płatność", order.payment.status === "succeeded" ? "Opłacone" : "Oczekuje na płatność");
    }
    details.append(summary, list);
    if (order.payment && order.payment.status === "pending" && typeof order.payment.checkout_url === "string") {
      try {
        const checkout = new URL(order.payment.checkout_url);
        if (checkout.protocol === "https:" && ["www.sandbox.paypal.com", "www.paypal.com"].includes(checkout.hostname)) {
          const link = document.createElement("a");
          link.href = checkout.href;
          link.rel = "noopener noreferrer";
          link.textContent = role === "admin" ? "Otwórz link płatności" : "Przejdź do bezpiecznej płatności";
          details.append(link);
        }
      } catch {
        // Ignore invalid provider URLs.
      }
    }
    const review = buildReviewDetails(order.intake_review);
    if (review) details.append(review);
    return details;
  }


  async function handlePaypalReturn(user) {
    const current = new URL(window.location.href);
    const paymentState = current.searchParams.get("payment");
    if (!paymentState) return;
    const ordersError = $("orders-error");
    if (paymentState === "cancelled") {
      ordersError.textContent = "Płatność została anulowana. Możesz wrócić do zamówienia i ponowić próbę.";
      current.searchParams.delete("payment");
      current.searchParams.delete("order_id");
      current.searchParams.delete("token");
      window.history.replaceState(null, "", current.pathname + current.search + current.hash);
      return;
    }
    if (paymentState !== "success") return;
    const orderId = current.searchParams.get("order_id") || "";
    const paypalOrderId = current.searchParams.get("token") || "";
    if (!/^[0-9a-f-]{36}$/i.test(orderId) || !/^[A-Z0-9]{10,32}$/.test(paypalOrderId)) {
      ordersError.textContent = "Nie udało się zweryfikować powrotu z PayPal. Nie oznaczono zamówienia jako opłaconego.";
      return;
    }
    try {
      const result = await api("/api/cloud/orders/" + encodeURIComponent(orderId) + "/capture", {
        method: "POST",
        headers: headers(),
        body: JSON.stringify({ paypal_order_id: paypalOrderId })
      });
      ordersError.textContent = result.already_settled
        ? "Ta płatność została już potwierdzona."
        : "PayPal zakończył przechwycenie płatności. Czekamy na zweryfikowany webhook, który zaktualizuje księgę.";
      current.searchParams.delete("payment");
      current.searchParams.delete("order_id");
      current.searchParams.delete("token");
      window.history.replaceState(null, "", current.pathname + current.search + current.hash);
      await loadOrders(user.role);
    } catch (failure) {
      ordersError.textContent = failure instanceof Error
        ? failure.message
        : "Nie udało się zakończyć płatności. Nie oznaczono jej jako opłaconej.";
    }
  }

  function showAccount(user) {
    $("auth").classList.add("hidden");
    $("account").classList.remove("hidden");
    $("identity").textContent = user.email + " · " + user.role;
    $("role-note").textContent = user.role === "admin"
      ? "Widok administratora — możesz przeglądać zgłoszenia i aktualizować ich status."
      : "Tutaj zobaczysz swoje zapytania i status realizacji.";
    loadOrders(user.role);
    handlePaypalReturn(user);
    if (user.role === "admin") { $("leads-card").classList.remove("hidden"); loadLeads(); }
  }

  async function loadLeads() {
    const host = $("leads");
    const error = $("leads-error");
    error.textContent = "";
    host.replaceChildren();
    try {
      const data = await api("/api/cloud/leads");
      if (!Array.isArray(data.leads) || data.leads.length === 0) {
        host.textContent = "Nie ma jeszcze nowych zapytań ze strony.";
        return;
      }
      for (const lead of data.leads) {
        const item = document.createElement("article");
        item.className = "order";
        const heading = document.createElement("h3");
        heading.textContent = String(lead.name || "Nowe zapytanie") + " · " + String(lead.service || "");
        const meta = document.createElement("p");
        meta.className = "muted";
        meta.textContent = "Nr " + String(lead.id) + " · " + new Date(lead.created_at).toLocaleString("pl-PL");
        const contact = document.createElement("p");
        contact.textContent = "Kontakt: " + String(lead.email || "");
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        const list = document.createElement("dl");
        summary.textContent = "Szczegóły zapytania";
        for (const [label,value] of [["Rodzaj",lead.detail],["Styl",lead.style],["Złożoność",lead.complexity],["Opis",lead.description],["Wymagania",JSON.stringify(lead.requirements || {})],["Szacunkowy zakres",formatMoney(lead.estimate_min_minor)+" – "+formatMoney(lead.estimate_max_minor)]]) addDetail(list,label,value);
        details.append(summary,list);
        item.append(heading,meta,contact,details);
        host.append(item);
      }
    } catch (failure) {
      error.textContent = failure instanceof Error ? failure.message : "Nie udało się pobrać zapytań.";
    }
  }

  function buildMessageThread(orderId) {
    const details = document.createElement("details");
    details.className = "message-thread";
    const summary = document.createElement("summary");
    summary.textContent = "Wiadomości";
    const content = document.createElement("div");
    content.className = "message-thread-content";
    const list = document.createElement("div");
    list.className = "message-list";
    list.setAttribute("aria-live", "polite");
    const refreshButton = document.createElement("button");
    refreshButton.type = "button";
    refreshButton.className = "secondary";
    refreshButton.textContent = "Odśwież wiadomości";
    const error = document.createElement("p");
    error.className = "error";
    error.setAttribute("role", "alert");
    const form = document.createElement("form");
    const input = document.createElement("textarea");
    input.maxLength = 4000;
    input.required = true;
    input.rows = 3;
    input.placeholder = "Napisz wiadomość (maks. 4000 znaków)";
    input.setAttribute("aria-label", "Treść wiadomości");
    const send = document.createElement("button");
    send.type = "submit";
    send.textContent = "Wyślij wiadomość";
    form.append(input, send);
    content.append(refreshButton, list, error, form);
    details.append(summary, content);

    let loaded = false;
    let loading = false;
    async function refresh() {
      if (loading) return;
      loading = true;
      error.textContent = "";
      try {
        const data = await api("/api/cloud/orders/" + encodeURIComponent(orderId) + "/messages");
        if (!Array.isArray(data.messages)) throw new Error("Serwer zwrócił nieprawidłową historię wiadomości.");
        list.replaceChildren();
        if (data.messages.length === 0) {
          const empty = document.createElement("p");
          empty.className = "muted";
          empty.textContent = "Nie ma jeszcze wiadomości w tym wątku.";
          list.append(empty);
        }
        for (const message of data.messages) {
          const entry = document.createElement("article");
          entry.className = "message";
          const meta = document.createElement("p");
          meta.className = "muted";
          const author = String(message.author_id || "użytkownik").slice(0, 8);
          const timestamp = new Date(message.created_at);
          meta.textContent = author + " · " + (Number.isNaN(timestamp.getTime()) ? "" : timestamp.toLocaleString("pl-PL"));
          const body = document.createElement("p");
          body.textContent = typeof message.body === "string" ? message.body : "";
          entry.append(meta, body);
          list.append(entry);
        }
        loaded = true;
      } catch (failure) {
        error.textContent = failure instanceof Error ? failure.message : "Nie udało się pobrać wiadomości.";
      } finally {
        loading = false;
      }
    }

    details.addEventListener("toggle", () => {
      if (details.open && !loaded) void refresh();
    });
    refreshButton.addEventListener("click", () => {
      loaded = false;
      void refresh();
    });
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const body = input.value.trim();
      if (!body || body.length > 4000) {
        error.textContent = "Wiadomość musi zawierać od 1 do 4000 znaków.";
        return;
      }
      send.disabled = true;
      error.textContent = "";
      try {
        await api("/api/cloud/orders/" + encodeURIComponent(orderId) + "/messages", {
          method: "POST",
          headers: headers(),
          body: JSON.stringify({ body })
        });
        input.value = "";
        loaded = false;
        await refresh();
      } catch (failure) {
        error.textContent = failure instanceof Error ? failure.message : "Nie udało się wysłać wiadomości.";
      } finally {
        send.disabled = false;
      }
    });
    return details;
  }

  async function loadOrders(role) {
    const host = $("orders");
    const error = $("orders-error");
    error.textContent = "";
    host.replaceChildren();

    try {
      const data = await api("/api/cloud/orders");
      if (!Array.isArray(data.orders) || data.orders.length === 0) {
        host.textContent = "Nie masz jeszcze żadnych zapytań.";
        return;
      }

      for (const order of data.orders) {
        const item = document.createElement("article");
        item.className = "order";

        const heading = document.createElement("h3");
        heading.textContent = String(order.name || "Zamówienie") + " · " + String(order.service || "");
        const meta = document.createElement("p");
        meta.className = "muted";
        meta.textContent = "Nr " + String(order.id) + " · " + new Date(order.created_at).toLocaleString("pl-PL");
        const status = document.createElement("span");
        status.className = "pill";
        status.textContent = statusLabels[order.status] || String(order.status || "Nieznany");

        item.append(heading, meta, status, buildOrderDetails(order, role));
        item.append(buildMessageThread(order.id));

        if (role === "admin") {
          const availableStatuses = [order.status, ...(statusTransitions[order.status] || [])];
          const select = document.createElement("select");
          for (const value of availableStatuses) {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = statusLabels[value] || String(value);
            option.selected = value === order.status;
            select.append(option);
          }
          select.addEventListener("change", async () => {
            const requestedStatus = select.value;
            select.disabled = true;
            try {
              await api("/api/cloud/orders/" + encodeURIComponent(order.id) + "/status", {
                method: "PATCH",
                headers: headers(),
                body: JSON.stringify({ status: requestedStatus })
              });
              await loadOrders(role);
            } catch (failure) {
              error.textContent = failure instanceof Error ? failure.message : "Nie udało się zmienić statusu.";
              select.value = order.status;
              select.disabled = false;
            }
          });
          if (availableStatuses.length > 1) item.append(select);
          if (order.status === "proposal" && (!order.payment || order.payment.status !== "succeeded")) {
            const paymentControls = document.createElement("div");
            const amount = document.createElement("input");
            amount.type = "number";
            amount.min = "1";
            amount.max = "1000000";
            amount.step = "0.01";
            amount.inputMode = "decimal";
            amount.setAttribute("aria-label", "Kwota do zapłaty w PLN");
            amount.value = Number.isSafeInteger(order.estimate_max_minor)
              ? (order.estimate_max_minor / 100).toFixed(2) : "100.00";
            const paymentButton = document.createElement("button");
            paymentButton.type = "button";
            paymentButton.textContent = "Utwórz link do płatności";
            paymentButton.addEventListener("click", async () => {
              const value = Number(amount.value);
              const minor = Math.round(value * 100);
              if (!Number.isFinite(value) || !Number.isSafeInteger(minor) || minor < 100 || minor > 100000000) {
                error.textContent = "Podaj kwotę od 1 do 1 000 000 PLN.";
                return;
              }
              paymentButton.disabled = true;
              error.textContent = "";
              try {
                const payment = await api("/api/cloud/orders/" + encodeURIComponent(order.id) + "/checkout", {
                  method: "POST", headers: headers(), body: JSON.stringify({ amount_minor: minor })
                });
                const checkout = new URL(payment.checkout_url);
                if (checkout.protocol !== "https:" || !["www.sandbox.paypal.com", "www.paypal.com"].includes(checkout.hostname)) {
                  throw new Error("Serwer zwrócił nieprawidłowy adres płatności.");
                }
                const link = document.createElement("a");
                link.href = checkout.href;
                link.rel = "noopener noreferrer";
                link.textContent = "Otwórz bezpieczny link płatności (" + formatMoney(payment.amount_minor) + ")";
                paymentControls.replaceChildren(link);
                order.payment = { amount_minor: payment.amount_minor, currency: payment.currency, status: "pending", checkout_url: payment.checkout_url };
              } catch (failure) {
                error.textContent = failure instanceof Error ? failure.message : "Nie udało się utworzyć płatności.";
                paymentButton.disabled = false;
              }
            });
            paymentControls.append(amount, paymentButton);
            item.append(paymentControls);
          }
        }
        host.append(item);
      }
    } catch (failure) {
      error.textContent = failure instanceof Error ? failure.message : "Nie udało się pobrać zamówień.";
    }
  }

  $("login").addEventListener("submit", async event => {
    event.preventDefault();
    $("auth-error").textContent = "";
    try {
      const data = await api("/api/cloud/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: $("login-email").value,
          password: $("login-password").value
        })
      });
      csrf = data.csrf;
      sessionStorage.setItem("astra_csrf", csrf);
      showAccount(data.user);
      const back = sessionStorage.getItem("astra_return_to");
      if (back) {
        sessionStorage.removeItem("astra_return_to");
        window.location.href = back;
      }
    } catch (failure) {
      $("auth-error").textContent = failure instanceof Error ? failure.message : "Nie udało się zalogować.";
    }
  });

  $("logout").addEventListener("click", async () => {
    try {
      await api("/api/cloud/logout", {
        method: "POST",
        headers: headers(),
        body: "{}"
      });
    } finally {
      csrf = "";
      sessionStorage.removeItem("astra_csrf");
      $("account").classList.add("hidden");
      $("auth").classList.remove("hidden");
    }
  });

  async function restoreSession() {
    if (!csrf) return;
    try {
      const data = await api("/api/cloud/me");
      showAccount(data.user);
    } catch {
      csrf = "";
      sessionStorage.removeItem("astra_csrf");
    }
  }

  restoreSession();
})();
