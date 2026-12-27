# 9. Dado real do GitHub, separado do simulado

**Situação:** aceita em dezembro de 2026

## Contexto

Os quatro primeiros sistemas têm pouco uso de verdade, então o armazém roda um cenário inventado. Isso prova que o modelo funciona, mas não responde nada sobre a vida real. O histórico do GitHub Actions responde: são milhares de testes e publicações dos meus projetos, públicos e sem dado pessoal.

## Opções

1. **Ler tudo de novo a cada montagem.** Simples, mas o GitHub apaga execuções antigas, e o histórico encolheria com o tempo.
2. **Guardar num banco externo.** Resolve o histórico, mas traz conta, senha e custo.
3. **Guardar os arquivos no próprio repositório.** De graça, com cada leitura registrada e conferível.

## Decisão

A terceira. Uma vez por dia, o GitHub Actions lê o que terminou desde a última leitura, com 7 dias de folga para pegar o que demorou, e grava em `historico/`. Quem grava é o robô do GitHub, com o nome dele, para não parecer trabalho meu.

A listagem do GitHub só mostra a última tentativa de cada execução. Quando algo falha e passa na segunda vez, a falha some. A leitura busca as tentativas anteriores uma por uma.

O contrato marca a fonte como real, e nenhuma métrica soma dado real com simulado. A página diz de onde vêm os números.

## O que isso custa

- O repositório cresce um pouco por dia, cerca de meio kilobyte por execução.
- Quase todo o histórico começa em 22 de dezembro de 2026. A comparação com a semana anterior só aparece quando a semana anterior tiver movimento bastante.
- O fim de uma execução é a última atualização dela no GitHub, que pode passar alguns segundos do fim de verdade.
- O tempo até o ar conta a partir do registro da mudança. Se ela ficar guardada no computador antes do envio, esse tempo entra na conta.
