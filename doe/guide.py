"""Help texts shown next to each result ("What does this mean?") and the full user guide (PT / EN)."""
from __future__ import annotations

from .i18n import get_lang

EXPLAIN: dict[str, tuple[str, str]] = {
    "factors": (
        """
**Fatores** são as variáveis que você controla no experimento.
- **Numérico** (temperatura, tempo, concentração): digite o **mínimo (-1)** e o **máximo (+1)** da faixa que quer
  estudar. Escolha uma faixa larga o suficiente para o efeito aparecer, mas segura para o processo.
- **Categórico** (fornecedor, tipo de catalisador): digite os níveis separados por ponto e vírgula, ex.: `A; B; C`.
- **Unidade** é opcional e aparece nos gráficos.
- Use o **+** no fim da tabela para adicionar fatores e selecione a linha + Delete para remover.
""",
        """
**Factors** are the variables you control in the experiment.
- **Numeric** (temperature, time, concentration): type the **low (-1)** and **high (+1)** of the range to study.
  Pick a range wide enough for the effect to show up, but safe for the process.
- **Categorical** (supplier, catalyst type): type the levels separated by semicolons, e.g. `A; B; C`.
- **Unit** is optional and is shown on the charts.
- Use the **+** at the end of the table to add factors; select a row + Delete to remove it.
"""),
    "design_choice": (
        """
- **Muitos fatores (5 ou mais), descobrir quais importam (triagem):** Plackett-Burman ou fatorial fracionado de
  resolução III/IV.
- **Poucos fatores (2 a 5), efeitos e interações:** fatorial completo 2^k. Adicione pontos centrais para testar
  curvatura e estimar o erro puro.
- **Otimização / curvatura (superfície de resposta):**
  - **CCD**: o mais robusto, 5 níveis por fator. Use *Face centrada* se não puder sair dos limites, ou *Inscrito*
    para manter os axiais nos limites.
  - **Box-Behnken**: 3 níveis, menos corridas para 3-4 fatores e nunca testa todos os fatores no extremo ao mesmo
    tempo.
- **Fatores com níveis específicos (ex.: 3 temperaturas, 4 tempos):** fatorial multinível.
- **D-ótimo:** quando a região tem restrições (ex.: temperatura alta só com tempo curto), fatores categóricos com
  vários níveis, ou um número de corridas fixo.
- **Fatores categóricos:** nos planejamentos de 2 níveis precisam ter 2 níveis; em Box-Behnken/CCD o planejamento é
  repetido para cada nível.
- **Blocos:** quando as corridas não podem ser feitas em condições homogêneas (dias, lotes de matéria-prima,
  equipamentos). O bloco entra no modelo como fator categórico (codificação de efeitos), com coeficiente e
  teste na ANOVA/tabela de coeficientes; R², R² ajustado e R² predito medem o modelo após ajustar o bloco.

**Estratégia sequencial recomendada:** triagem → fatorial com pontos centrais → (se houver curvatura) aumentar
para CCD → otimização → corridas de confirmação.
""",
        """
- **Many factors (5 or more), find out which matter (screening):** Plackett-Burman or a resolution III/IV
  fractional factorial.
- **Few factors (2 to 5), effects and interactions:** 2^k full factorial. Add center points to test curvature and
  estimate pure error.
- **Optimization / curvature (response surface):**
  - **CCD**: the most robust, 5 levels per factor. Use *Face-centered* if you cannot go beyond the limits, or
    *Inscribed* to keep the axial points at the limits.
  - **Box-Behnken**: 3 levels, fewer runs for 3-4 factors and never runs all factors at their extremes at once.
- **Factors with specific levels (e.g. 3 temperatures, 4 times):** multilevel factorial.
- **D-optimal:** when the region has constraints (e.g. high temperature only with short time), categorical
  factors with many levels, or a fixed number of runs.
- **Categorical factors:** in two-level designs they must have 2 levels; in Box-Behnken/CCD the design is
  repeated for each level.
- **Blocks:** when the runs cannot be made under homogeneous conditions (days, raw-material lots, equipment). The
  block enters the model as a categorical factor (effect coding), with a coefficient and test in the ANOVA /
  coefficient table; R², adjusted R² and predicted R² measure the model after adjusting for the block.

**Recommended sequential strategy:** screening → factorial with center points → (if there is curvature) augment
to a CCD → optimization → confirmation runs.
"""),
    "mixture_choice": (
        """
- **Simplex-lattice {q, m}:** pontos com proporções 0, 1/m, 2/m... Grau 2 para modelo quadrático, grau 3 para
  cúbico.
- **Simplex-centroide:** componentes puros, misturas binárias 50:50, ternárias 1/3... Bom para o modelo cúbico
  especial.
- **Aumentado:** adiciona pontos axiais e o centroide, que testam a falta de ajuste.
- **D-ótimo / vértices extremos:** obrigatório quando há limites máximos (região restrita); também permite escolher
  o número de corridas, blocos e restrições.
- **Com fatores de processo:** o lattice/centroide é cruzado com um fatorial do processo (cada mistura em todas as
  condições). O cruzado completo cresce rápido: o D-ótimo escolhe um subconjunto que estima o modelo desejado com
  bem menos corridas.
""",
        """
- **Simplex-lattice {q, m}:** points with proportions 0, 1/m, 2/m... Degree 2 for a quadratic model, degree 3 for
  a cubic one.
- **Simplex-centroid:** pure components, 50:50 binary blends, 1/3 ternary blends... Good for the special cubic
  model.
- **Augmented:** adds axial points and the centroid, which test lack of fit.
- **D-optimal / extreme vertices:** required when there are upper bounds (constrained region); also lets you set
  the number of runs, blocks and constraints.
- **With process factors:** the lattice/centroid is crossed with a process factorial (every blend at every
  condition). The full cross grows fast: the D-optimal design picks a subset that estimates the desired model with
  far fewer runs.
"""),
    "design_table": (
        """
- **Ordem Padrão:** a ordem "lógica" do planejamento (útil para conferir e comparar com livros).
- **Ordem Execução:** a ordem em que você deve **realizar** os experimentos. É aleatorizada para que efeitos do
  tempo (aquecimento do equipamento, desgaste, umidade do dia) não se confundam com os efeitos dos fatores.
- **Tipo de Ponto:** fatorial (cantos), axial (estrela do CCD), central (centro, repetido para medir o erro puro),
  aresta (Box-Behnken), vértice/aresta/centroide (misturas), modelo/falta de ajuste/réplica (D-ótimo).
- **Bloco:** grupo de corridas feitas em condições homogêneas (mesmo dia, mesmo lote).
- As colunas das **respostas** ficam vazias: preencha-as depois de executar os experimentos.
""",
        """
- **Std Order:** the "logical" order of the design (useful to check it and compare with textbooks).
- **Run Order:** the order in which you should **run** the experiments. It is randomized so that time effects
  (equipment warm-up, wear, the day's humidity) are not confused with the factor effects.
- **Point Type:** factorial (corners), axial (CCD star), center (repeated to measure pure error), edge
  (Box-Behnken), vertex/edge/centroid (mixtures), model/lack of fit/replicate (D-optimal).
- **Block:** group of runs made under homogeneous conditions (same day, same lot).
- The **response** columns are empty: fill them in after running the experiments.
"""),
    "alias": (
        """
Em um fatorial **fracionado** algumas colunas são idênticas: os efeitos dessas colunas **não podem ser separados**
(estão confundidos). `A = BCD` significa que o efeito estimado para A é na verdade A + BCD. Como interações de 3
fatores costumam ser desprezíveis, atribuímos o efeito a A. A **resolução** resume isso: III = efeitos principais
confundidos com interações de 2; IV = principais livres, interações de 2 confundidas entre si; V = principais e
interações de 2 livres. Um **fold-over** (aba Dados → Aumentar) desfaz o confundimento.
""",
        """
In a **fractional** factorial some columns are identical: their effects **cannot be separated** (they are
aliased). `A = BCD` means that the effect estimated for A is actually A + BCD. Since three-factor interactions are
usually negligible, the effect is attributed to A. The **resolution** sums this up: III = main effects aliased
with two-factor interactions; IV = main effects clear, two-factor interactions aliased with each other; V = main
effects and two-factor interactions clear. A **fold-over** (Data tab → Augment) breaks the aliasing.
"""),
    "evaluation": (
        """
Avalie o planejamento **antes** de gastar tempo e material. Tudo é calculado em unidades do desvio-padrão do erro
(σ), que ainda é desconhecido.
- **GL do resíduo:** graus de liberdade para estimar o erro. Pelo menos 3-5 é recomendável; 0 = sem testes.
- **GL de erro puro / falta de ajuste:** erro puro vem de réplicas; falta de ajuste testa se o modelo é adequado.
- **Erro padrão (σ):** incerteza de cada coeficiente. Valores menores = estimativas mais precisas.
- **VIF:** 1 é ideal (termos independentes); acima de 10 os termos se confundem.
- **Poder (%):** probabilidade de detectar um efeito do tamanho escolhido (sinal/ruído = variação da resposta
  causada pelo termo na região dos fatores, dividida por σ; para efeitos principais, do mínimo ao máximo do fator;
  para A², do centro ao extremo). Procure ≥ 80%. Se for baixo, adicione corridas/réplicas.
- **Alavancagem máxima:** perto de 1 = uma corrida domina o modelo naquele ponto (perdê-la é grave).
- **FDS (fração do espaço):** mostra que fração da região tem erro padrão da previsão abaixo de cada valor.
  Curva baixa e plana = previsões precisas em toda a região (ótimo para superfícies de resposta).
- **D-eficiência:** compara com um planejamento ortogonal ideal de mesmo tamanho (100% = ótimo).
""",
        """
Evaluate the design **before** spending time and material. Everything is in units of the error standard
deviation (σ), which is still unknown.
- **Residual df:** degrees of freedom to estimate the error. At least 3-5 is recommended; 0 = no tests.
- **Pure error / lack-of-fit df:** pure error comes from replicates; lack of fit tests whether the model is adequate.
- **Std. error (σ):** uncertainty of each coefficient. Smaller = more precise estimates.
- **VIF:** 1 is ideal (independent terms); above 10 the terms get confounded.
- **Power (%):** probability of detecting an effect of the chosen size (signal/noise = response change caused by
  the term across the factor region, divided by σ; for main effects, from the factor low to high; for A², from the
  centre to the edge). Aim for ≥ 80%. If it is low, add runs/replicates.
- **Max leverage:** close to 1 = a single run dominates the model at that point (losing it is serious).
- **FDS (fraction of design space):** shows what fraction of the region has a prediction standard error below each
  value. A low, flat curve = precise predictions everywhere (ideal for response surfaces).
- **D-efficiency:** compares with an ideal orthogonal design of the same size (100% = optimal).
"""),
    "data": (
        """
1. Execute os experimentos na **Ordem Execução**.
2. Digite ou **cole (Ctrl+V)** os resultados nas colunas de resposta (pode copiar direto do Excel).
3. Corridas com resposta vazia são ignoradas na análise; você pode analisar com resultados parciais.
4. Se uma corrida saiu diferente do planejado (ex.: temperatura real 82 em vez de 80), **corrija o valor do fator**:
   a análise usa os valores reais.
5. Salve o Excel (barra lateral) para não perder os dados.
""",
        """
1. Run the experiments in **Run Order**.
2. Type or **paste (Ctrl+V)** the results into the response columns (you can copy straight from Excel).
3. Runs with an empty response are skipped in the analysis; you can analyse partial results.
4. If a run deviated from the plan (e.g. actual temperature 82 instead of 80), **correct the factor value**: the
   analysis uses the actual values.
5. Save the Excel file (sidebar) so you don't lose the data.
"""),
    "augment": (
        """
**Experimentação sequencial**: em vez de um experimento enorme, comece pequeno e adicione corridas conforme o que
os resultados mostram.
- **D-ótimo:** escolhe as corridas que, junto com as já feitas, melhor estimam um modelo maior (ex.: fatorial →
  quadrático quando há curvatura).
- **Pontos axiais:** transforma um fatorial 2^k em composto central (CCD).
- **Fold-over:** espelha os sinais de um fracionado para separar efeitos confundidos.
- **Pontos centrais/centroide:** estimam erro puro e testam curvatura.
- **Réplicas:** repetem tudo, aumentando a precisão e o poder dos testes.
Coloque as novas corridas em um **novo bloco**: diferenças entre as duas etapas (dia, lote) não contaminam os efeitos.
""",
        """
**Sequential experimentation**: instead of one huge experiment, start small and add runs according to what the
results show.
- **D-optimal:** chooses the runs that, together with the existing ones, best estimate a larger model (e.g.
  factorial → quadratic when there is curvature).
- **Axial points:** turns a 2^k factorial into a central composite design (CCD).
- **Fold-over:** mirrors the signs of a fraction to separate aliased effects.
- **Center points/centroid:** estimate pure error and test curvature.
- **Replicates:** repeat everything, improving precision and the power of the tests.
Put the new runs in a **new block**: differences between the two stages (day, lot) do not contaminate the effects.
"""),
    "anova": (
        """
A **ANOVA** divide a variação total da resposta em partes: o que o modelo explica e o que sobra (ruído).
- **SQ (soma de quadrados):** quanto da variação cada fonte explica.
- **GL (graus de liberdade):** número de informações independentes usadas por cada fonte.
- **QM = SQ/GL:** variação média por grau de liberdade.
- **F = QM da fonte / QM do resíduo:** quantas vezes o efeito é maior que o ruído. F grande = efeito real.
- **p-valor:** probabilidade de um F tão grande aparecer **só por acaso**. Abaixo de α (ex.: 0,05) = significativo
  (em vermelho).
- **Linhas:** *Modelo* (todos os termos juntos), cada termo (A, B, AB, A²...), *Blocos* (removidos antes, sem
  teste), *Resíduo* (erro), *Falta de ajuste* (o modelo está adequado? deve ser **não** significativa), *Erro
  puro* (variação entre réplicas), *Total*.
- **SQ tipo III:** cada termo é testado como se fosse o último a entrar no modelo.
""",
        """
**ANOVA** splits the total variation of the response into parts: what the model explains and what is left (noise).
- **Sum of squares:** how much variation each source explains.
- **df (degrees of freedom):** number of independent pieces of information used by each source.
- **Mean square = SS/df:** average variation per degree of freedom.
- **F = mean square of the source / residual mean square:** how many times the effect is larger than the noise.
  Large F = real effect.
- **p-value:** probability of an F this large happening **just by chance**. Below α (e.g. 0.05) = significant
  (in red).
- **Rows:** *Model* (all terms together), each term (A, B, AB, A²...), *Blocks* (removed first, not tested),
  *Residual* (error), *Lack of fit* (is the model adequate? it should be **not** significant), *Pure error*
  (variation between replicates), *Total*.
- **Type III SS:** each term is tested as if it were the last one entering the model.
"""),
    "coef": (
        """
- **Coeficiente** (unidades codificadas): quanto a resposta muda quando o fator vai do centro (0) ao máximo (+1).
  O **efeito** (do mínimo ao máximo) é 2 × coeficiente. Sinal + = aumenta a resposta.
- Como todos os fatores estão na mesma escala (-1 a +1), **os coeficientes são comparáveis**: o maior em módulo é
  o fator mais importante.
- **Termos AB:** interação (o efeito de A depende do nível de B). **A²:** curvatura.
- **Erro padrão e IC 95%:** incerteza do coeficiente. Se o intervalo contém 0, o termo pode ser nulo.
- **t = coeficiente / erro padrão** e seu **p-valor**.
- **VIF:** 1 = termo independente dos outros; > 10 = multicolinearidade.
- **Categóricos** usam codificação de efeitos: cada coeficiente é a diferença do nível em relação à média dos níveis.
- **Misturas:** coeficientes em pseudo-componentes; o coeficiente linear é a resposta prevista para o componente
  puro (na região), e os termos binários indicam sinergia (+) ou antagonismo (−).
""",
        """
- **Coefficient** (coded units): how much the response changes when the factor goes from the center (0) to the
  high level (+1). The **effect** (low to high) is 2 × coefficient. Positive sign = increases the response.
- Since all factors are on the same scale (-1 to +1), **coefficients are comparable**: the largest in absolute
  value is the most important factor.
- **AB terms:** interaction (the effect of A depends on the level of B). **A²:** curvature.
- **Std. error and 95% CI:** uncertainty of the coefficient. If the interval contains 0, the term may be zero.
- **t = coefficient / std. error** and its **p-value**.
- **VIF:** 1 = term independent of the others; > 10 = multicollinearity.
- **Categorical factors** use effect coding: each coefficient is the difference of a level from the average of
  the levels.
- **Mixtures:** coefficients in pseudo-components; a linear coefficient is the predicted response of the pure
  component (within the region), and binary terms show synergy (+) or antagonism (−).
"""),
    "fit_stats": (
        """
| Estatística | O que é | Bom valor |
|---|---|---|
| **R²** | fração da variação explicada pelo modelo | perto de 1 |
| **R² ajustado** | R² penalizado pelo número de termos | perto do R² |
| **R² predito** | quão bem o modelo prevê corridas **novas** (validação cruzada PRESS) | diferença < 0,2 do ajustado |
| **Precisão adequada** | razão sinal/ruído (faixa prevista / erro médio da previsão) | > 4 |
| **Desvio padrão** | erro típico de uma medição (√QM do resíduo) | pequeno vs a resposta |
| **CV %** | desvio padrão / média | < 10% em geral |
| **PRESS** | soma dos erros de previsão "deixando uma corrida de fora" | quanto menor melhor |
""",
        """
| Statistic | What it is | Good value |
|---|---|---|
| **R²** | fraction of the variation explained by the model | close to 1 |
| **Adjusted R²** | R² penalized for the number of terms | close to R² |
| **Predicted R²** | how well the model predicts **new** runs (PRESS cross-validation) | within 0.2 of adjusted |
| **Adequate precision** | signal-to-noise ratio (predicted range / average prediction error) | > 4 |
| **Std. dev.** | typical error of one measurement (√ residual mean square) | small vs the response |
| **C.V. %** | std. dev. / mean | usually < 10% |
| **PRESS** | sum of "leave one run out" prediction errors | the smaller the better |
"""),
    "equations": (
        """
- **Equação codificada:** fatores de -1 a +1. Serve para **comparar** a importância dos termos (coeficientes
  diretamente comparáveis). Não use para calcular com valores reais.
- **Equação em unidades reais:** use para **calcular previsões** com os valores reais dos fatores (ex.: em uma
  planilha). Os coeficientes dependem das unidades, então não indicam importância.
- Com **fatores categóricos**, há uma equação para cada nível (ou combinação de níveis).
- Com **transformação** (ln, raiz...), a equação dá a resposta transformada: aplique a inversa para voltar.
""",
        """
- **Coded equation:** factors from -1 to +1. Use it to **compare** the importance of the terms (coefficients are
  directly comparable). Do not use it with actual values.
- **Actual-units equation:** use it to **compute predictions** from the actual factor values (e.g. in a
  spreadsheet). Its coefficients depend on the units, so they do not show importance.
- With **categorical factors**, there is one equation per level (or combination of levels).
- With a **transform** (ln, sqrt...), the equation gives the transformed response: apply the inverse to go back.
"""),
    "pareto": (
        """
Cada barra é um termo do modelo, ordenado pelo **efeito padronizado** (|t| = efeito / erro padrão). A linha
tracejada é o **valor crítico** do teste t para o α escolhido: barras que a ultrapassam (cor de "significativo")
têm efeito real; as demais podem ser apenas ruído. Use para decidir rapidamente quais fatores e interações
importam. Personalize as cores de cada barra em **✏️ Editar gráfico**.
""",
        """
Each bar is a model term, sorted by its **standardized effect** (|t| = effect / standard error). The dashed line
is the **critical value** of the t test for the chosen α: bars that cross it ("significant" color) have a real
effect; the others may be just noise. Use it to quickly decide which factors and interactions matter. Customize
the color of each bar in **✏️ Edit chart**.
"""),
    "half_normal": (
        """
Os efeitos são ordenados pelo tamanho e comparados com o que se esperaria de **puro ruído** (reta tracejada).
Efeitos pequenos (ruído) ficam sobre a reta; efeitos **reais se afastam para a direita**. Muito útil em fatoriais
sem réplicas, onde não há erro para os testes t.
""",
        """
The effects are sorted by size and compared with what pure **noise** would give (dashed line). Small effects
(noise) lie on the line; **real effects move away to the right**. Very useful in unreplicated factorials, where
there is no error for t tests.
"""),
    "main_effects": (
        """
Mostra como a resposta prevista muda quando **um** fator varia do mínimo ao máximo, com os demais fixos no ponto
de referência (centro). Linha **inclinada** = fator influente; **curva** = efeito quadrático; **plana** = sem
efeito. A faixa sombreada é o intervalo de confiança de 95% da média prevista. Atenção: se houver interações, o
efeito de um fator muda conforme os outros (veja *Interações*).
""",
        """
Shows how the predicted response changes when **one** factor goes from low to high, with the others held at the
reference point (center). **Sloped** line = influential factor; **curved** = quadratic effect; **flat** = no
effect. The shaded band is the 95% confidence interval of the predicted mean. Note: if there are interactions,
one factor's effect depends on the others (see *Interactions*).
"""),
    "interaction": (
        """
Cada linha mostra o efeito do fator do eixo X com o outro fator em um nível. **Linhas paralelas = sem interação**
(o efeito de X é o mesmo em qualquer nível do outro fator). **Linhas que se abrem, se cruzam ou têm inclinações
diferentes = interação**: a melhor escolha de um fator depende do outro.
""",
        """
Each line shows the effect of the X-axis factor with the other factor at one level. **Parallel lines = no
interaction** (the effect of X is the same at any level of the other factor). **Lines that diverge, cross or have
different slopes = interaction**: the best setting of one factor depends on the other.
"""),
    "surface": (
        """
A **superfície 3D** e o **contorno** mostram a resposta prevista em função de dois fatores (os demais fixos nos
valores escolhidos). No contorno, cada linha liga pontos com a **mesma resposta** (como curvas de nível de um
mapa). Use para localizar regiões de máximo, mínimo, sela ou platô e ver o compromisso entre fatores. Os pontos
são os experimentos feitos nessa "fatia". Troque a paleta de cores em **🎨 Aparência** ou **✏️ Editar gráfico**.
""",
        """
The **3D surface** and the **contour** show the predicted response as a function of two factors (the others held
at the chosen values). In the contour, each line joins points with the **same response** (like elevation lines on
a map). Use them to find maxima, minima, saddles or plateaus and to see trade-offs between factors. The points are
the runs made on that "slice". Change the color palette in **🎨 Appearance** or **✏️ Edit chart**.
"""),
    "perturbation": (
        """
Compara todos os fatores no mesmo gráfico: cada curva varia um fator a partir do ponto de referência (0), com os
outros fixos. Curvas **íngremes** = fatores sensíveis; **curvas** = efeito quadrático; **planas** = pouco
influentes. Ótimo para ver rapidamente quais fatores mais mexem na resposta perto do ponto de interesse.
""",
        """
Compares all factors on the same chart: each curve moves one factor away from the reference point (0) with the
others fixed. **Steep** curves = sensitive factors; **curved** = quadratic effect; **flat** = little influence.
Great to see quickly which factors move the response most around the point of interest.
"""),
    "residuals": (
        """
Os **resíduos** (observado − previsto) verificam se as premissas da análise valem:
1. **Probabilidade normal:** pontos sobre a reta = resíduos normais. Curva em "S" = caudas pesadas; pontos isolados
   = possíveis outliers.
2. **Resíduos vs previstos:** nuvem sem padrão = variância constante. **Funil** (abre com a resposta) = use uma
   transformação (ln, raiz; veja o Box-Cox).
3. **Resíduos vs ordem:** sem tendência = sem efeito do tempo. Tendência/degraus = deriva do equipamento ou
   variável não controlada (considere blocos).
4. **Previsto vs observado:** pontos perto da diagonal = bom ajuste.
Resíduos **studentizados** além de ±3 (linhas pontilhadas) sugerem outliers: verifique antes de excluir.
""",
        """
The **residuals** (actual − predicted) check whether the assumptions of the analysis hold:
1. **Normal probability:** points on the line = normal residuals. "S" shape = heavy tails; isolated points =
   possible outliers.
2. **Residuals vs predicted:** patternless cloud = constant variance. **Funnel** (widening with the response) = use
   a transform (ln, sqrt; see Box-Cox).
3. **Residuals vs run order:** no trend = no time effect. Trends/steps = equipment drift or an uncontrolled
   variable (consider blocks).
4. **Predicted vs actual:** points near the diagonal = good fit.
**Studentized** residuals beyond ±3 (dotted lines) suggest outliers: check them before excluding.
"""),
    "residual_table": (
        """
- **Resíduo studentizado:** resíduo dividido pelo seu erro padrão; |valor| > 3 = suspeito.
- **Alavancagem:** quanto a corrida "puxa" o modelo para si (0 a 1). Alta = ponto isolado na região.
- **Distância de Cook:** influência total da corrida no modelo. > 1 = o modelo muda muito sem ela.
""",
        """
- **Studentized residual:** residual divided by its standard error; |value| > 3 = suspicious.
- **Leverage:** how much the run "pulls" the model towards itself (0 to 1). High = isolated point in the region.
- **Cook's distance:** total influence of the run on the model. > 1 = the model changes a lot without it.
"""),
    "boxcox": (
        """
O **Box-Cox** procura a melhor potência λ para transformar a resposta (y^λ) de modo que os resíduos fiquem com
variância constante e normais. A curva mostra ln(SSE) para cada λ: o **mínimo** é o λ ótimo e as linhas
pontilhadas marcam o **intervalo de confiança de 95%**. Se o λ da transformação atual (losango) estiver dentro do
intervalo, não precisa mudar. Valores usuais: λ = 1 (nenhuma), 0,5 (raiz), 0 (ln), −1 (1/y).
""",
        """
**Box-Cox** looks for the best power λ to transform the response (y^λ) so that the residuals have constant
variance and are normal. The curve shows ln(SSE) for each λ: the **minimum** is the best λ and the dotted lines
mark the **95% confidence interval**. If the λ of the current transform (diamond) is inside the interval, no
change is needed. Usual values: λ = 1 (none), 0.5 (sqrt), 0 (ln), −1 (1/y).
"""),
    "prediction": (
        """
Digite as condições e veja a resposta prevista.
- **IC (intervalo de confiança):** onde está a **média** da resposta nessas condições (95% de confiança).
- **IP (intervalo de predição):** onde deve cair **uma nova corrida** individual. É mais largo, pois inclui o ruído.
Use o IP para as **corridas de confirmação**: se o resultado cair dentro dele, o modelo foi confirmado.
""",
        """
Type the conditions and see the predicted response.
- **CI (confidence interval):** where the **mean** response at these conditions lies (95% confidence).
- **PI (prediction interval):** where **a single new run** should fall. It is wider because it includes the noise.
Use the PI for **confirmation runs**: if the result falls inside it, the model is confirmed.
"""),
    "significance_heatmap": (
        """
O **mapa de significância** cruza **termos do modelo** (colunas) com **respostas** (linhas).
- Cada célula colorida é um termo com p-valor (por padrão só p < α).
- A cor é **−log₁₀(p)**: quanto mais intensa, menor o p (mais evidência contra o efeito nulo).
- Células sem termo significativo entram como **0** na escala (o colorbar começa em 0).
- Serve para qualquer DoE (fatorial, RSM, mistura, com/sem bloco) desde que haja **≥2 respostas** ajustadas.
- Use o α do mapa e as opções «só significativos» / «incluir bloco» para afinar a leitura — não altera os modelos.
""",
        """
The **significance map** crosses **model terms** (columns) with **responses** (rows).
- Each colored cell is a term with a p-value (by default only p < α).
- Color is **−log₁₀(p)**: more intense means smaller p (stronger evidence against the null).
- Cells without a significant term are coded as **0** on the scale (the colorbar starts at 0).
- Works for any DoE (factorial, RSM, mixture, with/without blocks) as long as **≥2 responses** are fitted.
- Use the map α and the «significant only» / «include block» options to refine the view — models are unchanged.
"""),
    "ternary": (
        """
No **gráfico ternário** cada vértice é um componente puro (dentro dos limites), cada aresta é uma mistura binária
e o interior são misturas dos três. As cores/linhas de contorno mostram a resposta prevista. Áreas em branco
estão fora dos limites dos componentes. Os números nos vértices são a quantidade real do componente naquele
vértice. Com mais de 3 componentes, os demais ficam fixos nos valores escolhidos.
""",
        """
In the **ternary plot** each vertex is a pure component (within its limits), each edge is a binary blend and the
interior holds three-component blends. Colors/contour lines show the predicted response. Blank areas lie outside
the component limits. The numbers at the vertices are the actual amount of the component at that vertex. With
more than 3 components, the others are held at the chosen values.
"""),
    "cox": (
        """
O **traço de Cox** mostra o efeito de cada componente: a partir da mistura de referência, aumenta-se (ou diminui-se)
um componente mantendo a **proporção** entre os demais. Curvas **inclinadas** = componentes influentes; curvas
**planas** = componente pode ser trocado pelos outros sem mudar a resposta. Útil com 4+ componentes, quando não dá
para ver tudo em um ternário.
""",
        """
The **Cox trace plot** shows the effect of each component: starting from the reference blend, one component is
increased (or decreased) while keeping the **ratio** between the others. **Sloped** curves = influential
components; **flat** curves = the component can be swapped for the others without changing the response. Useful
with 4+ components, when a ternary plot cannot show everything.
"""),
    "process_tab": (
        """
Em experimentos **mistura + processo**, o efeito dos fatores de processo pode depender da formulação
(interação mistura × processo). Escolha uma mistura fixa e veja os efeitos e superfícies do processo; troque a
mistura para comparar.
""",
        """
In **mixture + process** experiments, the effect of the process factors may depend on the formulation (mixture ×
process interaction). Pick a fixed blend and look at the process effects and surfaces; switch blends to compare.
"""),
    "desirability": (
        """
A **desejabilidade** (Derringer-Suich) converte cada resposta em uma nota **d entre 0 e 1**:
- **Maximizar:** d = 0 abaixo do limite inferior, sobe até 1 no limite superior (o "bom o suficiente").
- **Minimizar:** o inverso.
- **Alvo:** d = 1 no alvo, caindo a 0 nos limites.
- **Dentro da faixa:** d = 1 entre os limites, 0 fora.
- **Peso:** forma da curva (1 = linear; > 1 exige chegar mais perto do ideal; < 1 é mais tolerante).
- **Importância (1-5):** quanto essa resposta pesa no compromisso entre respostas.
A **desejabilidade global D** é a média geométrica ponderada dos d: se **qualquer** resposta for inaceitável
(d = 0), D = 0. O otimizador procura as condições com o maior D.
""",
        """
**Desirability** (Derringer-Suich) turns each response into a score **d between 0 and 1**:
- **Maximize:** d = 0 below the lower limit, rising to 1 at the upper limit ("good enough").
- **Minimize:** the opposite.
- **Target:** d = 1 at the target, dropping to 0 at the limits.
- **In range:** d = 1 between the limits, 0 outside.
- **Weight:** shape of the curve (1 = linear; > 1 demands getting closer to the ideal; < 1 is more lenient).
- **Importance (1-5):** how much this response counts in the trade-off between responses.
The **overall desirability D** is the weighted geometric mean of the d's: if **any** response is unacceptable
(d = 0), D = 0. The optimizer looks for the settings with the highest D.
"""),
    "solutions": (
        """
O otimizador lista **até 100 soluções** (ou o máximo que a busca conseguir), **ranqueadas pela desejabilidade
global D** — média geométrica ponderada pela **Importância** de cada resposta. Solução 1 = melhor compromisso.
As colunas mostram fatores, respostas previstas, **d** individual e D. Soluções com D parecido são alternativas
quase equivalentes: escolha a mais barata, segura ou robusta. **Sempre confirme** com 2–3 corridas na condição
escolhida e compare com o intervalo de predição.
""",
        """
The optimizer lists **up to 100 solutions** (or as many as the search can find), **ranked by overall desirability
D** — the geometric mean weighted by each response's **Importance**. Solution 1 = best trade-off. Columns show
factors, predicted responses, individual **d** and D. Solutions with similar D are near-equivalent alternatives:
pick the cheapest, safest or most robust. **Always confirm** with 2–3 runs at the chosen setting and compare with
the prediction interval.
"""),
    "chart_edit": (
        """
- **Direto no gráfico:** clique no título, nos títulos dos eixos, na legenda ou nos textos para editá-los; arraste a
  legenda. Ótimo para ajustar antes de baixar a imagem (ícone 📷 na barra do gráfico). Essas edições somem quando o
  gráfico é recalculado.
- **✏️ Editar gráfico** (abaixo de cada gráfico): títulos, textos, cor de cada barra/série, paleta e altura. Fica
  salvo durante a sessão.
- **🎨 Aparência dos gráficos** (barra lateral): fontes, tamanhos, cores dos títulos e eixos, grade, fundo,
  paletas e formato/resolução da imagem exportada, para **todos** os gráficos.
""",
        """
- **Directly on the chart:** click the title, axis titles, legend or texts to edit them; drag the legend. Great for
  fine-tuning before downloading the image (📷 icon on the chart toolbar). These edits are lost when the chart is
  recomputed.
- **✏️ Edit chart** (below each chart): titles, texts, color of each bar/series, palette and height. Kept during
  the session.
- **🎨 Chart appearance** (sidebar): fonts, sizes, colors of titles and axes, grid, background, palettes and
  format/resolution of the exported image, for **all** charts.
"""),
}


