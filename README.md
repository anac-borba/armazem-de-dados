# Armazém de Dados

Data warehouse e BI que juntam quatro dos meus projetos: [Monitor de Erros](https://github.com/anac-borba/monitor-de-erros), [Corpora](https://github.com/anac-borba/corpora), [Cora](https://github.com/anac-borba/Cora) e [Render Farm](https://github.com/anac-borba/render-farm).

**[Ver os painéis](https://anac-borba.github.io/armazem-de-dados/)** · [English](README.en.md)

![Painel de saúde dos sites](docs/painel.jpg)

Cada sistema responde sobre si. O armazém responde o que nenhum deles sabe sozinho, como quantas perguntas a mais chegam no suporte quando uma parte do site quebra.

> [!NOTE]
> A página de [entregas](https://anac-borba.github.io/armazem-de-dados/entregas/) usa dados reais do GitHub e dos meus sites no ar. O resto é simulado. O volume real dos meus projetos é pequeno, então rodo o código de verdade de cada um (o Monitor recebe os erros, a busca do Corpora responde as perguntas, o agendador do Render Farm distribui as tarefas) sobre um cenário inventado de julho a dezembro de 2026. Nenhum dado de cliente ou de banco entra aqui.

## Como funciona

```mermaid
flowchart LR
  M[Monitor de Erros] --> C{Contrato}
  K[Corpora] --> C
  O[Cora, demonstração] --> C
  R[Render Farm] --> C
  C -->|linha certa| B[(Bronze)]
  C -->|linha errada| Q[(Quarentena)]
  B --> P[(Prata)] --> U[(Ouro)]
  U --> S[Site com painéis]
  U --> W[Power BI]
```

- **Contratos de dados.** Se a origem muda o formato, a carga para. Se uma linha vem errada, vai para a quarentena com o motivo.
- **Modelo estrela** com onze fatos e doze dimensões. Data e módulo são compartilhadas entre os sistemas.
- **Histórico de verdade.** Quando uma categoria muda, o passado continua certo (SCD tipo 2).
- **Captura de mudanças.** O Render Farm só guarda a situação atual de cada tarefa. Um gatilho registra cada mudança, e assim as tentativas perdidas aparecem.
- **Dicionário de métricas.** Cada número tem uma definição só, usada pelos painéis e pelo Power BI.
- **Dado real todo dia.** O histórico de testes e publicações dos meus 16 repositórios chega do GitHub uma vez por dia e alimenta a página de [entregas](https://anac-borba.github.io/armazem-de-dados/entregas/). Fica separado do que é simulado.
- **Da publicação ao erro.** As contagens do [Monitor de Erros](https://github.com/anac-borba/monitor-de-erros) nos meus 13 sites chegam da AWS e cada erro novo é ligado à última publicação do mesmo site. Sem chave guardada e sem o texto do erro ([decisão 10](docs/decisoes/0010-erros-reais-sem-chave-guardada.md)).
- **Alertas de segurança.** Sete regras procuram ataques no histórico de acessos, inclusive os divididos entre muitos endereços, que o bloqueio do Monitor não vê.
- **Porta de acesso.** Cada perfil consulta uma cópia só com o que pode ver, e toda consulta fica registrada.
- **Alerta sem limite escrito à mão.** Cada tabela diária é comparada com as oito semanas anteriores, e o dia fora do normal aparece na página de [qualidade](https://anac-borba.github.io/armazem-de-dados/qualidade/).
- **Nomes repetidos.** Acha o mesmo lugar escrito de jeitos diferentes sem comparar todos os pares, com a taxa de acerto medida.
- **Ao vivo.** Acompanha as escritas do meu banco distribuído, o [KV Raft](https://github.com/anac-borba/kv-raft), e chega ao mesmo estado que a carga diária ([decisão 14](docs/decisoes/0014-ao-vivo-pelo-kv-raft.md)).
- **Kafka no meio, se precisar.** Uma ponte publica as mudanças no Kafka, e o armazém pode parar por dias sem perder nenhuma ([decisão 15](docs/decisoes/0015-kafka-no-meio.md)).
- **SQL no navegador.** Na página [Consultar](https://anac-borba.github.io/armazem-de-dados/consultar/), dá para perguntar direto ao modelo estrela, sem instalar nada.
- **Contratos abertos, BigQuery e Power BI.** Os contratos saem no padrão ODCS, o modelo sobe para o BigQuery com as mesmas métricas, e o projeto do Power BI é gerado pronto ([decisão 16](docs/decisoes/0016-contratos-abertos-e-outras-nuvens.md)).
- **O que muda nos números.** Cada mudança no código mostra, antes de entrar, quais tabelas e métricas ela altera e em quanto.
- **Volta no tempo.** O modelo estrela também sai em Iceberg, e dá para perguntar como estava num dia ([decisão 13](docs/decisoes/0013-iceberg.md)).
- **LGPD.** Catálogo com sensibilidade e prazo de cada campo, e um comando que esquece uma pessoa em todas as camadas.

## O que os testes garantem

- Nenhum erro contado pelo Monitor se perde no caminho.
- Carregar aos poucos dá o mesmo resultado que carregar tudo, linha por linha.
- O total de cada painel bate com o fato.
- Rodar a carga duas vezes não repete nada.
- As regras acham os oito ataques plantados no cenário.
- Cada métrica tem um caminho conhecido até a origem.
- Doze jeitos de contornar a porta de acesso são recusados.

São 167 testes do modelo e 79 da carga, do acesso, das leituras, da qualidade, do lago, do ao vivo, do Kafka e do BigQuery. Com um milhão de erros e 1,8 milhão de linhas, os mesmos testes do modelo passam: a carga leva 3,5 segundos, e a montagem com os testes leva 9,7, numa máquina de dois núcleos.

Com os dados em ordem, uma consulta sobre 20 milhões de linhas abre 2 blocos em vez de 163. E, até 50 milhões de linhas numa máquina só, o DuckDB foi de 4 a 16 vezes mais rápido que o Spark ([medições](docs/desempenho.md)).

**E quem testa os testes?** Uma ferramenta estraga o SQL de propósito, um ponto por vez, e vê se algum teste percebe. No começo eles percebiam 24% dos estragos que mudam algum número. Hoje percebem 98%, e uma rotina semanal falha se a nota cair abaixo de 90% ([decisão 11](docs/decisoes/0011-testar-os-testes.md)).

## Rodar

Precisa de Python 3.12 e Node 22.

```bash
pip install -r requirements.txt && npm install
./montar.sh
python3 -m http.server -d _site
```

Pelo [Dagster](https://dagster.io), cada tabela vira uma peça que pode ser refeita sozinha, com o que depende dela ([decisão 12](docs/decisoes/0012-orquestracao-com-dagster.md)):

```bash
pip install -r orquestra/requirements.txt
dagster dev -m orquestra.definicoes
```

Para perguntar como o armazém estava num dia:

```bash
python3 -m armazem.lago publicar
python3 -m armazem.lago consultar "SELECT count(*) FROM fato_ocorrencia" --em 2026-12-30T18:00
```

Para ver o ao vivo, ligue três nós do KV Raft e, em dois terminais:

```bash
python3 -m armazem.ao_vivo seguir --grupos "1=http://localhost:8001,http://localhost:8002,http://localhost:8003"
python3 -m fontes.tocar --por-segundo 400
```

Para testar com um milhão de erros, rode `ESCALA=70 npm run simular`. Leva alguns minutos e ocupa meio gigabyte.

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
