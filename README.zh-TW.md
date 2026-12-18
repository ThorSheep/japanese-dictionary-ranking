# 日文字典查詢的混淆優先排序

[English](README.md) | **繁體中文**

本專案提供小論文的可重現材料，比較共用相同單次編輯候選集合的四種排序策略。第四種策略在精確匹配之後、字典二元常用標記之前，優先排列一次小假名「ゅ／ょ」互換的候選。

## 論文狀態

論文已包含作者確認的研究動機、集中整理的研究限制、重現說明及 AI 使用反思，包括 AI 初稿的不足與作者要求的修正。原始檔已加入 GitHub repository 連結，所附 PDF 已由作者重新編譯並同步。主要數值可依下列命令重現。

## 專案內容

```text
README.md
README.zh-TW.md
.gitignore
.gitattributes
verify_results.py
.agents/skills/jdict-reproduce/
  SKILL.md
  scripts/run.py
skill-demo/report.json
hw3-kana/
  experiment.py
  experiment_yu_yo.py
  validation_study.py
tests/
  test_method4.py
paper-en/
  main.tex
  main.pdf
  arxiv.sty
runs/validation-20261216-v1/
  dataset/
    protocol.json
    excluded_readings.csv
    targets.csv
    cases.csv
    dataset_manifest.json
  en/results/
    trials.csv
    candidates.jsonl
    summary.csv
    method_comparison.csv
    paired_bootstrap.csv
    audit.json
  main_results.csv
  main_comparison.csv
  example_cases.csv
```

本 repository 提供英文介面的程式、英文論文與既有結果，另附本繁體中文 README。日文讀音與文獻原文資訊保留。教學文件、中文程式／論文副本、歷史文件鏡像、封存、本機編輯器設定與編譯暫存均未納入。

## 執行環境

- Python 3.11 以上；可攜版本已在 Windows、Python 3.11.9 檢查。
- 實驗與檢查程式只使用 Python 標準函式庫。
- 首次取得固定版本字典需要網路；評分過程不呼叫外部服務或 AI API。
- 只有重新編譯論文需要 LaTeX，與實驗評分分開操作。

以下命令均在 repository 根目錄執行。若系統使用 `python3` 作為 Python 指令，請將 `python` 替換為 `python3`。

## 資料與固定設定

