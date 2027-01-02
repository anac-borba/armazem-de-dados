# 18. Plantar erros em dado real

**Situação:** aceita em janeiro de 2027

## Contexto

A [decisão 11](0011-testar-os-testes.md) mede se os testes percebem uma conta errada. Faltava medir outra coisa: se o armazém percebe quando o dado já chega errado.

## Opções

1. **Procurar erros na base e contar.** Mostra o que foi achado, e nunca o que passou.
2. **Inventar uma base com erros.** Dá a resposta certa, mas é limpa demais no resto.
3. **Plantar erros conhecidos na base real.** Dá a resposta certa no meio da bagunça verdadeira.

## Decisão

A terceira. O [`plantar.py`](../../armazem/plantar.py) planta 12 tipos de erro em linhas e 3 no volume, e compara dois jeitos de conferir:

- **O básico:** campo obrigatório, tipo, data possível e lista de valores aceitos. É o que costuma existir em qualquer projeto.
- **Com o histórico:** o básico mais o que os anos anteriores ensinam. Código, nome e estado do município andam juntos, cada problema tem seu assunto, cada empresa vende certos serviços, e cada estado costuma ter uma parte parecida do total.

Os cortes foram escolhidos em 2025, depois de aprender com 2023 e 2024. A medida é em 2026, com 600 erros de cada tipo em 990 mil linhas, e é a média de cinco sorteios.

## O que deu

O básico achou 33,3% dos erros de linha, e com o histórico foram 81,0%. O custo foram cerca de mil alarmes em linhas que eu não mexi, um a cada 986.

## Consequências

- Linha copiada não é achada. A Anatel publica linhas iguais que podem ser pedidos diferentes, e sem um número de protocolo não há como separar.
- Serviço trocado só é achado em 37% dos casos, porque quase todo problema existe em mais de um serviço.
- Parte dos alarmes é mudança de verdade, como município que trocou de nome. Eles pedem uma pessoa para olhar, então não param a carga.
- A conferência de volume avisou em 55 de 462 meses normais. Um corte maior daria menos avisos e deixaria passar mais falhas.
- Eu escolhi os erros e escrevi as conferências. A nota vale para estes erros, e não para qualquer defeito que uma origem possa ter.
