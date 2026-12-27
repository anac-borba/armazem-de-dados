# 8. Regras de segurança no armazém

**Situação:** aceita em dezembro de 2026

## Contexto

O Monitor de Erros bloqueia um endereço que erra a senha dez vezes. Ele olha um endereço por vez e guarda só as últimas 500 linhas, então não vê um ataque dividido entre muitos endereços nem um que dure dias.

## Opções

1. **Uma ferramenta pronta de segurança, como Wazuh ou Elastic.** É o caminho de uma empresa, mas precisa de um servidor ligado o tempo todo.
2. **Mais regras dentro do Monitor.** Protege na hora, mas ele teria que guardar meses de histórico.
3. **Regras em SQL sobre o histórico do armazém.** Não bloqueia nada, mas enxerga a rede inteira e o semestre inteiro.

## Decisão

A terceira. O Monitor continua bloqueando na hora, e o armazém procura o que só aparece somando. Cada regra tem gravidade, condição, técnica do MITRE ATT&CK e a primeira coisa a fazer.

O cenário simulado tem oito ataques plantados e um gabarito fora do armazém. Um teste falha se alguma regra deixar de achar um deles ou se aparecer alarme falso fora do esperado.

## O que isso custa

- O armazém carrega uma vez por dia, então o alerta pode chegar no dia seguinte.
- Quem escreveu os ataques também escreveu as regras. O teste prova que elas funcionam como planejado, não que pegariam qualquer invasor.
- Só chega o começo do endereço de internet. Duas pessoas da mesma rede contam como uma origem só.
