# 11. Testar os testes

**Situação:** aceita em dezembro de 2026

## Contexto

O modelo tinha 144 testes e todos passavam. Isso não diz se eles perceberiam uma conta errada.

## Opções

1. **Medir cobertura de linhas.** Em SQL ela sempre dá 100%, porque montar o modelo já passa por todas as linhas.
2. **Revisar à mão.** Funciona uma vez, e deixa de valer na mudança seguinte.
3. **Teste de mutação.** Trocar um ponto do SQL por vez, montar tudo e ver se algum teste falha.

## Decisão

A terceira. Dos 125 estragos da primeira medição, 79 mudavam algum número, e os testes perceberam 24,1% deles. A maioria dos testes conferia chaves e campos vazios, e não o resultado das contas.

Entraram 17 testes de unidade, com entrada pequena e resposta conhecida. Na medição seguinte, com 135 estragos porque o modelo cresceu, 98 mudavam algum número e 98% foram percebidos.

## Consequências

- A medição leva uns doze minutos, então roda uma vez por semana e não a cada mudança. Abaixo de 90%, ela falha.
- "Sem efeito" vale só para os dados de hoje. Um filtro que não muda nada agora pode mudar com outro cenário.
- Dois estragos ainda escapam, os dois em `fato_anomalia`.
