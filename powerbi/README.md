# Power BI

O projeto sai pronto do código: 26 tabelas, 34 ligações, 20 medidas e as páginas com os gráficos. O Power BI Desktop só roda no Windows.

## Abrir

1. Baixe o [pacote](https://anac-borba.github.io/armazem-de-dados/power-bi.zip) e descompacte.
2. Abra `projeto/Armazem.pbip` no Power BI Desktop. Se ele não abrir esse tipo de arquivo, ligue **Arquivo > Opções > Recursos em visualização > Salvar como projeto do Power BI** e a opção do formato PBIR para relatórios.
3. Clique em **Atualizar**. Os dados vêm do site do armazém, então não precisa de senha. Se ele perguntar, escolha acesso **Anônimo** e privacidade **Público**.
4. Confira: com o mesmo período, cada cartão tem que mostrar o número do site.

## Publicar

1. Salve como `.pbix` e use **Publicar**. O Power BI só aceita conta de trabalho ou de escola, como a da universidade.
2. No site do Power BI, abra o relatório e use **Arquivo > Inserir relatório > Publicar na Web**. Se a opção não aparecer, quem administra a conta desligou.

O link fica aberto para qualquer pessoa. Aqui não há problema, porque os dados são simulados.

## O que mais vem no pacote

| Arquivo | Para que serve |
| --- | --- |
| `*.csv` | As tabelas do modelo estrela |
| `consultas.pq` | O código do Power Query, para montar à mão |
| `relacoes.csv` | As ligações entre fatos e dimensões |
| `medidas.dax` | As medidas, com as mesmas definições do site |
| `tema.json` | As cores |

O modelo é aberto e conferido pela biblioteca da Microsoft a cada mudança. As telas ainda não foram vistas no Power BI Desktop.