字典採用 [jmdict-simplified](https://github.com/scriptin/jmdict-simplified) 的英語釋義 JMdict 轉換資料，版本為 `3.6.2+20261201004531`。檢索目標是日文讀音，英語釋義不作為檢索目標。

若缺少字典壓縮檔，評分程式會自動下載至 `hw3-kana/data/jmdict.tgz`，並在解析前驗證 SHA-256。完整字典未納入 Git；離線操作時，請先將相同版本檔案放到該位置。固定下載連結：

[jmdict-eng-3.6.2+20261201004531.json.tgz](https://github.com/scriptin/jmdict-simplified/releases/download/3.6.2%2B20261201004531/jmdict-eng-3.6.2%2B20261201004531.json.tgz)

檔案必須符合以下 SHA-256：

```text
7cfd77275c340adce8bd71041a6f5d36a3f27c8b459f7a650c8f74b87ce0c5c1
```

字典包含 219,330 個詞條，正規化及合併後得到 209,051 個不同讀音。公開測試資料包含 1,020 個與既有目標紀錄不重複的讀音。各組依常用／非常用標記與長度 2–3、4–5、6–8 交叉形成六層平衡抽樣。

| 組別 | 目標數 | 錯誤查詢數 | 正確輸入控制 |
| --- | ---: | ---: | ---: |
| 一般錯誤 | 600 | 2,400 | 600 |
| 真正的ゅ／ょ混淆 | 120 | 120 | 120 |
| 誤導候選壓力測試 | 300 | 300 | 300 |
| 合計 | 1,020 | 2,820 | 1,020 |

一般組每個目標各產生一次刪除、插入、替換及相鄰交換；真正混淆組互換一個「ゅ／ょ」位置。壓力組查詢不在字典內，至少有一個非目標的混淆優先候選，指定目標則為另一個單次編輯候選。每個壓力查詢抽取一個目標，選樣不讀取方法排名。

| 設定 | 數值 |
| --- | --- |
| 目標抽樣種子 | 26121601 |
| 錯誤產生種子 | 26121602 |
| 壓力組抽樣種子 | 26121603 |
| Bootstrap 基礎種子 | 26121604 |
| Bootstrap 重抽次數 | 2,000 |
| 第四種規則版本 | exact_confusion_common_v1 |

Bootstrap 使用配對、六層分層且以目標為單位的重抽樣。一般組同一目標的四筆錯誤共同抽取。實際種子為基礎種子加上 `10 * arm_index + k`；general／positive／stress 的組別索引分別為 0／1／2，k 為 1 或 3。

## 重現全部驗證輸出

```powershell
python -B -X utf8 hw3-kana/validation_study.py evaluate --dataset runs/validation-20261216-v1/dataset --out runs/reproduced/en/results
```

輸出資料夾必須是新的或空的。再次執行時請指定新位置，並在下方比對命令使用同一位置。評分會核對凍結資料與程式的雜湊、目標排除條件、候選集合一致性，以及獨立計算的排名，輸出 CSV、JSON 與 JSONL，保留論文及 PDF 原樣。

將新輸出與既有結果比對：

```powershell
python -B -X utf8 verify_results.py runs/reproduced/en/results
```

預期最後顯示：

```text
PASS: all six recorded outputs, two compact tables and paper examples match.
```

此檢查逐位元組比對六份完整輸出，擷取兩份主要結果表，並將論文案例與逐筆資料核對。以上重現的是公開固定查詢的評分。若要重建最初的抽樣過程，還需要 `dataset/protocol.json` 所列的歷史排除來源；這些開發紀錄未納入精簡版本，但目標排除清單與固定查詢已提供。

重現既有數字時請保留凍結檔案原樣。`.gitattributes` 關閉換行正規化，以維持跨平台雜湊一致。自動格式化或修改三份凍結程式、測試資料的換行，會使驗證拒絕執行。若要修改規則或抽樣，請另外建立研究版本。

## Agent skill（HW3 加分項目）

專案包含 [jdict-reproduce](.agents/skills/jdict-reproduce/SKILL.md)，將實驗重現與結果核對包裝成 Agent 可呼叫的 skill。在 Codex 中開啟本 repository 根目錄後，可以輸入：

```text
使用 $jdict-reproduce 重跑已發表的實驗，核對論文表格與案例，並說明改善和退步。
```

若使用的 Agent 工具沒有自動找到專案內的 skill，可以直接指定讀取 `.agents/skills/jdict-reproduce/SKILL.md`。不透過 Agent 也可以執行相同流程：

```powershell
python -B -X utf8 .agents/skills/jdict-reproduce/scripts/run.py
```

流程依序執行方法行為測試、固定資料集的重新評分與既有結果比對，再將各階段紀錄、檔案校驗碼及 `report.json` 寫到 `verification-output/` 下的新資料夾。任一階段失敗會回傳非零結束碼。報告會區分工具執行與作者親自操作；流程不修改或編譯論文。首次執行需要前述固定版本的字典。這個 skill 包裝既有研究程式，沒有新增方法或變更研究結果。

[skill-demo/report.json](skill-demo/report.json) 是 2026 年 12 月 19 日（臺北時間）由 Agent 執行並通過的示範紀錄：五項方法行為測試、1,020 個目標及 3,840 筆查詢；六份輸出、兩份論文精簡表格及論文案例全部一致。這是 skill 輸出的歷史範例；要重新驗證，請執行上面的指令。

## 結果檔案位置

下表路徑均相對於 `runs/validation-20261216-v1/`。

| 檔案 | 用途 |
| --- | --- |
| `dataset/protocol.json` | 抽樣設定、歷史來源雜湊與種子 |
| `dataset/excluded_readings.csv` | 排除的目標讀音 |
| `dataset/targets.csv`、`dataset/cases.csv` | 公開目標與查詢 |
| `dataset/dataset_manifest.json` | 凍結資料、字典及程式雜湊 |
| `en/results/trials.csv` | 四種方法的逐筆目標排名 |
| `en/results/candidates.jsonl` | 每筆查詢、各方法的前十名候選 |
| `en/results/summary.csv` | 完整組別、條件及子集的命中率 |
| `en/results/method_comparison.csv` | 相對 exact_first 的配對命中增減與排名變化 |
| `en/results/paired_bootstrap.csv` | 配對效果區間 |
| `en/results/audit.json` | 執行時驗證結果 |
| `main_results.csv` | 四方法主表的十二列數據 |
| `main_comparison.csv` | 三組錯誤相對 exact_first 的比較 |
| `example_cases.csv` | 可檢查的論文案例 |

錯誤查詢中，第四種方法 M4 與基準 M2 的主要結果：

| 組別 | 基準 Top-1 | 第四種 Top-1 | 基準 Top-3 | 第四種 Top-3 |
| --- | ---: | ---: | ---: | ---: |
| 一般錯誤 | 56.96% | 56.92% | 71.17% | 71.17% |
| 真正混淆 | 32.50% | 69.17% | 53.33% | 100.00% |
| 誤導候選壓力測試 | 34.00% | 0.00% | 64.67% | 57.67% |

這些結果來自同一字典上的合成測試。壓力組因非目標優先候選排在指定目標之前，Top-1 依條件必然為零；各組樣本比例不代表自然輸入的錯誤頻率。在 1,020 筆正確輸入中，精確匹配優先的方法 Top-1 均為 100%；common_first 保留 710 筆，為 69.61%。

## 執行行為檢查

```powershell
python -B -X utf8 -m unittest discover -s tests
```

五項既有測試檢查混淆判定、精確匹配優先、常用標記的次序判定，以及候選集合一致性，無須下載字典。

## 編譯英文論文

論文使用 [George Kour 的 arXiv preprint 樣式](https://github.com/kourgeorge/arxiv-style)，樣式檔位於 `paper-en/arxiv.sty`。已安裝 Tectonic 時可執行：

```powershell
cd paper-en
tectonic --synctex --keep-logs main.tex
cd ..
```

目前使用 Windows 字型 Times New Roman、Arial 與 Yu Gothic。在其他系統編譯時，須安裝這些字型，或自行改用可用的對應字型。產生 PDF 與 Python 實驗分開操作。所附 PDF 已依更新後的原始檔編譯；修改論文後請重新編譯。

## 資料來源與 AI 協助

日文字典讀音來自 [Electronic Dictionary Research and Development Group](https://www.edrdg.org/wiki/JMdict-EDICT_Dictionary_Project.html) 維護的 JMdict，透過 scriptin 的 jmdict-simplified 轉換使用。授權資訊見[上游授權文件](https://github.com/scriptin/jmdict-simplified/blob/master/LICENSE.txt)。字典衍生讀音子集依 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 分享。轉換包含 NFKC 正規化、片假名轉平假名、重複讀音合併、分層抽樣與合成查詢建立；完整來源字典另依原版本及檢查碼下載。

Codex／ChatGPT 協助實作、測試建構、執行、分析及草稿撰寫。本次驗證由 AI 透過本機工具執行，作者的個人檢查依實際完成的工作記錄。論文已包含作者確認的選題、方法觀察、親自操作、AI 協助驗證與 LaTeX 編輯過程。
