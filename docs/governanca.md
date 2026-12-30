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
| Endereço de internet de quem abre o painel do Monitor | Só o começo | Basta para ligar tentativas da mesma rede |
| Extrato bancário no Cora | Nada. Só entram os dados fictícios da demonstração | Dado bancário real não tem o que fazer num projeto público |

Marca não é anonimato. Pela LGPD, dado pseudonimizado continua sendo dado pessoal quando dá para voltar à pessoa com outra informação, e quem tem o segredo da origem conseguiria. Por isso as marcas seguem os prazos abaixo e aparecem no catálogo como pseudônimo.

## Quem vê o quê

As regras ficam em [`acesso.yml`](../acesso.yml), e a consulta passa por uma porta que só entrega o permitido:

```bash
python3 -m armazem.acesso --perfil analise --quem p-03 "SELECT count(DISTINCT pessoa) FROM ouro.fato_ocorrencia"
```

| Perfil | Vê | Marca de pessoa |
| --- | --- | --- |
| Atendimento | Uso dos guias e painéis de erro | Não vê |
| Análise | Ouro e painéis, menos as tabelas de segurança | Embaralhada, só serve para contar |
| Segurança | Acessos, consultas e alertas | Vê o código de quem consultou |
| Engenharia | Tudo | Vê |

Toda consulta fica registrada, inclusive a negada: quem, quando, qual tabela e quantas linhas. O texto da consulta não é guardado, porque pode ter dado pessoal. O comando abaixo confere se alguém mexeu no registro:

```bash
python3 -m armazem.acesso --conferir
```

A porta só protege quem passa por ela. O arquivo do banco precisa ficar com quem mantém o armazém. O motivo e os limites estão na [decisão 7](decisoes/0007-porta-de-acesso-por-copia.md).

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

Quem usa a cópia em Iceberg precisa apagar também de lá. O histórico das tabelas que tinham a pessoa vai junto, porque nas versões antigas ela ainda estaria:

```bash
python3 -m armazem.lago esquecer a1e88a403e95
```
