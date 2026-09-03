/*
 * Captura de seletores do Guided Buying, sem instalar nada.
 *
 * Como usar:
 *   1. Abra o Guided Buying e navegue ate a tela que voce quer automatizar.
 *   2. Pressione F12 e abra a aba Console.
 *   3. Cole este arquivo inteiro e pressione Enter.
 *   4. O navegador baixa um arquivo captura-ariba.json. Envie esse arquivo.
 *
 * Nada e enviado para lugar nenhum. O arquivo fica na sua pasta de downloads e
 * contem apenas rotulo, nome e identificador dos campos da tela, nunca valores
 * digitados nem dados de fornecedor.
 */
(() => {
  const visivel = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden";
  };

  const rotulo = (el) => {
    if (el.labels && el.labels.length) return el.labels[0].innerText.trim();
    if (el.id) {
      const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (l) return l.innerText.trim();
    }
    const pai = el.closest("label");
    return pai ? pai.innerText.trim() : "";
  };

  // Id gerado dinamicamente muda a cada carregamento e nao serve como seletor.
  const idInstavel = (id) => !id || /\d{3,}|__|uid|ember|ng-|sap-ui-/i.test(id);

  const seletor = (el) => {
    for (const attr of ["data-testid", "data-test", "data-qa", "data-automation-id"]) {
      const v = el.getAttribute(attr);
      if (v) return `[${attr}="${v}"]`;
    }
    if (!idInstavel(el.id)) return `#${CSS.escape(el.id)}`;
    if (el.name) return `${el.tagName.toLowerCase()}[name="${el.name}"]`;
    const aria = el.getAttribute("aria-label");
    if (aria) return `${el.tagName.toLowerCase()}[aria-label="${aria}"]`;
    const texto = (el.innerText || "").trim();
    if (texto && texto.length < 40) return `${el.tagName.toLowerCase()}:has-text("${texto}")`;
    return "";
  };

  const alvos = document.querySelectorAll(
    "input, textarea, select, button, a[role=button], [role=textbox], [role=button]"
  );

  const elementos = [];
  for (const el of alvos) {
    if (!visivel(el)) continue;
    const s = seletor(el);
    if (!s) continue;
    elementos.push({
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute("type") || null,
      id: el.id || null,
      name: el.getAttribute("name") || null,
      label: rotulo(el) || null,
      aria_label: el.getAttribute("aria-label") || null,
      placeholder: el.getAttribute("placeholder") || null,
      text: (el.innerText || "").trim().slice(0, 80) || null,
      selector: s,
      visible: true,
    });
  }

  const captura = {
    url: location.href.split("?")[0],
    captured_at: new Date().toISOString(),
    elements: elementos,
  };

  const blob = new Blob([JSON.stringify(captura, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "captura-ariba.json";
  link.click();

  console.log(`Capturados ${elementos.length} elementos. Arquivo captura-ariba.json baixado.`);
  return captura;
})();
