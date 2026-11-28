# Simulador da Reforma Tributária

Protótipo para contadores simularem, cliente a cliente, a troca de PIS, Cofins, IPI, ICMS e ISS por CBS e IBS de 2026 a 2033.

## O que faz

* Compara o tributo líquido sobre consumo de hoje com cada ano da transição.
* Aplica as reduções oficiais por cClassTrib em cada linha de receita.
* Consulta NCM e NBS na tabela oficial e sugere a classificação.
* Mostra o impacto no preço ao consumidor e no custo das compras.
* Salva simulações no navegador e copia um resumo para enviar ao cliente.

## Dados

As tabelas em `dados/tabelas.json` vêm da [calculadora oficial da Receita Federal](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) (licença MIT, Copyright (c) 2026 Receita Federal do Brasil).

Para atualizar:

```bash
git clone --depth 1 https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git /tmp/rtc
python3 scripts/build.py /tmp/rtc /tmp/calc.db
python3 scripts/extract.py /tmp/calc.db /tmp/data.json
```

Depois filtre para `dados/tabelas.json` (remover classificações de alíquotas combinadas do Imposto Seletivo).

## Rodar localmente

```bash
python3 -m http.server 8000
# abrir http://localhost:8000
```

## Limites desta versão

Simples Nacional, Imposto Seletivo, regimes específicos, Zona Franca, split payment e capital de giro ficam para as próximas versões. As alíquotas de referência de 2027 em diante são estimativas editáveis.
