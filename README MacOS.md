# DoE Studio: macOS

[Português](#pt) | [English](#en)

<a id="pt"></a>

## Português

Programa para **planejamento e análise de experimentos (DoE)**: fatoriais, Plackett-Burman, Box-Behnken, composto central (CCD), D-ótimo, misturas (simplex e vértices extremos), mistura + processo, blocos, ANOVA, equações, gráficos de Pareto, superfícies de resposta, diagnóstico de resíduos, Box-Cox e otimização por desejabilidade.

Ele roda no seu Mac e abre no navegador (Safari, Chrome, Firefox). Não precisa de internet depois de instalado, e os seus dados não saem da sua máquina.

> Usa Windows? Veja o arquivo **README Windows.md**.

### 1. O que você precisa

- **macOS 11 (Big Sur) ou mais recente**, Intel ou Apple Silicon (M1/M2/M3/M4).
- **Python 3.12, 3.13 ou 3.14** (testado com o 3.14). O 3.11 não serve: as versões fixadas das bibliotecas não existem para ele. Só é necessário instalar uma vez.
- **Internet apenas na primeira execução**, para baixar as bibliotecas (cerca de 300 MB).

**Instalar o Python (se ainda não tiver).** O Python que vem com o macOS (3.9) é antigo demais. Instale um mais recente:

1. Acesse [python.org/downloads/macos](https://www.python.org/downloads/macos/) e baixe o **macOS 64-bit universal2 installer** da versão mais recente.
2. Abra o arquivo `.pkg` e siga o instalador (Continuar → Concordar → Instalar).

Para conferir, abra o **Terminal** (Spotlight `⌘ + Espaço` → digite "Terminal") e digite `python3 --version`. Deve aparecer `Python 3.12` ou mais recente.

### 2. Abrir o programa

**Só na primeira vez, e só se precisar**, libere o lançador. Se você recebeu o zip gerado pelo `Gerar_Pacote`, normalmente o lançador já vem liberado e você pode pular para o próximo bloco. Faça este passo se o duplo clique der erro de "permissões de acesso":

1. Abra o **Terminal**.
2. Digite `chmod +x ` (com um espaço no final), **arraste o arquivo `Iniciar_DoE.command`** da pasta do programa para dentro do Terminal e tecle **Enter**. Isso dá permissão de execução ao arquivo, que pode se perder quando a pasta é copiada do Windows, de um pendrive ou recompactada por outro programa.

Depois disso, para abrir o programa:

1. No Finder, abra a pasta do programa (`DoE Studio`).
2. Dê **duplo clique em `Iniciar_DoE.command`**.
   - Se o macOS disser que o arquivo é de um **"desenvolvedor não identificado"**, clique nele com o **botão direito → Abrir → Abrir**. Isso só é necessário uma vez. Em versões mais novas do macOS, vá em **Ajustes do Sistema → Privacidade e Segurança** e clique em **"Abrir Mesmo Assim"**.
3. Uma janela do Terminal vai abrir:
   - **Na primeira vez**, ela instala tudo sozinha (aparece "Preparando o ambiente do DoE Studio..."). Isso leva alguns minutos.
   - **Nas próximas vezes**, abre em poucos segundos.
4. O navegador abre sozinho no endereço **http://localhost:8501**. Se não abrir, copie esse endereço no navegador (o endereço exato aparece no Terminal, na linha `Local URL`).

> **Não feche a janela do Terminal enquanto estiver usando o programa.** Ela é o "motor" do DoE Studio.

O ambiente do Mac fica na pasta `.venv-mac`, separada da `.venv` do Windows. Assim a mesma pasta pode ser usada nos dois sistemas (por exemplo, pelo OneDrive).

**Fechar o programa:**

1. Salve seu trabalho (veja a seção 5).
2. Feche a aba do navegador.
3. Na janela do Terminal, pressione `Ctrl + C` e depois feche a janela (`⌘ + W`).

**Jeito manual (alternativo).** No Terminal, entre na pasta do programa (`cd `, arraste a pasta e tecle Enter) e rode:

```bash
python3 -m venv .venv-mac
.venv-mac/bin/python -m pip install -r requirements.txt -c constraints.txt
.venv-mac/bin/python -m streamlit run app.py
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

1. Digite os resultados nas colunas de resposta, ou **cole direto do Excel ou do Numbers** (`⌘ + V`).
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

- **Projeto nativo (`.doestudio`)**: na barra lateral, use **Novo / Abrir / Salvar / Salvar como…**. Guarda o estado completo (planejamento, dados — inclusive respostas vazias —, modelos e otimização). Depois de editar a tabela, **Salvar** de novo e substitua o arquivo antigo. Aba **ℹ️ Sobre**; detalhe em `docs/SCIENTIFIC_AUDIT.md`.
- **Excel**: **"Salvar dados (Excel)"** (planilha de bancada; pasta **Downloads**). Sem `.doestudio` nem Excel salvos, a sessão no navegador se perde.
- Para continuar com Excel: aba **2. Dados** → importar. Com `.doestudio`: **Abrir projeto**, `./Iniciar_DoE.command /caminho/arquivo.doestudio`, ou duplo clique (abaixo).
- **Duplo clique em `.doestudio` (macOS):** execute uma vez `./Associar_Extensao_Doestudio.command` (cria `DoE Studio Project.app`). No Finder: botão direito → **Obter Informações** → **Abrir com** → **DoE Studio Project** → **Alterar tudo…**. Alternativa: `./Abrir_Doestudio.command arquivo.doestudio`.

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
- **Fontes no Mac:** algumas fontes da lista (Segoe UI, Calibri, Cambria, Consolas) são do Windows e só funcionam se o Microsoft Office estiver instalado. Sem elas, o navegador usa uma fonte parecida. Prefira Arial, Helvetica, Times New Roman, Georgia, Verdana ou Courier New.

### 7. Problemas comuns

| Problema | Solução |
|---|---|
| "não foi possível executar... permissões de acesso apropriadas" | Falta o passo `chmod +x` da seção 2 |
| "desenvolvedor não identificado" ou "não pode ser aberto" | Botão direito no arquivo → **Abrir**, ou **Ajustes do Sistema → Privacidade e Segurança → Abrir Mesmo Assim** |
| "Python 3.12 ou mais recente não encontrado" | Instale o Python pelo [python.org](https://www.python.org/downloads/macos/) (seção 1) e abra o lançador de novo |
| Pede para instalar as "ferramentas de linha de comando do desenvolvedor" | Pode cancelar e instalar o Python pelo python.org (seção 1). Se preferir, aceite a instalação |
| O navegador não abriu | Digite **http://localhost:8501** no navegador (ou o endereço `Local URL` mostrado no Terminal) |
| Aparece outra porta (8502, 8503...) | Já existe outra cópia do programa aberta. Use o endereço mostrado ou feche a outra janela do Terminal |
| Copiei a pasta para outro Mac e não abre | O lançador testa se o ambiente `.venv-mac` realmente funciona (inclusive links quebrados) e o recria sozinho quando ele veio de outro Mac, está incompleto ou corrompido. Se ainda assim falhar, apague a pasta **`.venv-mac`** (ela fica oculta: no Finder, `⌘ + Shift + .` mostra os arquivos ocultos) e abra o lançador de novo |
| Quero saber o estado do ambiente sem abrir o programa | No Terminal, na pasta do programa: `DOE_CHECK_ONLY=1 ./Iniciar_DoE.command`. Responde `ENV_OK`, `ENV_MISSING`, `ENV_INCOMPLETE` ou `ENV_BROKEN` |
| A instalação falhou na primeira vez | Verifique a internet (e o proxy da empresa) e abra o lançador de novo. A instalação incompleta é apagada automaticamente |
| O lançador dá erro estranho, como `bad interpreter` ou `$'\r': command not found` | O arquivo foi editado no Windows e ficou com quebras de linha do Windows. No Terminal, na pasta do programa, rode `sed -i '' $'s/\r$//' Iniciar_DoE.command` |
| Um resultado não faz sentido | Leia o "ℹ️ O que significa?" do resultado e a aba **📖 Guia**. Confira também os gráficos de **Resíduos** |

### 8. Para usuários avançados

**Estrutura da pasta:**

```text
app.py                         Interface (Streamlit)
Iniciar_DoE.command / .bat     Abrir o programa (macOS / Windows)
Abrir_Doestudio.command        Abrir um .doestudio
Associar_Extensao_Doestudio.command  Registrar duplo clique (cria DoE Studio Project.app)
Abrir_Doestudio.bat / .ps1     Equivalentes Windows
Associar_Extensao_Doestudio.bat / Desassociar_…  Associação Windows
requirements.txt / constraints.txt / requirements-dev.txt
Gerar_Pacote.bat / tools/gerar_pacote.py   Zip em dist/ (seção 9)
tools/check_env.py / associate_doestudio.py
docs/SCIENTIFIC_AUDIT.md       Auditoria científica interna
dist/                          Pacotes gerados
doe/                           Núcleo (version, about, project, designs, analysis, …)
tests/                         Testes (inclui test_about, test_project)
```

**Rodar os testes:**

- `test_core.py` compara os resultados com exemplos resolvidos de Montgomery (*Design and Analysis of Experiments*) e Cornell (*Experiments with Mixtures*).
- `test_crosscheck.py` refaz os cálculos de forma independente no **statsmodels** e compara número a número: ANOVA, coeficientes, falta de ajuste, R², PRESS, resíduos, Cook, intervalos, blocos, misturas, VIF e Box-Cox, além do poder, que é conferido por simulação.

- `test_audit.py` cobre a auditoria científica: busca com objetivo "Dentro da faixa", fatores categóricos, retransformação (mediana × média, com simulação lognormal), poder de termos quadráticos e testes conjuntos, e casos degenerados (resposta constante, ajuste exato, colinearidade, dados ausentes, heterocedasticidade).
- `test_integration.py` faz o fluxo completo (planejamento → Excel → reimportação com resposta ausente → ajuste → statsmodels → otimização → exportação → reabertura) para fatorial, superfície de resposta e mistura.
- `test_about.py` confere a aba **Sobre** (inventário alinhado ao código, DOIs só da allowlist verificada, `docs/SCIENTIFIC_AUDIT.md`).
- `test_project.py` faz ida e volta do arquivo nativo `.doestudio`.
- `test_portability.py` testa o verificador `tools/check_env.py`, confere o ambiente `.venv-mac`, o pacote zip e caminhos absolutos, e verifica a sintaxe do `Iniciar_DoE.command` com `bash -n`. A execução do lançador com ambientes quebrados, a instalação limpa e a abertura real do programa só são automatizadas no Windows; no Mac esses testes aparecem como `SKIP`.
- `run_all.py` roda todas as suítes e resume o resultado de cada teste: `ok` (aprovado), `FAIL` (reprovado), `SKIP` (não pôde rodar neste computador, com o motivo) e `N/A` (não se aplica a esta cópia). Os testes do pacote zip só rodam na pasta de desenvolvimento, porque o gerador do pacote não vai dentro do zip.

```bash
.venv-mac/bin/python -m pip install -r requirements-dev.txt -c constraints.txt   # só na primeira vez
.venv-mac/bin/python tests/run_all.py        # todas as suítes de uma vez
.venv-mac/bin/python tests/test_core.py
.venv-mac/bin/python tests/test_crosscheck.py
.venv-mac/bin/python tests/test_style.py
.venv-mac/bin/python tests/test_app.py
.venv-mac/bin/python tests/test_audit.py
.venv-mac/bin/python tests/test_integration.py
.venv-mac/bin/python tests/test_portability.py
```

Versões testadas: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 e openpyxl 3.1 (lista completa em `constraints.txt`). As mesmas versões têm pacotes prontos para Python 3.12, 3.13 e 3.14 no macOS (Intel e Apple Silicon).

**Instalação limpa (para reproduzir os resultados):** descompacte o zip (seção 9) em uma pasta nova e abra `Iniciar_DoE.command`. Ele cria `.venv-mac`, instala exatamente as versões de `requirements.txt` e `constraints.txt` e confere o ambiente com `tools/check_env.py` antes de abrir.

### 9. Compartilhar com outras pessoas

1. No Terminal, na pasta do programa, rode:

   ```bash
   .venv-mac/bin/python tools/gerar_pacote.py
   ```

   Isso cria o arquivo `dist/DoE_Studio_AAAA-MM-DD.zip` (cerca de 150 KB). Para abrir a pasta, rode `open dist`.
2. Envie esse zip por e-mail, Teams, OneDrive ou pendrive.
3. Quem recebe:
   - descompacta o arquivo (no Mac, duplo clique; no Windows, botão direito → **Extrair tudo**);
   - abre a pasta **DoE Studio**;
   - segue o README do próprio sistema (`README MacOS.md` ou `README Windows.md`).

O que o pacote leva e o que fica de fora:

- **Leva** o programa, lançadores, scripts `.doestudio`, os dois READMEs, `docs/SCIENTIFIC_AUDIT.md`, requirements/constraints e os testes.
- **Não leva** o gerador (`tools/gerar_pacote.py` e `Gerar_Pacote.bat`).
- **Não leva** `.venv-mac` (só funciona nesta máquina). Na primeira execução instala sozinho (Python 3.12+ e internet).
- **Não leva** dados de experimento: use `.doestudio` e/ou Excel.
- O lançador do Mac já vai com permissão de execução. No Mac, após descompactar, rode `./Associar_Extensao_Doestudio.command` se quiser duplo clique.

**Ao atualizar o programa**, gere um pacote novo (o nome do arquivo leva a data) e reenvie. Quem recebe pode descompactar por cima da pasta antiga, substituindo os arquivos. Assim a instalação é mantida e o programa abre rápido.

---

<a id="en"></a>

## English

Software for **design and analysis of experiments (DoE)**: factorials, Plackett-Burman, Box-Behnken, central composite (CCD), D-optimal, mixtures (simplex and extreme vertices), mixture + process, blocking, ANOVA, equations, Pareto charts, response surfaces, residual diagnostics, Box-Cox and desirability optimization.

It runs on your Mac and opens in your web browser (Safari, Chrome, Firefox). Once installed it needs no internet connection, and your data never leave your machine.

> On Windows? See the **README Windows.md** file.

### 1. What you need

- **macOS 11 (Big Sur) or newer**, Intel or Apple Silicon (M1/M2/M3/M4).
- **Python 3.12, 3.13 or 3.14** (tested with 3.14). Python 3.11 does not work: the pinned library versions do not exist for it. You only install it once.
- **Internet on the first run only**, to download the libraries (about 300 MB).

**Install Python (if you don't have it yet).** The Python that ships with macOS (3.9) is too old. Install a newer one:

1. Go to [python.org/downloads/macos](https://www.python.org/downloads/macos/) and download the **macOS 64-bit universal2 installer** of the latest version.
2. Open the `.pkg` file and follow the installer (Continue → Agree → Install).

To check, open **Terminal** (Spotlight `⌘ + Space` → type "Terminal") and type `python3 --version`. You should see `Python 3.12` or newer.

### 2. Opening the program

**First time only, and only if needed**, allow the launcher to run. If you received the zip built by `Gerar_Pacote`, the launcher is usually already allowed and you can skip to the next block. Do this step if double-clicking gives an "access privileges" error:

1. Open **Terminal**.
2. Type `chmod +x ` (with a trailing space), **drag the `Iniciar_DoE.command` file** from the program folder into the Terminal window and press **Enter**. This gives the file permission to run, which can be lost when the folder is copied from Windows or a USB drive, or re-zipped by another program.

From then on, to open the program:

1. In Finder, open the program folder (`DoE Studio`).
2. **Double-click `Iniciar_DoE.command`**.
   - If macOS says the file is from an **"unidentified developer"**, **right-click it → Open → Open**. This is only needed once. On newer macOS versions, go to **System Settings → Privacy & Security** and click **"Open Anyway"**.
3. A Terminal window opens:
   - **The first time**, it installs everything by itself (you will see "Setting up the DoE Studio environment..."). This takes a few minutes.
   - **After that**, it starts in a few seconds.
4. Your browser opens automatically at **http://localhost:8501**. If it doesn't, type that address into the browser (the exact address is shown in Terminal, on the `Local URL` line).

> **Keep the Terminal window open while you use the program.** It is the engine of DoE Studio.

The Mac environment lives in the `.venv-mac` folder, separate from the Windows `.venv`. That way the same folder can be used on both systems (e.g. through OneDrive).

**Closing the program:**

1. Save your work (see section 5).
2. Close the browser tab.
3. In the Terminal window, press `Ctrl + C`, then close the window (`⌘ + W`).

**Manual way (alternative).** In Terminal, go to the program folder (`cd `, drag the folder in and press Enter) and run:

```bash
python3 -m venv .venv-mac
.venv-mac/bin/python -m pip install -r requirements.txt -c constraints.txt
.venv-mac/bin/python -m streamlit run app.py
```

`requirements.txt` pins the library versions and `constraints.txt` pins the indirect dependencies, the same ones used in the tests.

The first two lines are only needed the first time.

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

1. Type the results into the response columns, or **paste straight from Excel or Numbers** (`⌘ + V`).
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

- **Native project (`.doestudio`)**: in the sidebar, use **New / Open / Save / Save as…**. Stores the full state (design, data — including empty responses —, models and optimization). After editing the table, **Save** again and replace the old file. **ℹ️ About** tab; details in `docs/SCIENTIFIC_AUDIT.md`.
- **Excel**: **"Save data (Excel)"** (lab spreadsheet; **Downloads**). Without a saved `.doestudio` or Excel, browser-only memory is lost.
- To resume with Excel: tab **2. Data** → import. With `.doestudio`: **Open project**, `./Iniciar_DoE.command /path/file.doestudio`, or double-click (below).
- **Double-click `.doestudio` (macOS):** run `./Associar_Extensao_Doestudio.command` once (creates `DoE Studio Project.app`). In Finder: right-click → **Get Info** → **Open with** → **DoE Studio Project** → **Change All…**. Alternative: `./Abrir_Doestudio.command file.doestudio`.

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
- **Fonts on the Mac:** some fonts in the list (Segoe UI, Calibri, Cambria, Consolas) are Windows fonts and only work if Microsoft Office is installed. Without them the browser uses a similar font. Prefer Arial, Helvetica, Times New Roman, Georgia, Verdana or Courier New.

### 7. Troubleshooting

| Problem | Solution |
|---|---|
| "could not be executed because you do not have appropriate access privileges" | You skipped the `chmod +x` step in section 2 |
| "unidentified developer" or "cannot be opened" | Right-click the file → **Open**, or **System Settings → Privacy & Security → Open Anyway** |
| "Python 3.12 or newer not found" | Install Python from [python.org](https://www.python.org/downloads/macos/) (section 1) and open the launcher again |
| Asks to install the "command line developer tools" | You can cancel and install Python from python.org (section 1), or accept the installation |
| The browser did not open | Type **http://localhost:8501** in the browser (or the `Local URL` shown in Terminal) |
| A different port shows up (8502, 8503...) | Another copy of the program is already running. Use the address shown, or close the other Terminal window |
| I copied the folder to another Mac and it won't start | The launcher checks that the `.venv-mac` environment really works (including broken links) and rebuilds it by itself when it came from another Mac, is incomplete or corrupted. If it still fails, delete the **`.venv-mac`** folder (it is hidden: in Finder, `⌘ + Shift + .` shows hidden files) and open the launcher again |
| I want to know the environment state without opening the program | In Terminal, in the program folder: `DOE_CHECK_ONLY=1 ./Iniciar_DoE.command`. It answers `ENV_OK`, `ENV_MISSING`, `ENV_INCOMPLETE` or `ENV_BROKEN` |
| Installation failed on the first run | Check the internet connection (and company proxy) and open the launcher again. The incomplete installation is deleted automatically |
| The launcher fails with an odd error such as `bad interpreter` or `$'\r': command not found` | The file was edited on Windows and got Windows line endings. In Terminal, in the program folder, run `sed -i '' $'s/\r$//' Iniciar_DoE.command` |
| A result doesn't make sense | Read the result's "ℹ️ What does this mean?" and the **📖 Guide** tab. Also check the **Residuals** plots |

### 8. For advanced users

**Folder layout:**

```text
app.py                         User interface (Streamlit)
Iniciar_DoE.command / .bat     Start the program (macOS / Windows)
Abrir_Doestudio.command        Open a .doestudio file
Associar_Extensao_Doestudio.command  Register double-click (creates DoE Studio Project.app)
Abrir_Doestudio.bat / .ps1     Windows equivalents
Associar_Extensao_Doestudio.bat / Desassociar_…  Windows association
requirements.txt / constraints.txt / requirements-dev.txt
Gerar_Pacote.bat / tools/gerar_pacote.py   Zip under dist/ (section 9)
tools/check_env.py / associate_doestudio.py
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
- `test_about.py` checks the **About** tab (inventory matches code, DOIs only from the verified allowlist, `docs/SCIENTIFIC_AUDIT.md`).
- `test_project.py` round-trips the native `.doestudio` file.
- `test_portability.py` tests the `tools/check_env.py` checker, checks the `.venv-mac` environment, the zip package and absolute paths, and checks the syntax of `Iniciar_DoE.command` with `bash -n`. Running the launcher with broken environments, the clean install and really opening the program are only automated on Windows; on a Mac those tests show up as `SKIP`.
- `run_all.py` runs every suite and summarizes each test: `ok` (passed), `FAIL` (failed), `SKIP` (could not run on this computer, with the reason) and `N/A` (does not apply to this copy). The zip package tests only run in the development folder, because the package builder is not inside the zip.

```bash
.venv-mac/bin/python -m pip install -r requirements-dev.txt -c constraints.txt   # first time only
.venv-mac/bin/python tests/run_all.py        # every suite at once
.venv-mac/bin/python tests/test_core.py
.venv-mac/bin/python tests/test_crosscheck.py
.venv-mac/bin/python tests/test_style.py
.venv-mac/bin/python tests/test_app.py
.venv-mac/bin/python tests/test_audit.py
.venv-mac/bin/python tests/test_integration.py
.venv-mac/bin/python tests/test_portability.py
```

Tested versions: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 and openpyxl 3.1 (full list in `constraints.txt`). The same versions have ready-made packages for Python 3.12, 3.13 and 3.14 on macOS (Intel and Apple Silicon).

**Clean install (to reproduce the results):** unzip the package (section 9) into a new folder and open `Iniciar_DoE.command`. It creates `.venv-mac`, installs exactly the versions in `requirements.txt` and `constraints.txt`, and checks the environment with `tools/check_env.py` before opening.

### 9. Sharing with other people

1. In Terminal, in the program folder, run:

   ```bash
   .venv-mac/bin/python tools/gerar_pacote.py
   ```

   This creates `dist/DoE_Studio_YYYY-MM-DD.zip` (about 150 KB). To open the folder, run `open dist`.
2. Send that zip by e-mail, Teams, OneDrive or USB drive.
3. The person who receives it:
   - unzips it (on a Mac, double-click; on Windows, right-click → **Extract All**);
   - opens the **DoE Studio** folder;
   - follows the README for their system (`README MacOS.md` or `README Windows.md`).

What the package includes and leaves out:

- **It includes** the program, launchers, `.doestudio` scripts, both READMEs, `docs/SCIENTIFIC_AUDIT.md`, requirements/constraints and the tests.
- **It leaves out** the package builder (`tools/gerar_pacote.py` and `Gerar_Pacote.bat`).
- **It leaves out** `.venv-mac` (machine-specific). First run installs locally (Python 3.12+ and internet).
- **It leaves out** experiment data: keep your `.doestudio` and/or Excel files.
- The Mac launcher is packed with execute permission. After unzipping, run `./Associar_Extensao_Doestudio.command` if you want double-click on `.doestudio`.

**When you update the program**, build a new package (the file name includes the date) and send it again. Recipients can unzip it over the old folder, replacing the files. That keeps their installation, so the program still starts quickly.