GUIDE = (
    """
## Guia completo do DoE Studio

### 1. O que é planejamento de experimentos (DoE)?
Em vez de variar **um fator de cada vez**, o DoE varia **vários fatores ao mesmo tempo** seguindo um plano.
Com menos experimentos você descobre **quais fatores importam**, **como interagem** e **qual a melhor condição**,
com uma equação (modelo) que prevê a resposta em toda a região estudada.

### 2. Passo a passo
1. **Planejamento:** escolha *Processo* (fatores independentes, como temperatura e tempo) ou *Mistura*
   (componentes de uma formulação que somam 100%). Digite os fatores, escolha o planejamento, veja a
   **avaliação** (poder, FDS) e clique em **Usar este planejamento**. Baixe a planilha para o laboratório.
2. **Execute** os experimentos na ordem da coluna **Ordem Execução** (aleatorizada).
3. **Dados:** digite/cole os resultados ou importe a planilha preenchida. Se precisar, **aumente** o planejamento.
4. **Análise:** para cada resposta, comece com o modelo sugerido. Leia a **interpretação automática**, a ANOVA,
   o Pareto e os resíduos; remova termos não significativos; verifique o Box-Cox.
5. **Otimização:** defina os objetivos de cada resposta e clique em **Otimizar**.
6. **Confirme:** rode 2-3 experimentos na condição ótima e compare com o intervalo de predição (aba Previsão).

### 3. Glossário
| Termo | Significado |
|---|---|
| Fator | variável controlada (temperatura, tempo...) |
| Nível | valor do fator usado no experimento (ex.: 60 e 90 °C) |
| Resposta | resultado medido (rendimento, dureza...) |
| Corrida | um experimento (uma linha da tabela) |
| Efeito principal | mudança média da resposta quando um fator vai do mínimo ao máximo |
| Interação | quando o efeito de um fator depende do nível de outro |
| Curvatura | resposta que não varia em linha reta (termos A², pontos centrais) |
| Unidades codificadas | escala -1 (mínimo) a +1 (máximo); permite comparar efeitos |
| Réplica | repetição completa de uma condição; mede o erro puro |
| Bloco | grupo de corridas homogêneas (mesmo dia/lote); seu efeito é removido |
| Aleatorização | ordem sorteada para não confundir efeitos com o tempo |
| Confundimento (alias) | dois efeitos que não podem ser separados no planejamento |
| Resolução | grau de confundimento de um fracionado (III, IV, V) |
| p-valor | chance de o efeito observado ser só ruído |
| α (alfa) | limite do p-valor para chamar algo de significativo (geralmente 0,05) |
| Falta de ajuste | teste de se o modelo descreve bem os dados |
| Desejabilidade | nota de 0 a 1 para combinar várias respostas na otimização |
| Pseudo-componente | escala 0-1 dos componentes de mistura respeitando os mínimos |

### 4. Como ler os resultados (resumo)
| Item | O que procurar |
|---|---|
| p-valor do modelo | < α (modelo significativo) |
| p-valor de cada termo | < α: o termo tem efeito real |
| Falta de ajuste | p > α (o modelo descreve bem os dados) |
| R² ajustado vs R² predito | diferença < 0,2 |
| Precisão adequada | > 4 |
| Resíduos | normais, sem padrão, sem pontos fora de ±3 |
| Box-Cox | transformação atual dentro do IC de λ |

### 5. Recursos
- **Planejamentos de processo:** fatorial 2^k, multinível, fracionado (com estrutura de confundimento),
  Plackett-Burman, Box-Behnken, CCD (circunscrito, inscrito, face centrada), D-ótimo com restrições e blocos.
- **Misturas:** simplex-lattice, simplex-centroide, aumentados, vértices extremos/D-ótimo com limites e restrições;
  modelos de Scheffé; gráficos ternários, superfície 3D e traço de Cox.
- **Mistura + processo:** modelos cruzados ou reduzidos, planejamentos cruzados ou D-ótimos.
- **Fatores categóricos** com codificação de efeitos e **blocos** em todos os tipos.
- **Avaliação do planejamento:** graus de liberdade, erro padrão, VIF, poder, alavancagem, FDS, D-eficiência.
- **Aumento sequencial:** D-ótimo, axiais, fold-over, centrais, réplicas.
- **Análise:** ANOVA tipo III, falta de ajuste, coeficientes com IC e VIF, R² predito, precisão adequada,
  Lenth para fatoriais saturados, transformações, Box-Cox, remoção automática de termos com hierarquia,
  diagnóstico de resíduos (studentizados, alavancagem, Cook), interpretação automática.
- **Gráficos:** Pareto, meio-normal, efeitos principais, interações, superfície 3D, contorno, perturbação,
  ternário, traço de Cox, resíduos, Box-Cox, FDS, desejabilidade. Todos editáveis.
- **Otimização:** desejabilidade com várias respostas, objetivos, pesos e importâncias, regiões restritas e
  fatores fixos.
- **Excel:** planilha para o laboratório, importação, relatório por resposta e resultados da otimização.
- **Idiomas:** português e inglês (seletor na barra lateral).

### 6. Personalizar os gráficos
- **Clique** no título, nos eixos ou na legenda de qualquer gráfico para editar o texto ali mesmo; o ícone 📷 baixa
  a imagem com as suas edições.
- **✏️ Editar gráfico** (abaixo de cada gráfico): títulos dos eixos, legendas, cor de cada barra/série/ponto,
  paleta e altura. Fica salvo na sessão.
- **🎨 Aparência dos gráficos** (barra lateral): fonte, tamanho e cor dos títulos e dos eixos, linhas e grade,
  fundo, tema, paletas de contorno e de séries, cores de significativo/não significativo, formato (PNG, SVG...)
  e resolução da imagem.

### 7. Dicas e perguntas frequentes
- **Quantos pontos centrais?** 3 a 6 costumam bastar para estimar o erro puro e testar curvatura.
- **O modelo não é significativo.** Faixas muito estreitas, erro de medição grande ou fatores sem efeito. Amplie
  as faixas, replique ou revise a medição.
- **Falta de ajuste significativa.** Tente um modelo de ordem maior (pode precisar aumentar o planejamento),
  uma transformação, ou verifique outliers.
- **R² alto mas R² predito baixo.** Excesso de termos ou corridas muito influentes: simplifique o modelo.
- **Resíduos em funil.** Use ln ou raiz (veja o Box-Cox).
- **Não posso sair dos limites.** Use CCD face centrada, Box-Behnken ou D-ótimo.
- **Fatores difíceis de mudar** (ex.: temperatura do forno): agrupe as corridas em blocos e informe isso na análise.
- **Unidades codificadas vs reais:** a equação codificada compara efeitos; a real serve para calcular.
""",
    """
## DoE Studio complete guide

### 1. What is design of experiments (DoE)?
Instead of changing **one factor at a time**, DoE changes **several factors at once** following a plan. With
fewer experiments you find out **which factors matter**, **how they interact** and **which setting is best**,
with an equation (model) that predicts the response throughout the studied region.

### 2. Step by step
1. **Design:** choose *Process* (independent factors such as temperature and time) or *Mixture* (components of a
   formulation that add up to 100%). Type the factors, choose the design, check the **evaluation** (power, FDS)
   and click **Use this design**. Download the spreadsheet for the lab.
2. **Run** the experiments in the order of the **Run Order** column (randomized).
3. **Data:** type/paste the results or import the completed spreadsheet. If needed, **augment** the design.
4. **Analysis:** for each response, start with the suggested model. Read the **automatic interpretation**, the
   ANOVA, the Pareto chart and the residuals; remove non-significant terms; check Box-Cox.
5. **Optimization:** set the goal of each response and click **Optimize**.
6. **Confirm:** make 2-3 runs at the optimum and compare with the prediction interval (Prediction tab).

### 3. Glossary
| Term | Meaning |
|---|---|
| Factor | controlled variable (temperature, time...) |
| Level | value of a factor used in the experiment (e.g. 60 and 90 °C) |
| Response | measured result (yield, hardness...) |
| Run | one experiment (one row of the table) |
| Main effect | average change of the response when a factor goes from low to high |
| Interaction | when the effect of one factor depends on the level of another |
| Curvature | response that does not change linearly (A² terms, center points) |
| Coded units | scale -1 (low) to +1 (high); makes effects comparable |
| Replicate | full repetition of a setting; measures pure error |
| Block | group of homogeneous runs (same day/lot); its effect is removed |
| Randomization | random run order so effects are not confused with time |
| Alias | two effects that cannot be separated in the design |
| Resolution | degree of aliasing of a fraction (III, IV, V) |
| p-value | chance that the observed effect is just noise |
| α (alpha) | p-value threshold for calling something significant (usually 0.05) |
| Lack of fit | test of whether the model describes the data well |
| Desirability | 0-1 score used to combine several responses in optimization |
| Pseudo-component | 0-1 scale of mixture components that respects the minimums |

### 4. Reading the results (summary)
| Item | What to look for |
|---|---|
| Model p-value | < α (significant model) |
| p-value of each term | < α: the term has a real effect |
| Lack of fit | p > α (the model fits the data) |
| Adjusted vs predicted R² | difference < 0.2 |
| Adequate precision | > 4 |
| Residuals | normal, patternless, no points beyond ±3 |
| Box-Cox | current transform inside the λ CI |

### 5. Features
- **Process designs:** 2^k factorial, multilevel, fractional (with alias structure), Plackett-Burman,
  Box-Behnken, CCD (circumscribed, inscribed, face-centered), D-optimal with constraints and blocks.
- **Mixtures:** simplex-lattice, simplex-centroid, augmented, extreme vertices/D-optimal with bounds and
  constraints; Scheffé models; ternary plots, 3D surface and Cox trace.
- **Mixture + process:** crossed or reduced models, crossed or D-optimal designs.
- **Categorical factors** with effect coding and **blocks** in every design type.
- **Design evaluation:** degrees of freedom, standard errors, VIF, power, leverage, FDS, D-efficiency.
- **Sequential augmentation:** D-optimal, axial, fold-over, center points, replicates.
- **Analysis:** type III ANOVA, lack of fit, coefficients with CI and VIF, predicted R², adequate precision,
  Lenth for saturated factorials, transforms, Box-Cox, automatic hierarchical term removal, residual diagnostics
  (studentized, leverage, Cook), automatic interpretation.
- **Charts:** Pareto, half-normal, main effects, interactions, 3D surface, contour, perturbation, ternary, Cox
  trace, residuals, Box-Cox, FDS, desirability. All editable.
- **Optimization:** multi-response desirability with goals, weights and importances, constrained regions and
  fixed factors.
- **Excel:** lab spreadsheet, import, per-response report and optimization results.
- **Languages:** Portuguese and English (selector in the sidebar).

### 6. Customizing charts
- **Click** the title, axes or legend of any chart to edit the text in place; the 📷 icon downloads the image with
  your edits.
- **✏️ Edit chart** (below each chart): axis titles, legends, color of each bar/series/point, palette and height.
  Kept for the session.
- **🎨 Chart appearance** (sidebar): font, size and color of titles and axes, axis lines and grid, background,
  theme, contour and series palettes, significant/non-significant colors, image format (PNG, SVG...) and
  resolution.

### 7. Tips and FAQ
- **How many center points?** 3 to 6 are usually enough to estimate pure error and test curvature.
- **The model is not significant.** Ranges too narrow, large measurement error or factors without effect. Widen
  the ranges, replicate or review the measurement.
- **Significant lack of fit.** Try a higher-order model (you may need to augment the design), a transform, or
  check outliers.
- **High R² but low predicted R².** Too many terms or very influential runs: simplify the model.
- **Funnel-shaped residuals.** Use ln or sqrt (see Box-Cox).
- **I can't go beyond the limits.** Use a face-centered CCD, Box-Behnken or D-optimal.
- **Hard-to-change factors** (e.g. oven temperature): group the runs into blocks and declare them in the analysis.
- **Coded vs actual units:** the coded equation compares effects; the actual one is for calculations.
""",
)


def text(key: str) -> str:
    pt, en = EXPLAIN[key]
    return en if get_lang() == "en" else pt


def guide() -> str:
    return GUIDE[1] if get_lang() == "en" else GUIDE[0]
