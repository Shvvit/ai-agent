(() => {
  "use strict";
  const form = document.getElementById("order-form");
  if (!form) return;
  const steps = [...document.querySelectorAll(".form-step")];
  const next = document.getElementById("next-button");
  const back = document.getElementById("back-button");
  const error = document.getElementById("form-error");
  const serviceOptions = document.getElementById("service-options");
  const titles = {website:"Jaki rodzaj strony?",app:"Jaką aplikację chcesz stworzyć?",automation:"Co chcesz zautomatyzować?"};
  const options = {
    website:[["landing","Landing page"],["business","Strona firmowa"],["portfolio","Portfolio"],["store","Sklep internetowy"]],
    app:[["dashboard","Panel / dashboard"],["booking","Rezerwacje"],["client","Panel klienta"],["custom","Inny system"]],
    automation:[["workflow","Automatyzacja procesu"],["integration","Integracja usług"],["reports","Raporty i zestawienia"],["custom","Inne zadanie"]]
  };
  const ranges = {website:{landing:[200,400],business:[350,800],portfolio:[250,600],store:[900,1800]},app:{dashboard:[500,1000],booking:[600,1300],client:[700,1500],custom:[500,1800]},automation:{workflow:[100,300],integration:[150,450],reports:[100,350],custom:[150,700]}};
  const requirementFields = {
    website:[["pages","Jakie podstrony lub sekcje są potrzebne?","Np. Start, O nas, Oferta, Cennik, Kontakt"],["features","Jakie funkcje ma mieć strona?","Np. formularz, galeria, mapa, blog, rezerwacje"]],
    app:[["users","Kto będzie korzystać z aplikacji?","Np. administrator, pracownik, klient"],["workflow","Jakie zadanie ma wykonywać aplikacja?","Opisz najważniejszy proces krok po kroku"]],
    automation:[["current_tools","Jakich programów lub usług teraz używasz?","Np. arkusz, poczta, CRM, system faktur"],["trigger","Co uruchamia automatyzację i jaki ma być efekt?","Np. nowy formularz → wpis w CRM → powiadomienie"]]
  };
  let step = 0, service = "website", detail = "landing", style = "modern", imageUrl = null;
  const price = (range) => range.map(v => v.toLocaleString("pl-PL") + " zł").join("–");
  function renderOptions() {
    document.getElementById("details-title").textContent = titles[service];
    serviceOptions.replaceChildren();
    renderRequirementFields();
    for (const [value,label] of options[service]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "option-choice" + (detail === value ? " selected" : "");
      button.textContent = label;
      button.setAttribute("aria-pressed", String(detail === value));
      button.addEventListener("click", () => { detail = value; renderOptions(); updateEstimate(); });
      serviceOptions.append(button);
    }
    updateEstimate();
  }
  function renderRequirementFields() {
    const host = document.getElementById("service-extra-fields");
    host.replaceChildren();
    for (const [key,label,placeholder] of requirementFields[service]) {
      const field = document.createElement("div");
      const title = document.createElement("label");
      title.className = "field-label";
      title.htmlFor = "requirement-" + key;
      title.textContent = label;
      const input = document.createElement("textarea");
      input.id = "requirement-" + key;
      input.name = key;
      input.maxLength = 500;
      input.placeholder = placeholder;
      field.append(title, input);
      host.append(field);
    }
  }
  function updateEstimate() {
    const base = ranges[service][detail] || [200,500];
    const factor = {simple:0.8,standard:1,advanced:1.5}[document.getElementById("project-complexity").value] || 1;
    document.getElementById("estimate-value").textContent = price(base.map(value => Math.round(value * factor / 10) * 10));
  }
  function showStep() {
    steps.forEach((item,index) => item.classList.toggle("active", index === step));
    document.getElementById("step-label").textContent = "KROK " + (step + 1) + " Z 4";
    document.getElementById("step-percent").textContent = ((step + 1) * 25) + "%";
    document.getElementById("progress-fill").style.width = ((step + 1) * 25) + "%";
    back.disabled = step === 0;
    next.textContent = step === 3 ? (sessionStorage.getItem("astra_csrf") ? "Wyślij zapytanie" : "Przygotuj e-mail") : "Dalej →";
    error.textContent = "";
  }
  function validStep() {
    if (step === 3) {
      const name = document.getElementById("customer-name");
      const email = document.getElementById("customer-email");
      const consent = document.getElementById("privacy-consent");
      if (!name.value.trim()) { name.focus(); error.textContent = "Wpisz imię lub nazwę firmy."; return false; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim())) { email.focus(); error.textContent = "Wpisz poprawny adres e-mail."; return false; }
      if (!consent.checked) { consent.focus(); error.textContent = "Zaznacz zgodę na kontakt."; return false; }
    }
    return true;
  }
  document.querySelectorAll('input[name="service"]').forEach(input => input.addEventListener("change", () => {
    service = input.value; detail = options[service][0][0]; renderOptions();
  }));
  document.querySelectorAll(".service-card").forEach(card => card.addEventListener("click", () => {
    service = card.dataset.service;
    detail = options[service][0][0];
    document.querySelector('input[name="service"][value="' + service + '"]').checked = true;
    document.querySelectorAll(".service-card").forEach(item => item.classList.toggle("selected", item === card));
    renderOptions();
    document.getElementById("configurator").scrollIntoView({behavior:"smooth"});
  }));
  document.querySelectorAll(".style-choice").forEach(button => button.addEventListener("click", () => {
    style = button.dataset.style;
    document.querySelectorAll(".style-choice").forEach(item => item.classList.toggle("active", item === button));
    const preview = document.getElementById("style-preview");
    preview.dataset.style = style;
    const copy = {
      modern:["twojamarka.","Dobry pomysł<br>zasługuje na <em>dobrą stronę.</em>"],
      elegant:["atelier.","Prostota ma<br>swoją <em>siłę.</em>"],
      bold:["NOVA!","Nie bój się<br><em>wyróżniać.</em>"],
      friendly:["hej!","Miło Cię<br><em>widzieć.</em>"]
    }[style];
    document.getElementById("preview-brand").textContent = copy[0];
    document.getElementById("preview-title").innerHTML = copy[1];
  }));
  document.getElementById("reference-image").addEventListener("change", event => {
    const file = event.target.files && event.target.files[0];
    const target = document.getElementById("image-preview");
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = null;
    target.replaceChildren();
    target.hidden = true;
    if (!file) return;
    if (!["image/png","image/jpeg","image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024) {
      error.textContent = "Wybierz PNG, JPG lub WebP o rozmiarze do 5 MB.";
      event.target.value = "";
      return;
    }
    imageUrl = URL.createObjectURL(file);
    const img = document.createElement("img");
    img.src = imageUrl;
    img.alt = "Lokalny podgląd zdjęcia inspiracji";
    target.append(img);
    target.hidden = false;
  });
  async function submitOrder() {
    const payload = {
      name: document.getElementById("customer-name").value.trim(),
      email: document.getElementById("customer-email").value.trim(),
      service,
      detail,
      style,
      description: document.getElementById("project-description").value.trim(),
      complexity: document.getElementById("project-complexity").value,
      requirements: Object.fromEntries([...document.querySelectorAll("#service-extra-fields textarea")].map(field => [field.name, field.value.trim()])),
      consent: document.getElementById("privacy-consent").checked
    };
    if (!sessionStorage.getItem("astra_csrf")) {
      const serviceLabels = {website:"Strona internetowa",app:"Aplikacja webowa",automation:"Automatyzacja"};
      const lines = [
        "Dzień dobry,", "",
        "proszę o kontakt w sprawie wyceny projektu.", "",
        "Imię / firma: " + payload.name,
        "E-mail: " + payload.email,
        "Usługa: " + (serviceLabels[payload.service] || payload.service),
        "Rodzaj: " + payload.detail,
        "Styl: " + payload.style,
        "Złożoność: " + payload.complexity,
        "Opis: " + (payload.description || "Nie podano"),
        ...Object.entries(payload.requirements).map(([key,value]) => key + ": " + (value || "Nie podano")),
        "", "Wstępny przedział cenowy ma charakter orientacyjny.", "", "Pozdrawiam"
      ];
      const draft = document.getElementById("email-draft-link");
      draft.href = "https://mail.google.com/mail/?view=cm&fs=1&to=" + encodeURIComponent("platonkindrat@gmail.com") + "&su=" + encodeURIComponent("Zapytanie o projekt Astra") + "&body=" + encodeURIComponent(lines.join("\n"));
      draft.hidden = false;
      form.hidden = true;
      document.getElementById("success-panel").hidden = false;
      document.querySelector("#success-panel h3").textContent = "Szkic zapytania przygotowany";
      document.getElementById("success-message").textContent = "Przygotowaliśmy wiadomość e-mail. Nie została wysłana automatycznie — sprawdź jej treść i kliknij Wyślij. Jeśli aplikacja pocztowa się nie otworzy, użyj przycisku poniżej.";
      return;
    }
    const button = next;
    button.disabled = true;
    button.textContent = "Wysyłanie…";
    error.textContent = "";
    try {
      const response = await fetch("/api/orders", {
        method: "POST",
        headers: {"Content-Type": "application/json", "Accept": "application/json", ...(sessionStorage.getItem("astra_csrf") ? {"X-CSRF-Token": sessionStorage.getItem("astra_csrf")} : {})},
        body: JSON.stringify(payload),
        credentials: "same-origin"
      });
      const result = await response.json();
      if (!response.ok) {
        if (response.status === 401) {
          sessionStorage.setItem("astra_return_to", "/zamowienie/");
          window.location.href = "/panel/";
          throw new Error("Przekierowuję do logowania. Po zalogowaniu wrócisz do konfiguratora.");
        }
        throw new Error(result.error || "Nie udało się wysłać zapytania.");
      }
      const referenceFile = document.getElementById("reference-image").files?.[0];
      const attachmentMessage = referenceFile
        ? " Zdjęcie było tylko podglądem lokalnym i nie zostało wysłane — chmurowe pliki referencyjne nie są jeszcze aktywne."
        : "";
      form.hidden = true;
      const panel = document.getElementById("success-panel");
      panel.querySelector("h3").textContent = "Zapytanie wysłane!";
      const estimateText = result.estimate
        ? " Orientacyjny przedział: " + result.estimate.min_pln + "–" + result.estimate.max_pln + " zł."
        : "";
      document.getElementById("success-message").textContent =
        result.message + estimateText + attachmentMessage + " Numer zgłoszenia: " + result.id;
      panel.hidden = false;
    } catch (failure) {
      error.textContent = failure instanceof Error
        ? failure.message
        : "Nie udało się połączyć z serwerem. Spróbuj ponownie.";
    } finally {
      button.disabled = false;
      button.textContent = "Wyślij zapytanie";
    }
  }
  next.addEventListener("click", () => {
    if (!validStep()) return;
    if (step < 3) { step++; showStep(); }
    else submitOrder();
  });
  back.addEventListener("click", () => { if (step > 0) { step--; showStep(); } });
  document.getElementById("restart-button").addEventListener("click", () => {
    form.reset(); form.hidden = false;
    document.getElementById("success-panel").hidden = true;
    document.getElementById("email-draft-link").hidden = true;
    document.getElementById("email-draft-link").removeAttribute("href");
    step = 0; service = "website"; detail = "landing"; style = "modern";
    document.querySelector('input[name="service"][value="website"]').checked = true;
    document.querySelectorAll(".service-card").forEach((item,index) => item.classList.toggle("selected", index === 0));
    document.querySelectorAll(".style-choice").forEach((item,index) => item.classList.toggle("active", index === 0));
    document.getElementById("style-preview").dataset.style = "modern";
    document.getElementById("preview-brand").textContent = "twojamarka.";
    document.getElementById("preview-title").innerHTML = "Dobry pomysł<br>zasługuje na <em>dobrą stronę.</em>";
    document.getElementById("image-preview").replaceChildren();
    document.getElementById("image-preview").hidden = true;
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = null;
    renderOptions(); showStep();
  });
  document.getElementById("project-complexity").addEventListener("change", updateEstimate);
  renderOptions(); showStep();
})();