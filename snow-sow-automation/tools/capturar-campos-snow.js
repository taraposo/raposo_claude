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
 * O script le apenas rotulo, nome e identificador dos campos. Nao le valores
 * digitados e nao envia nada para lugar nenhum.
 *
 * Campo que esta em outra aba tambem entra na captura, marcado com visible
 * false e com o indice da secao onde mora. Sem isso a tela de SOW, que roda em
 * abas, sairia sem o campo Description, que e obrigatorio.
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

  // Com formulario em abas cada aba tem uma secao, e a aba de indice i mostra a
  // secao de indice i. E assim que um campo escondido descobre onde mora.
  const SECAO = ".tab_detail, .section_content, [id^='section-']";
  const secoes = [...document.querySelectorAll(SECAO)];
  const abas = [...document.querySelectorAll(".tab_caption_text")].map((e) =>
    (e.innerText || "").trim()
  );

  const campoDeFormulario = (el) =>
    ["input", "textarea", "select"].includes(el.tagName.toLowerCase()) &&
    el.type !== "hidden" &&
    !!el.id;

  const elementos = [];
  for (const el of document.querySelectorAll("input, textarea, select, button, a[role=button]")) {
    const aparece = visivel(el);
    // Botao escondido nao interessa. Campo escondido pode estar so em outra aba.
    if (!aparece && el.type !== "file" && !campoDeFormulario(el)) continue;
    const s = seletor(el);
    if (!s) continue;
    const secao = el.closest(SECAO);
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
      visible: aparece,
      section_index: secao ? secoes.indexOf(secao) : null,
    });
  }

  const captura = {
    url: location.href.split("?")[0],
    frame: window.top === window.self ? null : "gsft_main",
    captured_at: new Date().toISOString(),
    tabs: abas,
    elements: elementos,
  };

  const blob = new Blob([JSON.stringify(captura, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "captura-snow.json";
  link.click();
  const escondidos = elementos.filter((e) => !e.visible).length;
  console.log(
    `Capturados ${elementos.length} elementos, ${escondidos} em abas fechadas. ` +
      `Abas encontradas: ${abas.length}. Arquivo captura-snow.json baixado.`
  );
  return captura;
})();
