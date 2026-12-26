# Montar no Power BI

O Power BI Desktop só roda no Windows, então esta parte vai até onde dá para ir sem ele: dados, modelo, medidas e tema prontos. As telas são montadas à mão.

O que está no pacote:

| Arquivo | Para que serve |
| --- | --- |
| `*.csv` | As 15 tabelas do modelo estrela |
| `consultas.pq` | O código do Power Query que lê cada tabela com o tipo certo |
| `relacoes.csv` | As ligações entre fatos e dimensões |
| `medidas.dax` | As medidas, com as mesmas definições do site |
| `tema.json` | As cores |

## Passo a passo

1. Em **Transformar dados**, crie um parâmetro de texto chamado `Pasta` com o endereço da pasta dos arquivos.
2. Para cada bloco de `consultas.pq`, use **Nova fonte > Consulta em branco > Editor avançado**, cole o bloco e dê à consulta o nome que está na primeira linha.
3. Em **Exibição de modelo**, crie as ligações de `relacoes.csv`, sempre de muitos para um e com filtro em uma direção. A de `resolvido_data_id` fica inativa: a medida de dias até resolver liga ela sozinha.
4. Marque `dim_data` como tabela de datas, pela coluna `data_id`.
5. Crie as medidas de `medidas.dax`.
6. Em **Exibição > Temas > Procurar temas**, escolha `tema.json`.
7. Monte uma página por painel do site. Para detalhar de site para versão e para erro, ponha `dim_projeto[nome]`, `dim_versao[versao]` e `dim_erro[mensagem]` na mesma hierarquia do gráfico.
8. Confira: com o mesmo período, cada cartão tem que mostrar o número do site.

As fórmulas foram conferidas contra as colunas do modelo, mas ainda não foram executadas no Power BI.
