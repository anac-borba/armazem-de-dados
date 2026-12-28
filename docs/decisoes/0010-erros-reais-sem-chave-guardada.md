# 10. Erros reais do Monitor, sem chave guardada

**Situação:** aceita em dezembro de 2026

## Contexto

O armazém já sabe o que publiquei e o que falhou antes de ir ao ar. Faltava a outra metade: o que quebrou depois, na tela de quem usa. O Monitor de Erros tem isso, mas a mensagem de um erro pode trazer algo particular, e este repositório é público.

## Opções

1. **Ler pela API do painel, com o token.** Já existe, mas o token abre tudo, inclusive as mensagens, e ficaria guardado no GitHub.
2. **Ler o banco direto.** Dispensa código novo, mas o armazém passaria a depender do desenho das chaves da tabela.
3. **Uma função só para isso**, que devolve contagens e datas, chamada com uma credencial temporária.

## Decisão

A terceira. O GitHub prova à AWS quem é o repositório, recebe uma credencial de pouca duração e só consegue chamar essa função. Nada fica guardado. A mensagem, o endereço e o ponto do código nem saem da AWS.

Cada erro novo é ligado à última publicação do mesmo site, se ela foi nas 24 horas anteriores.

## Consequências

- Se a leitura do Monitor falhar, o resto do armazém é atualizado e o fluxo termina com falha, para eu ficar sabendo.
- Toda leitura registra os sites vigiados. Assim, "nenhum erro" é diferente de "ninguém olhou".
- Vir logo depois de uma publicação é uma suspeita, e não uma prova. O erro pode ser antigo e só ter aparecido naquele dia.
