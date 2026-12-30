# 12. Orquestração com Dagster

**Situação:** aceita em dezembro de 2026

## Contexto

O `montar.sh` roda tudo em ordem. Se uma tabela precisar ser refeita, ele refaz todas, e o registro é um texto corrido.

## Opções

1. **Continuar só com o script.** Simples, e basta para este tamanho.
2. **Airflow.** O mais pedido no mercado. Pensa em tarefas, e precisaria de um servidor e de um banco só para ele.
3. **Dagster.** Pensa em tabelas, lê as ligações direto do dbt e roda na máquina com um comando.

## Decisão

Dagster, sem tirar o script. Cada tabela é uma peça que sabe de quais outras depende. Os testes do dbt e a conferência da quarentena aparecem ao lado da peça que eles protegem.

O site continua sendo publicado pelo GitHub Actions, que é de graça e não precisa de servidor ligado.

## Consequências

- São 72 peças. Refazer uma tabela da Cora mexe em 8 delas, e não em todas.
- São dois caminhos para montar a mesma coisa. Um teste monta tudo pelo Dagster a cada mudança, para um não se afastar do outro.
- As bibliotecas do Dagster são muitas e conflitam com versões novas de outras. Por isso têm uma lista separada, e quem só quer montar o armazém não instala nada disso.
