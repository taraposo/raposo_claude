# Capturar os seletores sem instalar nada

O conector de navegador precisa saber onde ficam os campos na sua tela do Guided
Buying. Esse mapa nao depende da TI e nao exige instalar ferramenta nenhuma. Voce
captura direto do navegador que ja usa.

## Passo a passo

1. Abra o Guided Buying e faca login normalmente, em
   `s1.stc.ariba.com/gb/?realm=mars-child`.
2. Navegue ate a tela de criacao de requisicao, com os campos visiveis.
3. Pressione `F12` e abra a aba **Console**.
4. Abra `tools/capturar-seletores.js`, copie o arquivo inteiro, cole no console e
   pressione Enter.
5. O navegador baixa `captura-ariba.json`. Esse e o arquivo que interessa.

O script le apenas rotulo, nome e identificador dos campos visiveis. Ele nao le
valores digitados, nao le dados de fornecedor e nao envia nada para lugar nenhum. O
arquivo fica na sua pasta de downloads.

## Gerar o mapa

```bash
ariba-po seletores captura-ariba.json
```

O comando mostra o que reconheceu, grava `ui_selectors.json` e lista o que faltou.

## Sobre o que costuma faltar

Alguns campos so existem em outra tela. `requisition_id`, por exemplo, aparece na
confirmacao, depois do envio. Nesse caso capture aquela tela tambem e rode o comando
de novo: o `ui_selectors.json` e complementado, nao sobrescrito.

Se um campo nao for reconhecido porque o rotulo da sua instancia e diferente, abra o
`captura-ariba.json`, encontre o elemento pelo texto que voce ve na tela e copie o
valor de `selector` para a chave correspondente no `ui_selectors.json`.

## Quando o console nao estiver disponivel

Se a politica da empresa bloquear o console do navegador, e voce tiver uma maquina
onde consiga instalar o Playwright, o gravador oficial faz o mesmo trabalho clicando:

```bash
pip install -e ".[ui]"
playwright install chromium
playwright codegen "https://s1.stc.ariba.com/gb/?realm=mars-child"
```

Ele abre o navegador, registra cada clique e gera o codigo com os seletores. Dai da
para montar o `ui_selectors.json` a mao.

## Um aviso que vale repetir

Capturar seletor e leitura de tela, nada mais. Ja colocar um robo logando com
credencial corporativa e criando requisicao costuma exigir aval da area de seguranca
da informacao. Confirme antes de subir para producao.
