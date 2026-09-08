/*
 * Captura os campos da tela de SOW do ServiceNow, sem instalar nada.
 *
 * Como usar:
 *   1. Abra a tela de criacao do SOW no ServiceNow, ja preenchivel.
 *   2. Pressione F12 e abra a aba Console.
 *   3. Se a tela estiver na interface classica, escolha o contexto gsft_main no
 *      seletor de frame que fica no topo do Console. Sem isso o console enxerga
 *      so a casca da pagina e a captura sai vazia.
 *   4. Cole este arquivo inteiro e pressione Enter.
 *   5. O navegador baixa captura-snow.json. Envie esse arquivo.
 *
 * O script le apenas rotulo, nome e identificador dos campos visiveis. Nao le
 * valores digitados e nao envia nada para lugar nenhum.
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
    const linha = el.closest("tr, .form-group, .sn-form-group");
    const marca = linha ? linha.querySelector("label, .label-text") : null;
    return marca ? marca.innerText.trim() : "";
  };

  // No ServiceNow o id do campo costuma ser estavel; ja classes sao geradas.
  const seletor = (el) => {
    if (el.id) return `#${CSS.escape(el.id)}`;
    if (el.name) return `${el.tagName.toLowerCase()}[name="${el.name}"]`;
    const aria = el.getAttribute("aria-label");
    if (aria) return `${el.tagName.toLowerCase()}[aria-label="${aria}"]`;
    const texto = (el.innerText || "").trim();
    if (texto && texto.length < 40) return `${el.tagName.toLowerCase()}:has-text("${texto}")`;
    return "";
  };

  const obrigatorio = (el) => {
    if (el.required || el.getAttribute("aria-required") === "true") return true;
    const linha = el.closest("tr, .form-group, .sn-form-group");
    return !!(linha && linha.querySelector(".mandatory, .required, [aria-label*='obrigat']"));
  };

  const elementos = [];
  for (const el of document.querySelectorAll("input, textarea, select, button, a[role=button]")) {
    if (!visivel(el) && el.type !== "file") continue;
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
      required: obrigatorio(el),
    });
  }

  const captura = {
    url: location.href.split("?")[0],
    frame: window.top === window.self ? null : "gsft_main",
    captured_at: new Date().toISOString(),
    elements: elementos,
  };

  const blob = new Blob([JSON.stringify(captura, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "captura-snow.json";
  link.click();
  console.log(`Capturados ${elementos.length} elementos. Arquivo captura-snow.json baixado.`);
  return captura;
})();
