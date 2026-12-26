# Governança e LGPD

## Regra principal

Dado pessoal fica no sistema de origem. O armazém só recebe o que alguma pergunta do painel precisa.

| O que a origem tem | O que chega aqui | Por quê |
| --- | --- | --- |
| Texto da pergunta no Corpora | Uma marca de 16 letras | O texto pode ter nome, telefone ou documento de cliente. A marca basta para saber se a pergunta se repete |
| Pessoa que viu o erro no Monitor | A marca que o próprio Monitor já guarda | Serve para contar pessoas diferentes |
| Mensagem do erro | A mensagem já mascarada pelo Monitor | O Monitor esconde e-mail, telefone e números de documento antes de gravar |
| Pilha de chamadas, endereço da página e rastro de cliques | Nada | Nenhuma pergunta do painel precisa disso |
| Chave de acesso dos sites | Nada | É segredo |
| Extrato bancário no Cora | Nada. Só entram os dados fictícios da demonstração | Dado bancário real não tem o que fazer num projeto público |

Marca não é anonimato. Pela LGPD, dado pseudonimizado continua sendo dado pessoal quando dá para voltar à pessoa com outra informação, e quem tem o segredo da origem conseguiria. Por isso as marcas seguem os prazos abaixo e aparecem no catálogo como pseudônimo.

## Quem vê o quê

| Camada | Quem usa | Tem marca de pessoa |
| --- | --- | --- |
| Bronze e quarentena | Só a carga | Sim |
| Prata | Só a transformação | Sim |
| Ouro | Quem monta análise | Sim, na coluna `pessoa` |
| Painéis | Todo mundo | Não, só contagens |

O DuckDB é um arquivo e não tem controle de acesso por tabela. Num banco com vários usuários, essa tabela viraria permissão de verdade.

## Prazos

Cada contrato em [`contratos/`](../contratos) diz por quanto tempo a tabela fica guardada. O comando abaixo apaga o que venceu:

```bash
python3 -m armazem.prazos
```

## Pedido de exclusão

Quando alguém pede para ser esquecido, a origem apaga o registro e informa a marca. O mesmo comando tira a marca de todas as camadas, inclusive da quarentena:

```bash
python3 -m armazem.prazos --esquecer a1e88a403e95
```

Depois dele, é preciso rodar `dbt build --full-refresh`, porque o fato de ocorrências é incremental.
