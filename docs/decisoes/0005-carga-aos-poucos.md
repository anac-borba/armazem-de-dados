# 5. Carga aos poucos, com sobra

**Situação.** O Monitor guarda só os últimos 100 eventos de cada erro. Se a leitura demorar, o que passou se perde.

**Decisão.** Ler de hora em hora, controlar os lotes já carregados e montar o fato de ocorrências de forma incremental, relendo sempre o último dia.

**Por quê.** Reler um pouco e tirar repetidos é mais seguro do que tentar acertar o corte exato. Um teste compara a carga aos poucos com a carga inteira, linha por linha, e outro confere se o total bate com a contagem do Monitor.

**O que custa.** Se um erro passar de 100 ocorrências em uma hora, a leitura de hora em hora não basta. O teste acusa a diferença, e a saída é ler mais vezes. Foi o que fiz no teste com um milhão de erros.
