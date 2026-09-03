## O que muda

<!-- Descreva a mudanca em uma ou duas frases -->

## Motivo

<!-- Qual problema isso resolve -->

## Como testar

```bash
pytest
ruff check src tests
mypy
```

## Checklist

- [ ] Testes cobrindo o comportamento novo
- [ ] `ruff check`, `ruff format --check` e `mypy` passando
- [ ] Nenhuma credencial, realm ou dado de fornecedor real no diff
- [ ] Documentacao atualizada quando o contrato mudou
