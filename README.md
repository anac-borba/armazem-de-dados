# Armazém de Dados

Data warehouse e BI com duas partes: quatro dos meus projetos reunidos num modelo só, e uma base pública com **24 milhões de reclamações da Anatel**.

**[Ver os painéis](https://anac-borba.github.io/armazem-de-dados/)** · [English](README.en.md)

![Painel de reclamações contra operadoras](docs/painel.jpg)

## Três resultados

- **O que o dado mostrou.** As reclamações sobre cancelamento de celular, internet, telefone e TV cresceram 29% em um ano, enquanto o total cresceu 7% ([painel](https://anac-borba.github.io/armazem-de-dados/reclamacoes/)).
- **O que quase deu errado.** Cinco meses de 2020 estão repetidos nos dois arquivos da Anatel. Somar os dois contaria 1,27 milhão de registros em dobro, sem nenhum erro na tela.
- **Quanto dá para confiar.** Plantei erros conhecidos em 990 mil linhas reais. As conferências comuns acharam 33% deles, e as que aprendem com os anos anteriores chegaram a 81% ([como medi](docs/decisoes/0018-plantar-erros-em-dado-real.md)).

> [!NOTE]
> As páginas de [reclamações](https://anac-borba.github.io/armazem-de-dados/reclamacoes/) e de [entregas](https://anac-borba.github.io/armazem-de-dados/entregas/) usam dados reais. O resto é simulado: roda o código de verdade do [Monitor de Erros](https://github.com/anac-borba/monitor-de-erros), do [Corpora](https://github.com/anac-borba/corpora), do [Cora](https://github.com/anac-borba/Cora) e do [Render Farm](https://github.com/anac-borba/render-farm) sobre um cenário inventado. Nenhum dado de cliente ou de banco entra aqui.

## Como funciona

```mermaid
flowchart LR
  A[Anatel] --> C{Contrato}
  G[GitHub] --> C
  P[Meus quatro projetos] --> C
  C -->|linha certa| B[(Bronze)]
  C -->|linha errada| Q[(Quarentena)]
  B --> R[(Prata)] --> U[(Ouro)]
  U --> S[Site com painéis]
  U --> W[Power BI e BigQuery]
```

- **Contrato antes de tudo.** Se a origem muda o formato, a carga para. Se uma linha vem errada, vai para a quarentena com o motivo.
- **Modelo estrela em dbt e DuckDB**, com o histórico preservado: quando uma categoria muda, o passado continua certo.
- **Uma definição por número.** Os painéis e o Power BI leem o mesmo dicionário de métricas.
- **Testes que são testados.** Uma ferramenta estraga o SQL de propósito, e os testes percebem 98% dos estragos que mudam algum número.
- **Rápido.** As 24 milhões de linhas são carregadas, modeladas e testadas em 41 segundos, numa máquina de dois núcleos.

Há mais: linhagem, controle de acesso, LGPD, alertas de segurança, Iceberg, Kafka, Dagster e SQL no navegador. A [lista completa](docs/o-que-tem.md) explica cada um, e as [18 decisões](docs/decisoes) contam o que descartei e por quê.

## Rodar

Precisa de Python 3.12 e Node 22.

```bash
pip install -r requirements.txt && npm install
./montar.sh
python3 -m http.server -d _site
```

Para rodar só a parte da Anatel: `python3 -m fontes.anatel && python3 -m armazem.anatel`.

Se você só quer os dados, a base já limpa está [num arquivo Parquet](https://github.com/anac-borba/armazem-de-dados/releases/download/base-anatel/reclamacoes-limpas.parquet), com a [descrição dos campos](kaggle/README.md).

## Onde está cada coisa

| Pasta | O que tem |
| --- | --- |
| [`contratos/`](contratos) | O combinado com cada origem: campos, regras, sensibilidade e prazo |
| [`fontes/`](fontes) | A extração de cada sistema e o cenário simulado |
| [`historico/`](historico) | O que já veio do GitHub e do Monitor, dia a dia |
| [`armazem/`](armazem) | A carga, a quarentena, os prazos e a porta de acesso |
| [`orquestra/`](orquestra) | As peças do Dagster |
| [`transformacao/`](transformacao) | O projeto dbt |
| [`painel/`](painel) | O dicionário de métricas e o site |
| [`powerbi/`](powerbi) | O projeto do Power BI, gerado pronto |
| [`nuvem/`](nuvem) | A carga no BigQuery |
| [`desempenho/`](desempenho) | As medições de arquivos e do Spark |
| [`docs/decisoes/`](docs/decisoes) | Por que cada escolha foi feita e o que ela custa |
| [`docs/governanca.md`](docs/governanca.md) | Governança e LGPD |
