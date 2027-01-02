# 17. Uma base pública grande, num banco separado

**Situação:** aceita em janeiro de 2027

## Contexto

Quase tudo no armazém era simulado, e o maior volume real eram alguns milhares de execuções do GitHub. Faltava dado que eu não escrevi, com tamanho e defeitos de verdade.

## Opções

1. **Consumidor.gov.br.** Seria a mais parecida com suporte, mas a lista de arquivos não respondia no dia em que procurei.
2. **Chamados da prefeitura de Nova York.** Grande e fácil de baixar, mas distante do que conheço.
3. **Reclamações da Anatel.** São 24 milhões de linhas, de 2015 até hoje, em português, sobre atendimento, e sem dado de quem reclamou.

## Decisão

A terceira. Uma vez por mês, uma rotina baixa o arquivo da Anatel (4 GB abertos), guarda o mesmo conteúdo em Parquet (46 MB) e publica num [lançamento](https://github.com/anac-borba/armazem-de-dados/releases/tag/base-anatel) do repositório, com a soma de conferência. A montagem diária usa essa cópia e não depende do site da Anatel estar no ar.

Ela passa pelo mesmo contrato e pelas mesmas camadas, mas fica num arquivo próprio, `dados/anatel.duckdb`. Dado real e simulado continuam separados ([decisão 9](0009-dado-real-separado-do-simulado.md)), e o banco pequeno continua rápido para os testes que o copiam mais de cem vezes.

## Consequências

- A carga, o modelo e os testes dela levam 41 segundos numa máquina de dois núcleos.
- Janeiro a maio de 2020 estão nos dois arquivos da Anatel, com diferença de 0,2%. Vale o mais novo. Um teste compara mês a mês o que entrou com o que saiu.
- A lista de assuntos mudou várias vezes. O tema, que é meu, junta os nomes parecidos, e comparar um problema específico só faz sentido de 2020 em diante.
- NET conta como Claro em todos os anos, porque a própria Anatel passou a fazer isso. Outras compras de empresa não foram juntadas.
- A base não diz quantos clientes cada empresa tem. Por isso o painel não chama a mais reclamada de pior, e usa a parte reaberta para comparar.
- A população dos municípios vem do IBGE, na mesma rotina, e permite comparar cidades de tamanhos diferentes.
- Quando chega um mês novo, a rotina compara com os doze anteriores e abre um aviso no repositório com o que saiu do costume.
- Ela não está na página Consultar nem no Power BI, pelo tamanho.
