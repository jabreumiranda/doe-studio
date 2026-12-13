# DoE Studio: Windows

[Português](#pt) | [English](#en)

<a id="pt"></a>

## Português

Programa para **planejamento e análise de experimentos (DoE)**: fatoriais, Plackett-Burman, Box-Behnken, composto central (CCD), D-ótimo, misturas (simplex e vértices extremos), mistura + processo, blocos, ANOVA, equações, gráficos de Pareto, superfícies de resposta, diagnóstico de resíduos, Box-Cox e otimização por desejabilidade.

Ele roda no seu computador e abre no navegador (Edge, Chrome, Firefox). Não precisa de internet depois de instalado, e os seus dados não saem da sua máquina.

> Usa Mac? Veja o arquivo **README MacOS.md**.

### 1. O que você precisa

- **Windows 10 ou 11**.
- **Python 3.12, 3.13 ou 3.14** (testado com o 3.14). O 3.11 não serve: as versões fixadas das bibliotecas não existem para ele. Só é necessário instalar uma vez.
- **Internet apenas na primeira execução**, para baixar as bibliotecas (cerca de 300 MB).

**Instalar o Python (se ainda não tiver):**

1. Acesse [python.org/downloads](https://www.python.org/downloads/) e baixe a versão mais recente para Windows.
2. Abra o instalador e **marque a caixa "Add python.exe to PATH"** na primeira tela. Esse passo é importante.
3. Clique em **Install Now** e aguarde terminar.

Para conferir, abra o menu Iniciar, digite `cmd`, abra o Prompt de Comando e digite `python --version`. Deve aparecer algo como `Python 3.14.x`.

### 2. Abrir o programa

1. Abra a pasta do programa (`DoE Studio`).
2. Dê **duplo clique em `Iniciar_DoE.bat`**.
   - Se aparecer o aviso azul **"O Windows protegeu o computador"**, clique em **Mais informações → Executar assim mesmo**.
3. Uma janela preta vai abrir:
   - **Na primeira vez**, ela instala tudo sozinha (aparece "Preparando o ambiente do DoE Studio..."). Isso leva alguns minutos.
   - **Nas próximas vezes**, abre em poucos segundos.
4. O navegador abre sozinho no endereço **http://localhost:8501**. Se não abrir, copie esse endereço no navegador (o endereço exato aparece na janela preta, na linha `Local URL`).

> **Não feche a janela preta enquanto estiver usando o programa.** Ela é o "motor" do DoE Studio.

**Fechar o programa:**

1. Salve seu trabalho (veja a seção 5).
2. Feche a aba do navegador.
3. Feche a janela preta (ou pressione `Ctrl + C` dentro dela).

**Jeito manual (alternativo).** Abra o PowerShell na pasta do programa e rode:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

As duas primeiras linhas só são necessárias na primeira vez. `requirements.txt` fixa as versões das bibliotecas e `constraints.txt` fixa as das dependências indiretas, as mesmas usadas nos testes.

### 3. Visão geral da tela

- **Barra lateral (esquerda):**
  - **🌐 Idioma / Language**: troca entre português e inglês a qualquer momento, sem perder os dados.
  - **Exemplos prontos**: processo (Box-Behnken + catalisador), mistura (elongação de fios) e mistura + processo. São ótimos para aprender.
  - **🎨 Aparência dos gráficos**: cores, paletas, fontes e eixos de todos os gráficos.
  - **Salvar dados (Excel)**.
- **Abas principais:** **1. Planejamento → 2. Dados → 3. Análise → 4. Otimização**, mais a aba **📖 Guia**, que é o manual completo dentro do programa.
- **Botões "ℹ️ O que significa?"** aparecem ao lado de cada resultado e explicam como interpretá-lo.

> **Dica para começar:** clique em **"Exemplo: processo"** na barra lateral e percorra as abas 2, 3 e 4 para ver tudo funcionando com dados reais.

### 4. Passo a passo de um experimento

**Passo 1: Planejamento (aba "1. Planejamento")**

1. Escolha o **Tipo de experimento**:
   - **Processo**: fatores independentes (temperatura, tempo, pH...).
   - **Mistura**: componentes que somam um total fixo (ex.: 100% de uma formulação). Também dá para incluir **fatores de processo** junto (mistura + processo).
2. Preencha a tabela de **Fatores**:
   - **Numérico**: digite o nome, a unidade, o **Mínimo (-1)** e o **Máximo (+1)**.
   - **Categórico**: digite os níveis separados por ponto e vírgula (ex.: `A; B; C`).
   - Use os botões **Adicionar fator** / **Remover último fator** abaixo da tabela.
3. Escolha o **Tipo de planejamento**:

   | Objetivo | Planejamento sugerido |
   |---|---|
   | Triagem (muitos fatores, descobrir quais importam) | Plackett-Burman ou Fatorial fracionado |
   | Efeitos e interações | Fatorial completo 2 níveis |
   | Otimização / curvatura (superfície de resposta) | Box-Behnken ou Composto central (CCD) |
   | Região com restrições ou número fixo de corridas | D-ótimo |
   | Misturas | Simplex-lattice, Simplex-centroide ou D-ótimo / vértices extremos |

   Na dúvida, clique em **"Qual planejamento escolher?"**.
4. Ajuste as **Opções**: pontos centrais, réplicas, blocos, nomes das respostas (separados por vírgula) e aleatorização.
5. (Opcional) Abra **"📐 Avaliação do planejamento"** para ver, antes de rodar os experimentos, o **poder** de detectar cada efeito, o **VIF** e a precisão das previsões.
6. Clique em **"Usar este planejamento"**.
7. Clique em **"Baixar planilha para o laboratório (Excel)"** para levar a lista de corridas para a bancada. **Execute as corridas na "Ordem Execução"** (ordem aleatorizada).

**Passo 2: Dados (aba "2. Dados")**

1. Digite os resultados nas colunas de resposta, ou **cole direto do Excel** (`Ctrl + V`).
2. Também é possível **importar uma planilha** (a que foi baixada no passo 1, ou qualquer Excel/CSV com fatores e respostas em colunas).
3. Corridas com resposta vazia são ignoradas na análise.
4. Ferramentas extras:
   - **Adicionar coluna de resposta**.
   - **Aumentar o planejamento**: adiciona corridas a um experimento já feito (pontos axiais, fold-over, pontos centrais, réplicas ou D-ótimo), por exemplo para transformar um fatorial em CCD.
   - **Avaliar o planejamento atual**.

**Passo 3: Análise (aba "3. Análise")**

1. Escolha a **Resposta**, o **Modelo** (o programa sugere um), a **Transformação** (se necessário) e o **α** (padrão 0,05).
2. Marque **"Remover termos não significativos automaticamente"** para simplificar o modelo mantendo a hierarquia. Também dá para escolher os termos manualmente.
3. Leia a **Interpretação automática** no topo. Ela resume em texto se o modelo é significativo, quais fatores importam e em que direção, falta de ajuste, R², normalidade dos resíduos e outliers.
4. Explore as sub-abas:

   | Sub-aba | O que mostra |
   |---|---|
   | ANOVA e coeficientes | Significância do modelo e de cada termo (p-valor < α = significativo), R², R² ajustado, R² previsto |
   | Equações | Equação em unidades codificadas e reais, pronta para copiar |
   | Pareto / Meio-normal | Quais efeitos são grandes de verdade |
   | Efeitos principais / Interações | Como cada fator muda a resposta |
   | Superfície / Contorno | Mapa da resposta em 3D e em curvas de nível (ternário para misturas) |
   | Perturbação / Traço de Cox | Sensibilidade da resposta a cada fator ou componente |
   | Resíduos | Diagnóstico do modelo: normalidade, variância constante, outliers, distância de Cook |
   | Box-Cox | Indica se vale transformar a resposta (ln, raiz, inversa...) |
   | Previsão | Valor previsto, com intervalos de confiança e de predição, para qualquer combinação |

5. Clique em **"Baixar relatório desta resposta (Excel)"** para salvar ANOVA, coeficientes, equações, resíduos e a interpretação.

**Passo 4: Otimização (aba "4. Otimização")**

1. Para cada resposta, defina o **Objetivo** (Maximizar, Minimizar, Alvo, Dentro da faixa ou Nenhum), os **limites**, o **peso** e a **importância**.
2. Ajuste a **Região de busca**. Para fixar um fator, coloque o mesmo valor em mínimo e máximo.
3. Clique em **"Otimizar"**.
4. Veja as **Soluções encontradas**, ordenadas pela desejabilidade global **D** (0 = inaceitável, 1 = ideal), e os gráficos de desejabilidade com o ponto ótimo marcado.
5. Baixe os resultados em Excel. **Confirme o ótimo no laboratório** com algumas corridas de verificação.

### 5. Salvar e continuar depois

- **Projeto nativo (`.doestudio`)**: na barra lateral, use **Novo / Abrir / Salvar / Salvar como…**. Esse arquivo guarda o estado completo (planejamento, dados — inclusive respostas ainda vazias —, modelos, diagnósticos e otimização). Depois de editar a tabela de dados, use **Salvar** de novo para baixar um arquivo atualizado (substitua o `.doestudio` antigo). Aba **ℹ️ Sobre** documenta métodos e referências; detalhe interno em `docs/SCIENTIFIC_AUDIT.md`.
- **Excel**: os dados também podem ser salvos com **"Salvar dados (Excel)"** (só a planilha, para a bancada). Se fechar sem salvar `.doestudio` nem Excel, o que estava só na memória do navegador se perde.
- Para continuar com Excel: abra o programa e, na aba **2. Dados**, importe o arquivo. Com `.doestudio`, use **Abrir projeto** na barra lateral, `Iniciar_DoE.bat caminho\arquivo.doestudio`, ou **duplo clique** no arquivo (veja abaixo).
- **Duplo clique em `.doestudio` (Windows):** execute **uma vez** `Associar_Extensao_Doestudio.bat` (sem admin). Depois, o duplo clique abre o DoE Studio com o projeto. Para desfazer: `Desassociar_Extensao_Doestudio.bat`. Se mover a pasta do DoE Studio, associe de novo.
  - Se o arquivo **não abrir** ou abrir no **Chrome**: o Windows tinha ficado com o Chrome como “Abrir com”. Rode de novo o `Associar_…`, depois botão direito no `.doestudio` → **Abrir com** → **Escolher outro aplicativo** → marque **Sempre** → **Procurar…** → selecione `Abrir_Doestudio.bat` nesta pasta. Deve aparecer uma janela preta “DoE Studio - …” e o navegador em seguida. Log: `%TEMP%\doe_studio_open.log`.

### 6. Personalizar os gráficos

- **Clique direto no gráfico** para editar o título, os títulos dos eixos, a legenda e as anotações na hora. Essas edições valem para a imagem baixada pelo ícone 📷, mas somem quando o gráfico é redesenhado.
- **Botão "✏️ Editar gráfico"** abaixo de cada gráfico (as mudanças ficam salvas na sessão):
  - textos e títulos dos eixos;
  - cor individual de **cada barra** ou de cada série;
  - linhas de referência, paleta de contorno do gráfico e altura;
  - "Restaurar este gráfico" volta ao padrão.
- **"🎨 Aparência dos gráficos"** na barra lateral vale para **todos** os gráficos:
  - paletas de contorno/superfície (com opção de inverter);
  - cores de significativo / não significativo;
  - fonte, tamanho, cor e negrito dos títulos e dos eixos;
  - cor e espessura dos eixos, grade, tema e fundo;
  - formato (png, svg, jpeg, webp) e resolução da imagem exportada.
- **Para baixar um gráfico em alta resolução**, passe o mouse sobre ele e clique no ícone 📷.

### 7. Problemas comuns

| Problema | Solução |
|---|---|
| A janela preta abre e fecha, ou aparece "python não é reconhecido" | O Python não está instalado ou não foi adicionado ao PATH. Reinstale marcando **"Add python.exe to PATH"** |
| "O Windows protegeu o computador" | Clique em **Mais informações → Executar assim mesmo** |
| O navegador não abriu | Digite **http://localhost:8501** no navegador (ou o endereço `Local URL` mostrado na janela preta) |
| Aparece outra porta (8502, 8503...) | Já existe outra cópia do programa aberta. Use o endereço mostrado ou feche a outra janela preta |
| Copiei a pasta para outro computador e não abre | O lançador testa se o ambiente `.venv` realmente funciona e o recria sozinho quando ele veio de outro computador, está incompleto ou corrompido. Se ainda assim falhar, apague a pasta **`.venv`** e rode `Iniciar_DoE.bat` de novo |
| A instalação falhou na primeira vez | Verifique a internet (e o proxy da empresa), apague a pasta `.venv` e tente de novo |
| Quero saber o estado do ambiente sem abrir o programa | No Prompt de Comando, na pasta do programa: `set DOE_CHECK_ONLY=1` e depois `Iniciar_DoE.bat`. Responde `ENV_OK`, `ENV_MISSING` (não instalado), `ENV_INCOMPLETE` (faltam bibliotecas ou versões diferentes) ou `ENV_BROKEN` (Python do ambiente não executa) |
| Um resultado não faz sentido | Leia o "ℹ️ O que significa?" do resultado e a aba **📖 Guia**. Confira também os gráficos de **Resíduos** |

### 8. Para usuários avançados

**Estrutura da pasta:**

```text
app.py                         Interface (Streamlit)
Iniciar_DoE.bat                Abrir o programa (Windows)
Iniciar_DoE.command            Abrir o programa (macOS)
Abrir_Doestudio.bat / .ps1     Abrir um .doestudio (duplo clique no Windows)
Abrir_Doestudio.command        Abrir um .doestudio (macOS)
Associar_Extensao_Doestudio.*  Registrar o duplo clique em .doestudio
Desassociar_Extensao_Doestudio.bat  Remover a associação (Windows)
requirements.txt               Bibliotecas de execução (versões fixadas)
constraints.txt                Versões das dependências indiretas
requirements-dev.txt           Extras só para testes (statsmodels)
Gerar_Pacote.bat               Cria o zip em dist/ (seção 9)
tools/check_env.py             Verificação do ambiente
tools/associate_doestudio.py   Associação .doestudio no registro (Windows)
tools/gerar_pacote.py          Montagem do zip (só na pasta de desenvolvimento)
docs/SCIENTIFIC_AUDIT.md       Auditoria científica interna
dist/                          Pacotes gerados
doe/                           Núcleo de cálculo
  version.py                   Versão do app e do esquema .doestudio
  about.py                     Texto da aba Sobre / referências
  project.py                   Salvar / abrir arquivos .doestudio
  designs.py, mixture.py, …    Planejamentos, análise, gráficos, etc.
tests/                         Testes automáticos (inclui test_about, test_project)
```

**Rodar os testes:**

- `test_core.py` compara os resultados com exemplos resolvidos de Montgomery (*Design and Analysis of Experiments*) e Cornell (*Experiments with Mixtures*).
- `test_crosscheck.py` refaz os cálculos de forma independente no **statsmodels** e compara número a número: ANOVA, coeficientes, falta de ajuste, R², PRESS, resíduos, Cook, intervalos, blocos, misturas, VIF e Box-Cox, além do poder, que é conferido por simulação.

- `test_audit.py` cobre a auditoria científica: busca com objetivo "Dentro da faixa", fatores categóricos, retransformação (mediana × média, com simulação lognormal), poder de termos quadráticos e testes conjuntos, e casos degenerados (resposta constante, ajuste exato, colinearidade, dados ausentes, heterocedasticidade).
- `test_integration.py` faz o fluxo completo (planejamento → Excel → reimportação com resposta ausente → ajuste → statsmodels → otimização → exportação → reabertura) para fatorial, superfície de resposta e mistura.
- `test_about.py` confere a aba **Sobre** (inventário alinhado ao código, DOIs só da allowlist verificada, statsmodels só como dependência de teste, existência de `docs/SCIENTIFIC_AUDIT.md`).
- `test_project.py` faz ida e volta do arquivo nativo `.doestudio` (planejamento vazio, matriz gerada, dados parciais, análise, transformação, Salvar como, arquivo corrompido e esquema futuro).
- `test_portability.py` executa o lançador com ambientes ausentes, incompletos e quebrados, testa o verificador `tools\check_env.py` e confere o pacote zip. Com `DOE_SLOW=1`, também instala o pacote do zero, remove e corrompe bibliotecas para conferir que o lançador repara o ambiente e abre o programa de verdade (cerca de 6 minutos e 150 MB de download).
- `run_all.py` roda todas as suítes e resume o resultado de cada teste: `ok` (aprovado), `FAIL` (reprovado), `SKIP` (não pôde rodar neste computador, com o motivo) e `N/A` (não se aplica a esta cópia). Os testes do pacote zip só rodam na pasta de desenvolvimento, porque o gerador do pacote não vai dentro do zip.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt   # só na primeira vez
.\.venv\Scripts\python.exe tests\run_all.py        # todas as suítes de uma vez
.\.venv\Scripts\python.exe tests\test_core.py
.\.venv\Scripts\python.exe tests\test_crosscheck.py
.\.venv\Scripts\python.exe tests\test_style.py
.\.venv\Scripts\python.exe tests\test_app.py
.\.venv\Scripts\python.exe tests\test_audit.py
.\.venv\Scripts\python.exe tests\test_integration.py
.\.venv\Scripts\python.exe tests\test_portability.py
```

Versões testadas: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 e openpyxl 3.1 (lista completa em `constraints.txt`). As mesmas versões têm pacotes prontos para Python 3.12 e 3.13, no Windows e no macOS.

**Instalação limpa (para reproduzir os resultados):** baixe ou gere o zip (seção 9), descompacte em uma pasta nova e rode `Iniciar_DoE.bat`. Ele cria `.venv`, instala exatamente as versões de `requirements.txt` e `constraints.txt` e confere o ambiente com `tools\check_env.py` antes de abrir. Para repetir esse teste automaticamente: `set DOE_SLOW=1` e depois `.\.venv\Scripts\python.exe tests\test_portability.py`.

### 9. Compartilhar com outras pessoas

1. Dê **duplo clique em `Gerar_Pacote.bat`**. Ele cria o arquivo `dist\DoE_Studio_AAAA-MM-DD.zip` (cerca de 150 KB) e abre a pasta `dist`.
2. Envie esse zip por e-mail, Teams, OneDrive ou pendrive.
3. Quem recebe:
   - descompacta o arquivo (no Windows, botão direito → **Extrair tudo**; no Mac, duplo clique);
   - abre a pasta **DoE Studio**;
   - segue o README do próprio sistema (`README Windows.md` ou `README MacOS.md`).

O que o pacote leva e o que fica de fora:

- **Leva** o programa (`app.py`, `doe/`), lançadores, scripts de duplo clique / associação `.doestudio`, os dois READMEs, `docs/SCIENTIFIC_AUDIT.md`, `requirements*.txt`, `constraints.txt` e os testes.
- **Não leva** o próprio gerador de pacotes (`Gerar_Pacote.bat` e `tools\gerar_pacote.py`): quem recebe só precisa do programa pronto. Para repassar, reenvie o mesmo zip.
- **Não leva** a pasta `.venv` (centenas de MB; só funciona na máquina onde foi criada). Na primeira execução, o programa instala tudo sozinho (Python 3.12+ e internet nessa primeira vez).
- **Não leva** dados de experimento: use seus arquivos `.doestudio` e/ou Excel.
- O lançador do Mac já vai com permissão de execução; em geral não é preciso o `chmod`.
- Depois de descompactar no Windows, quem quiser duplo clique em `.doestudio` deve rodar **uma vez** `Associar_Extensao_Doestudio.bat`.

**Ao atualizar o programa**, gere um pacote novo (o nome do arquivo leva a data) e reenvie. Quem recebe pode descompactar por cima da pasta antiga, substituindo os arquivos. Assim a instalação é mantida e o programa abre rápido.

---

<a id="en"></a>

## English

Software for **design and analysis of experiments (DoE)**: factorials, Plackett-Burman, Box-Behnken, central composite (CCD), D-optimal, mixtures (simplex and extreme vertices), mixture + process, blocking, ANOVA, equations, Pareto charts, response surfaces, residual diagnostics, Box-Cox and desirability optimization.

It runs on your computer and opens in your web browser (Edge, Chrome, Firefox). Once installed it needs no internet connection, and your data never leave your machine.

> On a Mac? See the **README MacOS.md** file.

### 1. What you need

- **Windows 10 or 11**.
- **Python 3.12, 3.13 or 3.14** (tested with 3.14). Python 3.11 does not work: the pinned library versions do not exist for it. You only install it once.
- **Internet on the first run only**, to download the libraries (about 300 MB).

**Install Python (if you don't have it yet):**

1. Go to [python.org/downloads](https://www.python.org/downloads/) and download the latest version for Windows.
2. Run the installer and **tick "Add python.exe to PATH"** on the first screen. This step is important.
3. Click **Install Now** and wait for it to finish.

To check, open the Start menu, type `cmd`, open the Command Prompt and type `python --version`. You should see something like `Python 3.14.x`.

### 2. Opening the program

1. Open the program folder (`DoE Studio`).
2. **Double-click `Iniciar_DoE.bat`**.
   - If the blue **"Windows protected your PC"** warning appears, click **More info → Run anyway**.
3. A black window opens:
   - **The first time**, it installs everything by itself (you will see "Setting up the DoE Studio environment..."). This takes a few minutes.
   - **After that**, it starts in a few seconds.
4. Your browser opens automatically at **http://localhost:8501**. If it doesn't, type that address into the browser (the exact address is shown in the black window, on the `Local URL` line).

> **Keep the black window open while you use the program.** It is the engine of DoE Studio.

**Closing the program:**

1. Save your work (see section 5).
2. Close the browser tab.
3. Close the black window (or press `Ctrl + C` inside it).

**Manual way (alternative).** Open PowerShell in the program folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

`requirements.txt` pins the library versions and `constraints.txt` pins the indirect dependencies, the same ones used in the tests. The first two lines are only needed the first time.

### 3. The screen at a glance

- **Sidebar (left):**
  - **🌐 Idioma / Language**: switch between Portuguese and English at any time, without losing data.
  - **Ready-made examples**: process (Box-Behnken + catalyst), mixture (yarn elongation) and mixture + process. They are a great way to learn.
  - **🎨 Chart appearance**: colors, palettes, fonts and axes for every chart.
  - **Save data (Excel)**.
- **Main tabs:** **1. Design → 2. Data → 3. Analysis → 4. Optimization**, plus the **📖 Guide** tab, the complete in-app manual.
- **"ℹ️ What does this mean?" buttons** sit next to every result and explain how to read it.

> **Tip to get started:** click **"Example: process"** in the sidebar and walk through tabs 2, 3 and 4 to see everything working with real data.

### 4. Running an experiment, step by step

**Step 1: Design (tab "1. Design")**

1. Choose the **Experiment type**:
   - **Process**: independent factors (temperature, time, pH...).
   - **Mixture**: components that add up to a fixed total (e.g. 100% of a formulation). You can also add **process factors** (mixture + process).
2. Fill in the **Factors** table:
   - **Numeric**: type the name, unit, **Minimum (-1)** and **Maximum (+1)**.
   - **Categorical**: type the levels separated by semicolons (e.g. `A; B; C`).
   - Use the **Add factor** / **Remove last factor** buttons below the table.
3. Choose the **Design type**:

   | Goal | Suggested design |
   |---|---|
   | Screening (many factors, find which ones matter) | Plackett-Burman or Fractional factorial |
   | Effects and interactions | Two-level full factorial |
   | Optimization / curvature (response surface) | Box-Behnken or Central composite (CCD) |
   | Constrained region or a fixed number of runs | D-optimal |
   | Mixtures | Simplex-lattice, Simplex-centroid or D-optimal / extreme vertices |

   If in doubt, click **"Which design should I choose?"**.
4. Set the **Options**: center points, replicates, blocks, response names (comma-separated) and randomization.
5. (Optional) Open **"📐 Design evaluation"** to see, before running anything, the **power** to detect each effect, the **VIF** and the prediction precision.
6. Click **"Use this design"**.
7. Click **"Download lab spreadsheet (Excel)"** to take the run list to the bench. **Perform the runs in "Run Order"** (randomized order).

**Step 2: Data (tab "2. Data")**

1. Type the results into the response columns, or **paste straight from Excel** (`Ctrl + V`).
2. You can also **import a spreadsheet** (the one downloaded in step 1, or any Excel/CSV file with factors and responses in columns).
3. Runs with an empty response are skipped in the analysis.
4. Extra tools:
   - **Add a response column**.
   - **Augment the design**: add runs to an experiment you have already done (axial points, fold-over, center points, replicates or D-optimal), e.g. to turn a factorial into a CCD.
   - **Evaluate the current design**.

**Step 3: Analysis (tab "3. Analysis")**

1. Choose the **Response**, the **Model** (one is suggested), the **Transform** (if needed) and **α** (default 0.05).
2. Tick **"Remove non-significant terms automatically"** to simplify the model while keeping hierarchy. You can also pick the terms by hand.
3. Read the **Automatic interpretation** at the top. It sums up in plain text whether the model is significant, which factors matter and in which direction, lack of fit, R², residual normality and outliers.
4. Explore the sub-tabs:

   | Sub-tab | What it shows |
   |---|---|
   | ANOVA & coefficients | Significance of the model and of each term (p-value < α = significant), R², adjusted R², predicted R² |
   | Equations | Equation in coded and actual units, ready to copy |
   | Pareto / Half-normal | Which effects are really large |
   | Main effects / Interactions | How each factor changes the response |
   | Surface / Contour | Response map in 3D and as contour lines (ternary for mixtures) |
   | Perturbation / Cox trace | Sensitivity of the response to each factor or component |
   | Residuals | Model diagnostics: normality, constant variance, outliers, Cook's distance |
   | Box-Cox | Tells you whether to transform the response (ln, square root, inverse...) |
   | Prediction | Predicted value, with confidence and prediction intervals, for any setting |

5. Click **"Download report for this response (Excel)"** to save the ANOVA, coefficients, equations, residuals and interpretation.

**Step 4: Optimization (tab "4. Optimization")**

1. For each response, set the **Goal** (Maximize, Minimize, Target, In range or None), the **limits**, the **weight** and the **importance**.
2. Adjust the **Search region**. To hold a factor fixed, type the same value as minimum and maximum.
3. Click **"Optimize"**.
4. Look at the **Solutions found**, ranked by overall desirability **D** (0 = unacceptable, 1 = ideal), and at the desirability plots with the optimum marked.
5. Download the results to Excel. **Confirm the optimum in the lab** with a few verification runs.

### 5. Saving and resuming later

- **Native project (`.doestudio`)**: in the sidebar, use **New / Open / Save / Save as…**. That file stores the full state (design, data — including empty responses —, models, diagnostics and optimization). After editing the data table, click **Save** again and replace the old `.doestudio`. The **ℹ️ About** tab documents methods and references; details are in `docs/SCIENTIFIC_AUDIT.md`.
- **Double-click `.doestudio` (Windows):** run **once** `Associar_Extensao_Doestudio.bat` (no admin). Undo with `Desassociar_Extensao_Doestudio.bat`. If you move the DoE Studio folder, associate again. If the file opens in **Chrome** instead: right-click → **Open with** → **Choose another app** → always use → browse to `Abrir_Doestudio.bat`. Log: `%TEMP%\doe_studio_open.log`.
- **Excel**: **"Save data (Excel)"** (lab spreadsheet only). Closing without saving a `.doestudio` or Excel loses what lived only in the browser.
- To resume with Excel, import in the **2. Data** tab. With `.doestudio`, double-click (after association) or use **Open project**.

### 6. Customizing charts

- **Click directly on a chart** to edit the title, axis titles, legend and annotations in place. These edits apply to the image downloaded with the 📷 icon, but they disappear when the chart is redrawn.
- **"✏️ Edit chart" button** below every chart (changes are kept for the session):
  - texts and axis titles;
  - an individual color for **each bar** or each series;
  - reference lines, that chart's contour palette and its height;
  - "Reset this chart" restores the defaults.
- **"🎨 Chart appearance"** in the sidebar applies to **all** charts:
  - contour/surface palettes (with a reverse option);
  - significant / non-significant colors;
  - font, size, color and bold for titles and axes;
  - axis color and width, grid, theme and background;
  - format (png, svg, jpeg, webp) and resolution of exported images.
- **To download a high-resolution chart**, hover over it and click the 📷 icon.

### 7. Troubleshooting

| Problem | Solution |
|---|---|
| The black window opens and closes, or says "python is not recognized" | Python is not installed or not on the PATH. Reinstall it, ticking **"Add python.exe to PATH"** |
| "Windows protected your PC" | Click **More info → Run anyway** |
| The browser did not open | Type **http://localhost:8501** in the browser (or the `Local URL` shown in the black window) |
| A different port shows up (8502, 8503...) | Another copy of the program is already running. Use the address shown, or close the other black window |
| I copied the folder to another computer and it won't start | The launcher checks that the `.venv` environment really works and rebuilds it by itself when it came from another computer, is incomplete or corrupted. If it still fails, delete the **`.venv`** folder and run `Iniciar_DoE.bat` again |
| Installation failed on the first run | Check the internet connection (and company proxy), delete the `.venv` folder and try again |
| I want to know the environment state without opening the program | In the Command Prompt, in the program folder: `set DOE_CHECK_ONLY=1` then `Iniciar_DoE.bat`. It answers `ENV_OK`, `ENV_MISSING` (not installed), `ENV_INCOMPLETE` (missing libraries or other versions) or `ENV_BROKEN` (the environment's Python does not run) |
| A result doesn't make sense | Read the result's "ℹ️ What does this mean?" and the **📖 Guide** tab. Also check the **Residuals** plots |

### 8. For advanced users

**Folder layout:**

```text
app.py                         User interface (Streamlit)
Iniciar_DoE.bat / .command     Start the program (Windows / macOS)
Abrir_Doestudio.bat / .ps1     Open a .doestudio file (Windows double-click)
Abrir_Doestudio.command        Open a .doestudio file (macOS)
Associar_Extensao_Doestudio.*  Register .doestudio double-click
Desassociar_Extensao_Doestudio.bat  Remove the association (Windows)
requirements.txt / constraints.txt / requirements-dev.txt
Gerar_Pacote.bat               Build the zip under dist/ (section 9)
tools/check_env.py             Environment check
tools/associate_doestudio.py   Windows .doestudio registry helper
docs/SCIENTIFIC_AUDIT.md       Internal scientific audit
dist/                          Built packages
doe/                           Core (version, about, project, designs, analysis, …)
tests/                         Automated tests (includes test_about, test_project)
```

**Run the tests:**

- `test_core.py` compares the results with worked examples from Montgomery (*Design and Analysis of Experiments*) and Cornell (*Experiments with Mixtures*).
- `test_crosscheck.py` redoes the calculations independently in **statsmodels** and compares them number by number: ANOVA, coefficients, lack of fit, R², PRESS, residuals, Cook's distance, intervals, blocks, mixtures, VIF and Box-Cox, plus power, which is checked by simulation.

- `test_audit.py` covers the scientific audit: "In range" goal search, categorical factors, back-transformation (median vs mean, with a lognormal simulation), power of quadratic terms and joint tests, and degenerate cases (constant response, exact fit, collinearity, missing data, heteroscedasticity).
- `test_integration.py` runs the whole flow (design → Excel → re-import with a missing response → fit → statsmodels → optimization → export → reopen) for factorial, response-surface and mixture experiments.
- `test_about.py` checks the **About** tab (inventory matches code, DOIs only from the verified allowlist, statsmodels only as a test dependency, `docs/SCIENTIFIC_AUDIT.md` present).
- `test_project.py` round-trips the native `.doestudio` file (empty planning, generated design, partial data, analysis, transform, Save as, corrupted file and future schema).
- `test_portability.py` runs the launcher with missing, incomplete and broken environments, tests the `tools\check_env.py` checker and checks the zip package. With `DOE_SLOW=1` it also installs the package from scratch, removes and corrupts libraries to check that the launcher repairs the environment, and really opens the program (about 6 minutes and a 150 MB download).
- `run_all.py` runs every suite and summarizes each test: `ok` (passed), `FAIL` (failed), `SKIP` (could not run on this computer, with the reason) and `N/A` (does not apply to this copy). The zip package tests only run in the development folder, because the package builder is not inside the zip.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt   # first time only
.\.venv\Scripts\python.exe tests\run_all.py        # every suite at once
.\.venv\Scripts\python.exe tests\test_core.py
.\.venv\Scripts\python.exe tests\test_crosscheck.py
.\.venv\Scripts\python.exe tests\test_style.py
.\.venv\Scripts\python.exe tests\test_app.py
.\.venv\Scripts\python.exe tests\test_audit.py
.\.venv\Scripts\python.exe tests\test_integration.py
.\.venv\Scripts\python.exe tests\test_portability.py
```

Tested versions: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 and openpyxl 3.1 (full list in `constraints.txt`). The same versions have ready-made packages for Python 3.12 and 3.13, on Windows and macOS.

**Clean install (to reproduce the results):** download or build the zip (section 9), unzip it into a new folder and run `Iniciar_DoE.bat`. It creates `.venv`, installs exactly the versions in `requirements.txt` and `constraints.txt`, and checks the environment with `tools\check_env.py` before opening. To repeat this test automatically: `set DOE_SLOW=1` then `.\.venv\Scripts\python.exe tests\test_portability.py`.

### 9. Sharing with other people

1. **Double-click `Gerar_Pacote.bat`**. It creates `dist\DoE_Studio_YYYY-MM-DD.zip` (about 150 KB) and opens the `dist` folder.
2. Send that zip by e-mail, Teams, OneDrive or USB drive.
3. The person who receives it:
   - unzips it (on Windows, right-click → **Extract All**; on a Mac, double-click);
   - opens the **DoE Studio** folder;
   - follows the README for their system (`README Windows.md` or `README MacOS.md`).

What the package includes and leaves out:

- **It includes** the program (`app.py`, `doe/`), launchers, `.doestudio` open/associate scripts, both READMEs, `docs/SCIENTIFIC_AUDIT.md`, requirements/constraints and the tests.
- **It leaves out** the package builder (`Gerar_Pacote.bat` and `tools\gerar_pacote.py`).
- **It leaves out** `.venv` (hundreds of MB; machine-specific). First run installs locally (Python 3.12+ and internet that first time).
- **It leaves out** experiment data: keep your `.doestudio` and/or Excel files.
- The Mac launcher is packed with execute permission.
- After unzipping on Windows, run **once** `Associar_Extensao_Doestudio.bat` if you want double-click on `.doestudio`.

**When you update the program**, build a new package (the file name includes the date) and send it again. Recipients can unzip it over the old folder, replacing the files. That keeps their installation, so the program still starts quickly.
