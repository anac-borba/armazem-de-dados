# 1. Um armazém para os quatro sistemas

**Situação.** O Monitor de Erros, o Corpora, o Cora e o Render Farm já têm banco próprio. Dava para fazer um painel dentro de cada um.

**Decisão.** Um armazém só, com dimensões compartilhadas de data e de módulo.

**Por quê.** A pergunta que mais interessa cruza sistemas: quando uma parte do site quebra, o suporte recebe mais perguntas sobre ela? Com um painel em cada projeto, essa resposta não existe. Para funcionar, o Monitor e o Corpora precisam chamar as partes do sistema pelos mesmos nomes, e isso virou regra nos contratos.

**O que custa.** Um lugar a mais para manter, e uma mudança de nome num sistema agora afeta os outros.
