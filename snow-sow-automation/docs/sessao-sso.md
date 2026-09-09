# Sessao com SSO

Com SSO corporativo o robo nao digita senha, e o projeto nao guarda credencial
nenhuma. O login acontece uma vez, feito por voce, e a sessao fica no perfil do
Chrome.

## Gravar a sessao

```bash
snow-sow login
```

O comando abre o navegador no endereco configurado. Faca o login normalmente,
inclusive segundo fator, e volte ao terminal para confirmar. A partir dai as
execucoes reaproveitam o mesmo perfil.

## Onde a sessao fica

Na pasta indicada por `SNOW_PROFILE_DIR`, `chrome-profile` por padrao. Ela guarda
cookies de autenticacao, por isso esta no `.gitignore` e nao deve ser copiada
entre maquinas nem entre pessoas.

## Quando a sessao expira

Sessoes SSO expiram, com prazo definido pela sua empresa. Quando isso acontece, o
`snow-sow criar` para logo no comeco com a mensagem de que a instancia pediu
login, em vez de tentar preencher uma tela de autenticacao. Rode `snow-sow login`
de novo.

## Modo headless

O primeiro login precisa de navegador visivel: SSO costuma exigir interacao e
segundo fator. Depois que a sessao existe, `SNOW_HEADLESS=true` faz as execucoes
seguintes rodarem sem janela.

Vale saber que alguns provedores de identidade recusam sessao headless por
politica. Se acontecer, deixe `SNOW_HEADLESS=false` e rode com janela mesmo.

## Onde o robo vai rodar

O perfil fica na maquina onde o navegador roda. Se a automacao for para um
servidor ou uma VDI, e la que o `snow-sow login` precisa ser feito, com alguem
presente na primeira vez. Isso costuma ser o ponto que exige conversa com a
infraestrutura, e vale resolver antes de escalar o volume.
