# 6. Site estático próprio em vez do Evidence

**Situação.** O plano era fazer os painéis no Evidence. Em dezembro de 2026, a versão dele que gera site estático virou legado, e a nova precisa de um servidor ligado ao banco.

**Decisão.** Um gerador próprio em Python, que lê o ouro e escreve páginas prontas.

**Por quê.** O dado muda uma vez por montagem, então não faz sentido pagar e proteger um servidor só para mostrar. As métricas ficam num dicionário (`painel/metricas.yml`), e nenhuma página escreve a própria conta.

**O que custa.** Não dá para mudar o período ou filtrar livremente na tela. Para isso existe o pacote do Power BI, com o mesmo modelo.
