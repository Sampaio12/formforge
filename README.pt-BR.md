# FormForge (resumo em português)

**Motor local de formulários e pesquisas** — defina formulários em JSON,
colete respostas validadas, calcule estatísticas e exporte relatórios.
Somente biblioteca padrão do Python, zero dependências (Python 3.10+).

## Para que serve

Rodar pesquisas e formulários 100% na sua máquina, sem servidor, sem conta
e sem enviar dados a terceiros: satisfação de clientes, feedback, RSVPs,
coletas de pesquisa e qualquer dado estruturado que você queira guardar em
um arquivo JSON simples, seu.

## Principais recursos

- 10 tipos de campo: texto, texto longo, inteiro, decimal, booleano,
  escolha única, múltipla escolha, avaliação (escala 2–10), data real e e-mail.
- Validação rigorosa do formulário e das respostas (todos os erros de uma
  vez; strings numéricas como `1e3` e `1_000` são rejeitadas; booleanos
  nunca contam como número).
- Armazenamento seguro: escrita atômica, backup `.bak` a cada gravação e
  proteção contra arquivo corrompido (nunca apaga em silêncio).
- Importação em lote atômica (tudo ou nada, com erro por índice).
- Estatísticas por campo (média/mediana em Decimal, contagens e percentuais)
  e taxa de conclusão definida com precisão.
- Exportação CSV (com proteção contra injeção de fórmula), JSON, Markdown
  e HTML (com escape completo).
- CLI com códigos de saída limpos: 0 ok, 1 erro de domínio, 2 erro de uso.

## Uso rápido

```bash
pip install -e .
python3 -m formforge demo
python3 -m formforge --store data.json init
python3 -m formforge --store data.json form-create examples/sample-form.json
python3 -m formforge --store data.json respond customer_satisfaction --import-file examples/sample-responses.json
python3 -m formforge --store data.json stats customer_satisfaction
python3 -m formforge --store data.json export customer_satisfaction html -o relatorio.html
```

Documentação completa em inglês no [README.md](README.md).

## Licença

MIT — Copyright (c) 2026 Marcelo Sampaio.
