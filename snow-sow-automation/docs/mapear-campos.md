# Mapear os campos da sua tela

O projeto precisa saber onde ficam os campos na sua instancia. Esse mapa nao pode
ser adivinhado: muda por instancia, por item de catalogo e por tabela.

## Passo a passo

1. Abra no ServiceNow a tela de criacao do SOW, com os campos visiveis.
2. Pressione `F12` e abra a aba **Console**.
3. Se a tela for a interface classica, troque o contexto do console para
   `gsft_main`, no seletor de frame no topo do Console. Sem isso o console
   enxerga so a casca da pagina e a captura sai vazia.
4. Abra `tools/capturar-campos-snow.js`, copie o arquivo inteiro, cole no console
   e pressione Enter.
5. O navegador baixa `captura-snow.json`.

```bash
snow-sow campos captura-snow.json
```

O comando mostra o que reconheceu e grava `sow_fields.json`.

## Revisar o rascunho

Duas conferencias valem o tempo:

**Os nomes canonicos batem com o documento?** Rode `snow-sow ler seu-sow.docx` e
compare a coluna de campos com os `canonical` do mapa. O que nao bater nunca sera
preenchido, em silencio.

**Os obrigatorios estao marcados?** A captura tenta deduzir pelo `aria-required` e
pelas classes de campo obrigatorio do ServiceNow, mas nem toda instancia marca do
mesmo jeito. Ajuste `"required": true` a mao onde faltar. E isso que faz um
documento incompleto falhar antes de abrir o navegador.

## Descobrir o tipo da tela

Se voce nao sabe se o SOW e item de catalogo ou formulario de tabela, o proprio
endereco responde:

| Padrao no endereco | O que e | `frame` |
| --- | --- | --- |
| `/sp?id=sc_cat_item` ou `com.glideapp.servicecatalog` | Item de catalogo no Service Portal | `null` |
| `nav_to.do?uri=` ou `<tabela>.do` | Formulario de tabela, interface classica | `gsft_main` |
| `/now/nav/ui/classic/params/target/` | Interface classica dentro do shell novo | `gsft_main` |

## Quando o console estiver bloqueado

Se a politica da empresa desabilitar o console do navegador, da para escrever o
mapa a mao. O que interessa de cada campo e o `id`, que no ServiceNow costuma ser
estavel: campos de tabela aparecem como `<tabela>.<campo>` e campos de referencia
como `sys_display.<tabela>.<campo>`. Classes CSS mudam a cada atualizacao, entao
prefira `id` a classe sempre que houver escolha.

## Um aviso que vale repetir

Mapear campo e leitura de tela. Ja colocar um robo logado com credencial
corporativa criando registro costuma exigir aval da area de seguranca da
informacao. Confirme antes de subir para producao.
