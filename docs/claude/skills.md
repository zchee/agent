# oh-my-claudecode skill リファレンス

Claude Code plugin「oh-my-claudecode」(以下 OMC)に同梱されている全 85 個の skill を、各 skill の `description` と `SKILL.md` の本文、およびそれを裏付けるソースコードの解析に基づいてまとめたものである。

| 項目 | 内容 |
|---|---|
| 対象リポジトリ | https://github.com/Yeachan-Heo/oh-my-claudecode |
| ブランチ / コミット | `dev` / `aad74d6`(コミット日時 2026-12-05 07:16:09 UTC、`git log` による) |
| パッケージバージョン | 5.8.9(`package.json`。npm パッケージ名は `oh-my-claude-sisyphus`) |
| skill の数 | 85(`skills/` 配下のディレクトリ数。`.claude-plugin/plugin.json` の `skills` 配列と一致) |
| この文書の作成日時 | 2026-12-06 15:20:29 JST(`date` コマンドによる) |

この文書を作成した環境の plugin キャッシュにある 5.8.10 の `skills/` と `dev` の `skills/` を比較したところ、差分は `omc-doctor/SKILL.md` の 1 ファイルだけだった。

## この文書の読み方

- skill は `/oh-my-claudecode:<名前>` で呼び出す。以下では接頭辞を省いて `ralph` のように書く。
- 各 skill の節は、見出し、呼び出し形式、本文の順に並ぶ。本文では、何をするか、いつ使うか、手順、読み書きするファイル、裏付けとなるコードを述べる。
- 「専用コードはない」とは、その skill の挙動を実装または強制するコードが `src/`、`scripts/`、`hooks/` に見つからず、`SKILL.md` の文章をモデルが読んで実行するだけであることを指す。85 個のうち多くがこれに当たる。
- `SKILL.md` の記述とコードが食い違っている箇所は、各節の中でその都度指摘し、末尾の「[SKILL.md とコードの食い違い](#skillmd-とコードの食い違い)」にまとめた。
- 上流の文書は船や造船所の比喩(shipyard、captain、drydock、harbor、loft など)を多用する。この文書では、それらを skill 名や固有の用語として残す場合にだけ原語で書き、内容は比喩を使わずに説明する。

## 共通の仕組み

個々の skill の説明に入る前に、複数の skill にまたがる仕組みをまとめる。

### 登録と呼び出し名

`.claude-plugin/plugin.json` の `skills` 配列が 85 個のディレクトリをすべて列挙しており、Claude Code の plugin 機構がこれを読む。呼び出し名は frontmatter の `name` で、ほとんどはディレクトリ名と同じである。例外は 2 つあり、`skills/plan` は `omc-plan`、`skills/review` は `omc-review` という名前を持つ。Claude Code 組み込みの `/plan` と `/review` を上書きしないための措置で、OMC 自身の loader(`src/features/builtin-skills/skills.ts`)も、`review`、`plan`、`security-review`、`init`、`doctor`、`help`、`config`、`clear`、`compact`、`memory` という名前には `omc-` を前置する。この文書を作成した Claude Code セッションの skill 一覧には、`oh-my-claudecode:plan (oh-my-claudecode:omc-plan)` のように両方の名前が表示されていた。

別名を持つ skill は 2 つで、`cancel` に `cancel-ralph`、`project-session-manager` に `psm` がある。

`commands/` には 21 個のコマンドファイルがある。うち 19 個は同名の skill の `SKILL.md` を読んで従うよう指示するだけの互換用の入口で、残りは `psm`(`project-session-manager` の別名)と `compact`(対応する skill を持たないコマンド)である。

OMC の loader は `SKILL.md` の本文に 3 種類の文章を追記する。Codex CLI が導入されている場合の案内(`deep-interview`、`plan`、`ralplan`、`ralph` が対象)、frontmatter の `pipeline` に基づく引き渡しの案内、そして skill ディレクトリ内の付属ファイルの一覧である。

### モデルからは呼び出せない skill

次の 8 個は frontmatter に `disable-model-invocation: true` を持ち、ユーザーがスラッシュコマンドを入力した場合にだけ起動する。モデルが Skill ツールで自発的に呼ぶことはできない。

`architecture-survey`、`ask-navigator`、`harbor`、`intent`、`launch`、`map`、`refit`、`session-flow`

残りの 77 個は、モデルが説明文を見て自分で選ぶこともできる。

### キーワードによる自動起動

`hooks/hooks.json` に登録されたフックは、すべて `scripts/run.cjs` が対象のスクリプトを子プロセスとして起動する形で実行される。そのうち UserPromptSubmit フックの `scripts/keyword-detector.mjs` が、プロンプト中のキーワードを検出して skill の起動を促す文脈(`[MAGIC KEYWORD: ...]`)を挿入する。

| キーワード | 結果 |
|---|---|
| `cancelomc`、`stopomc` | `cancel` を起動する。他のキーワードが同時に一致していても、これだけが処理される |
| `ralph`、ラルフ | `ralph` を起動する |
| `autopilot`、`auto pilot`、`full auto`、`fullsend`、オートパイロット、`build me a ...`、`i want a ...`、`handle it all`、`end to end`、`e2e this` | `autopilot` を起動する |
| `ultragoal` | `ultragoal` を起動する |
| `ralplan`、ラルプラン | `ralplan` を起動する |
| `deep interview`、`ouroboros`、ディープインタビュー | `deep-interview` を起動する |
| `deslop`、`anti-slop`、`ai slop`、または整理を表す語と問題を表す語を同じ文に含む依頼 | `ai-slop-cleaner` を起動する |
| `wiki`、`wiki this`、`wiki add`、`wiki lint`、`wiki query` | `wiki` を起動する |
| `tdd`、`test first`、`red green`、テストファースト | TDD モードの指示文を挿入し、`tdd` skill の読み込みを促す |
| `code review`、`security review`、`ultrathink`、`think hard`、`deepsearch`、`search the codebase`、`deep analyze` など | skill は起動せず、それぞれのモードの指示文を挿入する |

補足として、次の点がある。

- `team` はキーワードでは起動しない。worker が受け取ったプロンプト中の「team」で再帰的に起動するのを防ぐためで、`/oh-my-claudecode:team` の明示的な入力が必要である。
- キーワードが質問や説明の中で言及されているだけの場合(「ralph とは何か」など)は起動しない。
- 複数のキーワードが一致した場合、`cancel` があればそれだけが処理される。それ以外は一致したすべてが案内され、並び順は `ralph`、`ultragoal`、`autopilot`、`ralplan`、`deep-interview`、`ai-slop-cleaner`、`tdd` である。
- `ralph`、`ultragoal`、`autopilot`、`ralplan` は、検出時点でモードの状態ファイルも作成される。
- コードを編集する skill(`ai-slop-cleaner`、`autopilot`、`ralph`、`ultragoal`、`tdd`)は、プロンプトが「実装しない」「読み取り専用」と指示している場合には自動起動しない。
- 設定 `keywordDetector.disabled`(プロジェクトの `.claude/omc.jsonc` またはユーザー設定の `claude-omc/config.jsonc`)で個別のキーワードを無効にできる。`cancel` だけは無効にできない。

### 実行中の状態と Stop フック

`autopilot`、`ralph`、`team`、`deep-interview`、`ralplan`、`self-improve` の 6 個は、コード上で「正規のワークフロー skill」として扱われ、実行中であることが `.omc/state/skill-active-state.json` とセッション別の `.omc/state/sessions/{sessionId}/skill-active-state.json` に記録される(`src/hooks/skill-state/index.ts`)。Stop フックとして登録されている `scripts/persistent-mode.mjs` が名前で扱うモードは `ralph`、`autopilot`、`ultragoal`、`team` の 4 つで、これらが実行中の間は Claude の停止を差し止めて作業の継続を促す。

それ以外の skill には、実行中に停止を差し止める回数の上限が、保護レベルとして定義されている(`src/hooks/skill-state/index.ts` と `scripts/pre-tool-enforcer.mjs`)。

| 保護レベル | 差し止め回数の上限 / 有効時間 | 対象の skill |
|---|---|---|
| `light` | 3 回 / 5 分 | `skill`、`ask`、`configure-notifications` |
| `medium` | 5 回 / 15 分 | `plan`、`review`、`external-context`、`ai-slop-cleaner`、`skillify`、`omc-setup`、`project-session-manager`、`release` |
| `heavy` | 10 回 / 30 分 | `deep-interview`、`deepinit` |
| `none` | 差し止めなし | 上記以外のすべて(表に載っていない skill は `none` になる) |

この保護レベルに基づく差し止め処理は `scripts/persistent-mode.cjs` にあるが、`hooks/hooks.json` が Stop フックとして登録している `scripts/persistent-mode.mjs` には該当する処理が見当たらない。plugin 経由のセッションでこの保護が働くかどうかは確認できていない。

### 検証台帳

`verify`、`babysit`、`correct`、`stacked-delivery`、検証 skill の生成・保守系など複数の skill が、検証結果を 1 つの TSV ファイルに追記する。実装は `src/features/verification-ledger/ledger.ts` で、列は `ts`、`kind`、`ref`、`sha`、`verdict`、`evidence`、`verifier` の 7 つである。`verdict` に書ける値は `live-ui-verified`、`unit-test-verified`、`type-check-only`、`enforcement-verified`、`formally-verified`、`verifier-blocked`、`verifier-failed` の 7 種類に限られ、それ以外は書き込み時に拒否される。書き込みはファイルロックを取って行われる。

複数の `SKILL.md` はこのファイルの場所を `.omc/state/verification-ledger.tsv` と書いているが、書き込み関数の既定パス(`defaultLedgerPath()`)は、状態ルートにプロジェクト識別子のディレクトリを挟んだ `<状態ルート>/<プロジェクト識別子>/state/verification-ledger.tsv` である。以下の各節で「検証台帳」と書く場合は、このファイルを指す。

### frontmatter のフィールド

| フィールド | 使っている skill の数 | コード上の扱い |
|---|---|---|
| `name`、`description` | 85 | 呼び出し名と説明文になる |
| `argument-hint` | 21 | 引数の書式として表示される |
| `aliases` | 2(空でないもの) | 別名として登録され、別名での呼び出しには非推奨の注記が付く |
| `disable-model-invocation` | 8 | Claude Code がモデルからの呼び出しを禁止する |
| `pipeline`、`handoff`、`handoff-policy` | 4 / 2 / 2 | `src/utils/skill-pipeline.ts` が解釈し、本文の末尾に「Skill Pipeline」の節を追記する。`handoff-policy: approval-required` の場合、成果物を承認待ちとして出したところで停止し、ユーザーが明示的に承認するまで次の skill を呼ばないよう指示する |
| `agent` | 1(`trace`) | loader が skill の定義にそのまま渡す |
| `level` | 35(値は 2〜4) | 同梱 skill のこの値を読むコードは見つからなかった |
| `triggers` | 2(`configure-notifications`、`wiki`) | 同梱 skill のこの値を読むコードはない。`triggers` を読むのはローカル skill 用の仕組み(`src/hooks/learner/` と `scripts/skill-injector.mjs`)で、走査するのは `.omc/skills`、`.agents/skills`、`~/.omc/skills`、`~/.claude/skills/omc-learned` だけである |
| `metadata.credits` | 37 | 出典の表示。36 個は pstack(Cursor の plugin 集に含まれる plugin)から移植された skill である |

### ワークフローの登録簿

`src/workflow/registry.ts` は、公開されているすべての skill とコマンドについて、維持するか別名として廃止するかの方針とリスク区分を記録している。中心となるワークフローは `plan`、`deep-interview`、`ralplan`、`execute`、`review`、`verify` の 6 個と定義されている(`src/workflow/alias-resolver.ts`)。リスク区分はほとんどが `advisory`(助言。失敗しても処理を止めない)で、例外は `configure-notifications`(`secrets-privacy`)、`graph`(`security-boundary`)、`release`(`release-authority`)である。

## 全 skill 一覧

85 個の skill を分類順に並べる。「引数」は frontmatter の `argument-hint` で、これを持たない skill は「—」とした(本文で引数を説明している場合がある)。「起動の特記」が空の skill は、スラッシュコマンドの入力か、モデルによる選択で起動する。

| # | skill | 分類 | 概要 | 引数 | 起動の特記 |
|---|---|---|---|---|---|
| 1 | [`autopilot`](#autopilot) | 実行とオーケストレーション | 2〜3 行のアイデアから、仕様化、計画、並行実装、QA、複数レビュー役による検証までを自律的に進めて動くコードにする。 | `[--workflow <name>] <product idea or task description>` | キーワードでも起動 |
| 2 | [`ralph`](#ralph) | 実行とオーケストレーション | PRD のストーリーを 1 件ずつ実装・検証し、すべてが合格してレビュー役が承認するまで止まらない持続ループ。 | `[--no-deslop] [--critic=architect\|critic\|codex] <task description>` | キーワードでも起動 |
| 3 | [`team`](#team) | 実行とオーケストレーション | 共有タスクリストの上で複数の worker エージェントを協調させ、計画・要件・実行・検証・修正の段階を進める。 | `[N:agent-type] [ralph] <task description>` |  |
| 4 | [`ultragoal`](#ultragoal) | 実行とオーケストレーション | 依頼を順序付きのストーリーに分けて計画と台帳を `.omc/ultragoal` に残し、Claude Code の `/goal` に渡す文面を出力する、複数ゴールの持続的なワークフロー。 | `<brief or subcommand>` | キーワードでも起動 |
| 5 | [`execute`](#execute) | 実行とオーケストレーション | 承認済みの明確なタスクを、動作する検証済みのコードまで進める標準の実装手順。 | — |  |
| 6 | [`graph`](#graph) | 実行とオーケストレーション | コマンド、エージェント、人の承認をノードとする DAG を JSON で宣言し、別プロセスで実行する。ジャーナルにより、中断した実行を続きから再開できる。 | `<descriptor.json \| describe the pipeline> [--runs-root <dir>]` |  |
| 7 | [`cancel`](#cancel) | 実行とオーケストレーション | 実行中の OMC モード(autopilot、ralph、ultragoal、team など)を検出し、決まった順序で状態を消して終了させる。 | `[--force] [--all]` | キーワードでも起動 |
| 8 | [`deep-interview`](#deep-interview) | 要件整理と計画 | 1 問ずつ質問して回答ごとに曖昧さを数値化し、閾値以下になるまで実行に進ませない要件インタビュー。仕様書を書いて止まる。 | `[--frontier] [--autoresearch] <idea or vague description>` | キーワードでも起動 |
| 9 | [`plan`](#plan) | 要件整理と計画 | 計画を立てる skill。インタビュー、直接作成、Planner・Architect・Critic による合意、既存計画のレビューの 4 モードがある。呼び出し名は `omc-plan`。 | `[--direct\|--consensus\|--review] [--interactive] [--deliberate] <task description>` |  |
| 10 | [`ralplan`](#ralplan) | 要件整理と計画 | `plan` の合意モードへの入口。Planner・Architect・Critic が合意するまで計画を練り、承認待ちで止まる。 | `[--interactive] [--deliberate] [--architect codex] [--critic codex] <task description>` | キーワードでも起動 |
| 11 | [`sdd`](#sdd) | 要件整理と計画 | 仕様駆動開発。インタビューから受け入れ基準付きの仕様、計画、テスト先行の実行へ進む。`/sdd full` は 6 段階のパイプラインになる。 | — |  |
| 12 | [`sharpen`](#sharpen) | 要件整理と計画 | 曖昧な依頼を、受け手・観測可能な変化・完了判定・対象外を明示した短い依頼文に書き直す。 | — |  |
| 13 | [`in-your-own-words`](#in-your-own-words) | 要件整理と計画 | 本当に曖昧な依頼に限り、着手前に目的・問題・成功判定を自分の言葉で言い直して確認を取る。 | — |  |
| 14 | [`reframe`](#reframe) | 要件整理と計画 | ユーザーが作ろうとしているものを指す専門用語を、隣接分野の語も含めて示し、説明文を書き直す。 | — |  |
| 15 | [`architect`](#architect) | 設計の検討 | 関数境界をまたぐコードを書く前に、2〜3 個の設計案を並行で作らせて比較し、採用案と却下案を記録する。 | — |  |
| 16 | [`arena`](#arena) | 設計の検討 | 同じ依頼文で複数の候補を隔離して並行に作らせ、別系統のモデルが採点し、基準ごとに選んで良い部分を移植する。 | — |  |
| 17 | [`loft`](#loft) | 設計の検討 | 文章では決められない設計上の問いに、使い捨ての試作を作って答える。試作は `main` に入れない。 | — |  |
| 18 | [`architecture-survey`](#architecture-survey) | 設計の検討 | モジュールの依存関係を調べ、作りを深くすべき候補を証拠付きで順位付けして報告する定期調査。コードは変更しない。 | `[optional directory or area to survey]` | ユーザー入力のみ |
| 19 | [`blast-radius`](#blast-radius) | 設計の検討 | 変更が diff の外で壊しうる箇所を検索と AST で洗い出し、確度で分類して、確度の高いものはチェックを実行して確かめる。 | — |  |
| 20 | [`diagram`](#diagram) | 設計の検討 | 構造を文章で伝える必要があるときに、最小の図(擬似コード、ツリー、Mermaid、diff)を 1 つ選ぶ。 | — |  |
| 21 | [`drydock`](#drydock) | Shipyard の配信パイプライン | リポジトリに `CLAUDE.md` と `GLOSSARY.md` の 2 ファイルを最初に用意し、人とエージェントが共有する前提を整える。`--check` でずれを監査する。 | `[--check]` |  |
| 22 | [`launch`](#launch) | Shipyard の配信パイプライン | 任務の合意、仕様、チケット分解、並行実行、検証、報告までを、人の承認点を挟んで進める配信パイプライン。 | `<mission brief \| path to existing spec> [--serial]` | ユーザー入力のみ |
| 23 | [`harbor`](#harbor) | Shipyard の配信パイプライン | 外部から届いた issue と PR を巡回して主張を検証し、保守者が判断すべき質問だけを 1 つの issue にまとめる受付。マージはしない。 | `[sweep \| look at #N \| sign ... \| what's ready?]` | ユーザー入力のみ |
| 24 | [`intent`](#intent) | Shipyard の配信パイプライン | エンジニアでない担当者のチャットログや口頭の報告を、質問を重ねて 5 節の `intent.md` にまとめ、レビューを経て `launch` に渡す。 | `<pasted feedback / chat log \| path to existing intent.md \| nothing to continue open review>` | ユーザー入力のみ |
| 25 | [`ask-navigator`](#ask-navigator) | Shipyard の配信パイプライン | 到達点がまだ言葉にできない取り組みを、issue tracker 上の判断チケットの地図に分解し、1 セッション 1 チケットで解消して `launch` に渡す。 | `<loose idea \| residual questions \| map link or number \| nothing to continue the open map>` | ユーザー入力のみ |
| 26 | [`map`](#map) | Shipyard の配信パイプライン | 「この作業はどの skill の担当か」を配信の流れの順に並べた対応表。案内するだけで実行はしない。 | `[what are you trying to do]` | ユーザー入力のみ |
| 27 | [`refit`](#refit) | Shipyard の配信パイプライン | OMC 自身の記録(trace、摩擦レポート、ログ、notepad)から繰り返し起きた問題を拾い、チェック・規則・ツール・情報のどこを直すかを提案する振り返り。 | — | ユーザー入力のみ |
| 28 | [`tdd`](#tdd) | 実装と文章の規律 | 事前に合意したテスト境界(seam)で、テスト 1 件・実装 1 件を繰り返すテスト先行の規律。 | — | キーワードでも起動 |
| 29 | [`minimal-code-discipline`](#minimal-code-discipline) | 実装と文章の規律 | 正しさを保ったまま最小の diff を書くための規律。削ってはならない項目も定めている。 | — |  |
| 30 | [`minimal-prose-discipline`](#minimal-prose-discipline) | 実装と文章の規律 | エージェントが人に向けて書く返答・報告の規律。コード、コマンド、パス、エラー、否定語、数値は書き換えずに、不要な言葉を削る。 | — |  |
| 31 | [`agent-doc-discipline`](#agent-doc-discipline) | 実装と文章の規律 | エージェントが読む文書(`CLAUDE.md`、仕様、チケット、skill など)を書くときの規律。会話の履歴を知らないエージェントが読むだけで行動できることを基準とする。 | — |  |
| 32 | [`technical-writing`](#technical-writing) | 実装と文章の規律 | ドキュメント、RFC、README、PR 説明、コミットメッセージなど、出荷する文章の共通基準。 | — |  |
| 33 | [`typescript-best-practices`](#typescript-best-practices) | 実装と文章の規律 | TypeScript の型設計の規則集。境界とドメインモデルで不正な状態を型で表現できなくする。 | — |  |
| 34 | [`principles`](#principles) | 実装と文章の規律 | 5 グループ 24 個のエンジニアリング原則と、各原則を担当するエージェントの対応表。 | — |  |
| 35 | [`ai-slop-cleaner`](#ai-slop-cleaner) | 実装と文章の規律 | 動作はするが冗長な AI 生成コードを、挙動をテストで固定したうえで削除優先で整理する。`--review` ではレビューだけを行う。 | — | キーワードでも起動 |
| 36 | [`review`](#review) | レビューと検証 | 完成した作業を、欠陥、リスク、単純化の余地の観点で評価し、重大なものから順に報告する。呼び出し名は `omc-review`。 | — |  |
| 37 | [`verify`](#verify) | レビューと検証 | 変更が実際に動くことを、完了を主張する前に証拠で確かめる。 | — |  |
| 38 | [`interrogate`](#interrogate) | レビューと検証 | diff や設計に対し、3 人のレビュー役が正確性・セキュリティ・境界条件の観点で破ろうと試み、重大度順に統合して判定を出す。 | — |  |
| 39 | [`visual-verdict`](#visual-verdict) | レビューと検証 | 生成した UI のスクリーンショットを参照画像と比べ、スコアと差分を持つ JSON の判定を返す。 | — |  |
| 40 | [`benchmark-checklist`](#benchmark-checklist) | レビューと検証 | 計測した数値を報告または判断に使う前に、5 項目で妥当性を確認する。 | — |  |
| 41 | [`create-verification-skill`](#create-verification-skill) | レビューと検証 | ビルド・テスト・lint のコマンドを実際に実行して確かめ、そのリポジトリ専用の verify skill を生成する。 | — |  |
| 42 | [`maintain-verification-skill`](#maintain-verification-skill) | レビューと検証 | プロジェクト専用の verify skill に記録されたコマンドを再実行し、現状に合わせて期待値と対応表を更新する。 | — |  |
| 43 | [`create-formal-verification-skill`](#create-formal-verification-skill) | レビューと検証 | プロジェクトで最もリスクの高い不変条件を TLA+・Lean・Kani のいずれかで検証し、再実行用のプロジェクト専用 skill を残す。 | — |  |
| 44 | [`maintain-formal-verification-skill`](#maintain-formal-verification-skill) | レビューと検証 | 対象コードの変更後に、既存の形式検証 skill の仮定と引用行を確認し直し、検証ツールを再実行する。 | — |  |
| 45 | [`statechart`](#statechart) | レビューと検証 | 状態遷移する仕組みの TLA+ モデルを TLC で検査し、状態グラフを Mermaid の図にする。規則を破る状態への最短経路を報告する。 | — |  |
| 46 | [`pr`](#pr) | PR・CI・リリース | 既にある記録から PR 本文を組み立てる。変更を示す最小の図、検証で得た証拠、元に戻せるかどうかを書く。 | — |  |
| 47 | [`babysit`](#babysit) | PR・CI・リリース | 開いている PR のチェックとレビュー状態を監視し、CI 修正・コメント対応・コンフリクト解消を進めてマージ可能な状態にする。マージはしない。 | — |  |
| 48 | [`fix-ci`](#fix-ci) | PR・CI・リリース | PR の失敗したチェックのログを読み、本物・不安定・環境起因に分類し、本物だけを修正して再実行する。 | — |  |
| 49 | [`fix-merge-conflicts`](#fix-merge-conflicts) | PR・CI・リリース | 自分のブランチのマージコンフリクトを、両側のコミットから意図を読み取って非対話で解消し、解消後のツリーで検証する。 | — |  |
| 50 | [`get-pr-comments`](#get-pr-comments) | PR・CI・リリース | PR のレビュースレッドを重複なく集め、解決状態と fix / dismiss / ask の推奨を付けて一覧にする。 | — |  |
| 51 | [`stacked-delivery`](#stacked-delivery) | PR・CI・リリース | 依存関係のある変更を、前の PR の上に次の PR を積む一列の PR チェーンとして配信し、下から順に人がマージする。 | — |  |
| 52 | [`release`](#release) | PR・CI・リリース | リポジトリのリリース手順を解析して `.omc/RELEASE_RULE.md` に保存し、その規則に従ってバージョン更新からタグ付け、push、確認までを案内する。 | — |  |
| 53 | [`research`](#research) | 調査・デバッグ・解説 | 未解決の問いを調査し、出典付きの根拠ある結果を返す。実装はしない。 | — |  |
| 54 | [`external-context`](#external-context) | 調査・デバッグ・解説 | 外部の文書や Web の情報を、複数の `document-specialist` エージェントに並行で調べさせ、出典付きでまとめる。 | `<search query or topic>` |  |
| 55 | [`debug`](#debug) | 調査・デバッグ・解説 | 現在の OMC セッションやリポジトリの問題を、ログ、trace、状態、範囲を絞った再現から診断する。 | — |  |
| 56 | [`trace`](#trace) | 調査・デバッグ・解説 | 観測された結果の原因を、複数の仮説を並行に検証して証拠の強さで順位付けする。修正は行わない。 | `<observation to trace>` |  |
| 57 | [`why`](#why) | 調査・デバッグ・解説 | コードが現在の形になった理由を、人の判断の記録・git 履歴・issue などの証拠から調べて答える。 | — |  |
| 58 | [`how`](#how) | 調査・デバッグ・解説 | サブシステムの仕組みを、探索役が調べた地図をもとに `file:line` 付きの段階的な解説として書く。 | — |  |
| 59 | [`teach`](#teach) | 調査・デバッグ・解説 | `how` と `why` を組み合わせ、学習者の理解度に合わせてサブシステムを教える。 | — |  |
| 60 | [`deepinit`](#deepinit) | 調査・デバッグ・解説 | リポジトリの主要なディレクトリごとに `AGENTS.md` を生成・更新し、親への参照でつながった階層的な文書にする。 | — |  |
| 61 | [`autoresearch`](#autoresearch) | 継続的な改善 | 1 つのミッションに対して、変更・評価・記録を繰り返す状態付きの改善ループ。評価器の実行が必須で、最大実行時間に達すると止まる。 | — |  |
| 62 | [`self-improve`](#self-improve) | 継続的な改善 | 対象リポジトリを、調査、複数案の計画、worktree での並行実装、ベンチマークによる勝ち抜き選抜、マージの繰り返しで自律的に改善する。 | — |  |
| 63 | [`hillclimb`](#hillclimb) | 継続的な改善 | 1 つの指標を、固定したベースラインに対する仮説・計測・判定の繰り返しで段階的に改善する。 | — |  |
| 64 | [`correct`](#correct) | 継続的な改善 | エージェントが繰り返す誤りを集め、lint・型・実行時チェックなど最も強い手段で再発を防ぎ、その防止策が実際に働くことを確かめる。 | — |  |
| 65 | [`reflect`](#reflect) | 継続的な改善 | 長時間セッションの後に 3 人のレビュー役がトランスクリプトを監査し、skill の具体的な修正案を提案する。 | — |  |
| 66 | [`figure-it-out`](#figure-it-out) | 継続的な改善 | 同梱の skill が当てはまらないタスクのために、各手順が確認で終わる専用の手順書(playbook)を設計し、検査スクリプトで検証する。 | — |  |
| 67 | [`ketchup`](#ketchup) | 状況の把握と記録 | ユーザーの最後の発言以降にセッションで起きたことを、要約・項目別の状況・未解決の質問にまとめる。 | — |  |
| 68 | [`ketchup-video`](#ketchup-video) | 状況の把握と記録 | `ketchup` と同じ報告を、字幕付きの短いスライド動画とテキストのアクション項目で渡す。 | — |  |
| 69 | [`recall`](#recall) | 状況の把握と記録 | 中断やクラッシュの後に、状態ファイル・台帳・記録から作業の現在地と次の一手を復元する。 | — |  |
| 70 | [`session-flow`](#session-flow) | 状況の把握と記録 | 現在の会話の目的、方針転換、成果、現在の段階、未決事項を、証拠付きの 15 行以内の一覧にまとめる。 | `[short\|reset]` | ユーザー入力のみ |
| 71 | [`show-me-your-work`](#show-me-your-work) | 状況の把握と記録 | 長時間・自律作業での自明でない判断を、1 判断 1 行の追記専用 TSV に記録する。 | — |  |
| 72 | [`what-did-i-get-done`](#what-did-i-get-done) | 状況の把握と記録 | 指定期間に自分が書いたコミットを、テーマ別に証拠のコミット範囲付きで要約する。 | — |  |
| 73 | [`bro`](#bro) | 状況の把握と記録 | 直前の技術的な返答を、事実と数値を落とさずに平易な言葉で言い直す。 | — |  |
| 74 | [`wiki`](#wiki) | 知識と skill の管理 | セッションをまたいで蓄積する、プロジェクト内の Markdown ナレッジベース。MCP ツールで取り込み・検索・点検を行う。 | — | キーワードでも起動 |
| 75 | [`remember`](#remember) | 知識と skill の管理 | セッションで得た知識を分類し、プロジェクトメモリ、notepad、恒久的な文書のどこに残すかを決めて書き込む。 | — |  |
| 76 | [`skill`](#skill) | 知識と skill の管理 | ローカル skill の一覧・追加・削除・編集・検索・同期を行う管理用 skill。 | `<command> [args]` |  |
| 77 | [`skillify`](#skillify) | 知識と skill の管理 | 現在のセッションで見つかった再現性のある手順を、再利用できる skill の下書きにする。 | — |  |
| 78 | [`personal-mode`](#personal-mode) | 知識と skill の管理 | 最近のトランスクリプトから、プロジェクト横断の作業スタイルをユーザー単位の skill として下書きする。 | — |  |
| 79 | [`omc-setup`](#omc-setup) | セットアップと設定 | OMC のインストールと更新を行う。`CLAUDE.md` への OMC ブロックの書き込み、HUD の導入、古い設定キーの削除、チーム機能の有効化までを 4 段階で進める。 | — |  |
| 80 | [`omc-doctor`](#omc-doctor) | セットアップと設定 | OMC のインストール状態を診断し、確認を取ったうえで修復する。plugin のバージョン、古いフック、`CLAUDE.md`、キャッシュ、旧形式の残骸を調べる。 | — |  |
| 81 | [`hud`](#hud) | セットアップと設定 | Claude Code のステータスラインに OMC の状態を表示する HUD を導入・修復し、表示プリセットを切り替える。 | `[setup\|minimal\|focused\|full\|status]` |  |
| 82 | [`configure-notifications`](#configure-notifications) | セットアップと設定 | Telegram、Discord、Slack などへの通知設定を対話形式で `.omc-config.json` に書き込む。 | — |  |
| 83 | [`models`](#models) | セットアップと設定 | `/team` の役割ごとに、使うプロバイダー、モデル、推論の強さを設定する対話形式のウィザード。 | — |  |
| 84 | [`ask`](#ask) | セットアップと設定 | `omc ask` を通じて、ローカルに導入済みの別のモデルの CLI(Claude、Codex、Gemini など)に質問を送り、結果を成果物ファイルに保存する。 | — |  |
| 85 | [`project-session-manager`](#project-session-manager) | セットアップと設定 | issue、PR、機能ごとに git worktree と tmux セッションを作り、その中で Claude Code を起動する開発環境マネージャー。別名 `psm`。 | — |  |

## 実行とオーケストレーション

タスクを最後まで進める実行モードと、その中断・再開の仕組み。

### `autopilot`

- 呼び出し: `/oh-my-claudecode:autopilot [--workflow <name>] <product idea or task description>`
- キーワード: `autopilot`、`full auto`、`build me a ...` など

アイデアからコードまでを人手を介さずに進めたいときに使う。既定の流れは 6 段階である。第 0 段階で `analyst` と `architect` が要件を展開して `.omc/autopilot/spec.md` を書く(`ralplan` の合意済み計画があれば省略する)。第 1 段階で `architect` が計画を立て、`critic` が検証して `.omc/plans/autopilot-impl.md` を書く。第 2 段階で `executor` が並行して実装する。第 3 段階の QA は最大 5 サイクルで、同じエラーが 3 回続いたら止まる。第 4 段階で `architect`、`security-reviewer`、`code-reviewer` の全員の承認を得る。第 5 段階で後始末を行い、状態を削除して `cancel` を呼ぶ。設定で `maxIterations`(10)、`maxQaCycles`(5)、`maxValidationRounds`(3)、`pauseAfterExpansion`、`pauseAfterPlanning`、`skipQa`、`skipValidation`、`execution`(`solo` または `team`)を変えられる。

`--workflow <name>` は、設定 `autopilot.workflows.<slug>` に定義した段階の並び(`ralplan`、`execution`、`ralph`、`qa` の組み合わせ 4 通りのいずれか)で実行する。この機能は `flock` のある Linux でだけ動く。状態は `.omc/state/autopilot-state.json`(セッション別の写しもある)に保存され、Stop フック `scripts/persistent-mode.mjs` が実行中の停止を差し止める。段階の定義と遷移は `src/hooks/autopilot/` が実装している。キーワード `autopilot`、`full auto`、`build me a ...` などで起動する。ブレインストーミング(`plan`)、説明だけの依頼、単一の変更(`ralph`)、手早い修正には使わない。SKILL.md はトークン使用量を `trace_summary` が報告するとしているが、そのツールにトークンの報告はなく、予算の監視は Stop フック `scripts/budget-guard.mjs` が行う(既定ではログに記録するだけである)。

---

### `ralph`

- 呼び出し: `/oh-my-claudecode:ralph [--no-deslop] [--critic=architect|critic|codex] <task description>`
- キーワード: `ralph`

完了を確実にしたい作業に使う。セッションごとに `.omc/state/sessions/{sessionId}/prd.json` が作られ、ループはこの PRD のストーリーを単位に進む。最初の反復で `omc ralph verify --write-baseline --session <sessionId>` を実行して、既存の失敗を基準として記録する。次に、雛形の PRD をタスクに即したリスク順のストーリーへ書き直す。その後は、`passes: false` の最も早いストーリーを `executor` で実装し、`omc ralph verify --session <sessionId>` で受け入れ基準を確認して(新しい失敗がなければ合格)、`passes: true` を記録することを繰り返す。全ストーリーが終わるとレビュー役が検証し、続けて `ai-slop-cleaner` による整理と再検証を行い、`omc ralph closeout` で完了を記録して `cancel` を呼ぶ。

`--critic=architect|critic|codex` は承認を行うレビュー役を選ぶ。既定は `architect` で、`codex` の場合は `omc ask codex --agent-prompt critic` を使う。`--no-deslop` は整理の段階を省く。状態は `.omc/state/ralph-state.json` に保存され、Stop フックが実行中の停止を差し止める。CLI は `src/cli/commands/ralph.ts`、基準との差分の判定や PRD の管理は `src/hooks/ralph/` が実装している。キーワード `ralph` で起動する。`team` に `ralph` を付けた場合や、`autopilot` の検証段階からも使われる。アイデアからの一貫開発(`autopilot`)、計画(`plan`)、一度で済む修正には使わない。反復回数の上限は SKILL.md に書かれておらず、コード上は層によって異なる。`src/hooks/ralph/loop.ts` の既定値は 10、起動スクリプトが状態に書く値は 100、Stop フックが強制する上限は 500 である。

---

### `team`

- 呼び出し: `/oh-my-claudecode:team [N:agent-type] [ralph] <task description>`

ファイル単位に分割できる並行作業に使う。段階は 5 つあり、`team-plan`(`explore` と `planner` による調査と分解)、`team-prd`(`analyst` による受け入れ基準の定義)、`team-exec`(`executor` などによる実装)、`team-verify`(`verifier` による検証。認証まわりの変更や 20 ファイルを超える変更ではレビュー役を追加)、`team-fix`(修正して実行または検証へ戻る)の順に進む。修正ループの既定の上限は 3 回で、最終状態は `complete`、`failed`、`cancelled` のいずれかである。各段階は引き継ぎ文書を `.omc/handoffs/<stage-name>.md` に書く。lead は、タスクを分解して担当を割り当てたタスクを作り、全 worker を並行に起動して監視する。worker が 5 分応答しなければ状況を確認し、10 分で再割り当てし、2 回失敗した worker には新しいタスクを割り当てない。完了後は各 worker に `shutdown_request` を送り、`cancel` の手順で後始末する。

引数は `[N:agent-type] [ralph] <task description>` である。`N` は worker の数(1〜20。省略時は自動)、`agent-type` は `team-exec` 段階の worker の種類で、OMC のエージェント(`executor`、`debugger`、`designer`)または CLI の worker(`codex`、`gemini`、`antigravity`)を指定できる。`ralph` を付けると全体を `ralph` のループで包み、検証に合格するまで反復する。worker の起動方法は 2 つある。1 つは Claude Code のエージェントチーム機能(`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`)で、Agent ツールに別々の `name` を付けて起動する。もう 1 つは `omc team` CLI のランタイムで、tmux のペインで各プロバイダーの CLI を動かす。両者は結果を共有せず、CLI の worker は Claude Code のタスクリストやメッセージ機能を使えない。状態は `.omc/state/sessions/{sessionId}/team-state.json` に保存される。CLI は `src/cli/commands/team.ts`、ランタイムは `src/team/` が実装している。キーワードでは起動せず、スラッシュコマンドの入力が必要である。worktree の場所は、SKILL.md では `.omc/worktrees/{team}/{worker}`、コードと `docs/TEAM-WORKTREE-MODE.md` では `.omc/team/<team-name>/worktrees/<worker-name>` と食い違っている。

---

### `ultragoal`

- 呼び出し: `/oh-my-claudecode:ultragoal <brief or subcommand>`
- キーワード: `ultragoal`

複数のセッションや worktree にまたがる取り組みで、ストーリーごとの証拠と最終的な品質確認を残したいときに使う。`omc ultragoal create-goals --brief-file plan.md` で依頼文からゴールを作り、`omc ultragoal complete-goals` で次のゴールの引き渡し文を表示する。ユーザーはその文面で Claude Code の `/goal` を設定する。ストーリーを終えるたびに `omc ultragoal checkpoint --goal-id ... --status complete --evidence ...` で記録する。最後のストーリーでは `--quality-gate-json` で、`ai-slop-cleaner`、検証、コードレビューの 3 つの結果を渡す必要がある。レビューで問題が残った場合は `omc ultragoal record-review-blockers` で記録し、`omc ultragoal status` で進捗を確認する。成果物は `.omc/ultragoal/brief.md`、`.omc/ultragoal/goals.json`、追記専用の `.omc/ultragoal/ledger.jsonl` で、`--plan-id` を使うと `.omc/ultragoal/plans/{planId}/` に分けて並行に進められる。

シェルから `/goal` を呼び出したり変更したりすることはできないため、設定はユーザーが行う。CLI は `src/cli/commands/ultragoal.ts`、成果物と最終確認の検証は `src/ultragoal/artifacts.ts` が実装している。キーワード `ultragoal` で起動する。`cancel` は実行中を示す状態だけを消し、計画と台帳は残す。小さな単一の変更(`ralph`)や、計画だけが必要な場合(`plan`)には使わない。

---

### `execute`

- 呼び出し: `/oh-my-claudecode:execute`

作業内容が分かっていて、あとは作るだけの場合に使う。タスクが不明確なら先に計画する。手順は、タスクが実装できるほど明確かを確かめる、独立した単位に分けて並行できるものは並行にする、単位ごとに既存のパターンを再利用して最小の正しい変更を実装する、進めながら検証する、変更点・検証済みの事項・残りを報告する、の 5 つである。規模に応じて、単一の単位は直接、複数の独立した単位は並行の `executor` エージェント、協調が必要な並行作業は `team` を使う。削除を優先すること、依頼されていない依存を追加しないこと、プレースホルダーの TODO や `test.skip`、空のテストは完了の妨げとして扱うこと、実装と承認を別の作業として `review` または `verify` に引き渡すことを求めている。中心となるワークフローの 1 つとして `src/workflow/registry.ts` に登録されているが、この skill の挙動を実装するコードはない。

---

### `graph`

- 呼び出し: `/oh-my-claudecode:graph <descriptor.json | describe the pipeline> [--runs-root <dir>]`

依存関係のある複数ステップの処理を、繰り返し、中断に耐える形で、監査できるように実行したいときに使う。記述ファイル(descriptor)が渡されればそれを実行し、処理内容が文章で渡された場合は記述ファイルを書いて(`.omc/graphs/<name>.json` を推奨)ユーザーに見せてから実行する。実行は `omc graph run <descriptor.json> [--runs-root <dir>]` で、進行状況の行(`[run]`、`[node]`、`[ok]`、`[fail]`、`[done]` など)を伝える。同じ `run_id` で再実行すると続きから再開する。人の承認ノードがある場合は Bash で実行せず、ユーザー自身に実行を依頼する。実行記録は既定で `.omc/graph-runs/<run_id>/` に置かれる。終了コードは 0 が成功、1 が失敗で終了、19 が他のプロセスが実行中、20 がジャーナルの破損、21 が記述ファイルの変更、70 がランタイムの異常終了である。

コマンドノードは、許可された環境変数だけを渡してシェルの行を実行する。エージェントノードは Agent SDK を使い、`Read`、`Glob`、`Grep` だけを許可する。異常終了後の再開では、コマンドは少なくとも 1 回実行される(重複実行がありうる)。実装は `src/cli/graph.ts` と `src/graph/` にあり、コマンドを実行するため `src/workflow/registry.ts` でのリスク区分は `security-boundary` である。探索的な単発の作業や、途中で計画を組み替える必要がある作業には使わない。

---

### `cancel`

- 呼び出し: `/oh-my-claudecode:cancel [--force] [--all]`
- 別名: `/oh-my-claudecode:cancel-ralph`
- キーワード: `cancelomc`、`stopomc`

モードを中断するとき、またはモードの完了時に呼ぶ。Stop フックも完了時にこの skill を呼ぶよう指示する。`state_list_active` で実行中のモードを調べ、`state_get_status` で各モードの状態を確認したうえで、決まった順に消していく。順序は、autopilot(入れ子の ralplan と連動する ralph を含む)、単独の ralph、廃止済みの ultrawork と ultraqa、ultragoal、team(各 worker の終了を最大 15 秒待つ)、旧形式の omc-teams、合意計画と self-improve で、最後に `skill-active` を消す。引数なしでは現在のセッションだけを対象にし、worker の終了を待つ。`--force` は待ち時間を省くが、ロックと所有の確認は省かない。`--all` は既知のすべてのセッションを対象にし、全セッションの処理が成功した場合に限って旧形式のファイルも掃除する。セッション ID が不明な場合、引数なしと `--force` は何もせずに失敗する。

消すのはセッション別の状態ファイルで、autopilot の進捗(再開用)、`.omc/ultragoal/` の計画と台帳、`.omc/handoffs/` は残す。処理中は `cancel-signal-state.json` を 30 秒の有効期限付きで書く。状態の操作は MCP ツール `state_clear`、`state_read`、`state_write`(`src/tools/state-tools.ts`)で行う。キーワード `cancelomc` または `stopomc` でも起動する。別名は `cancel-ralph` である。`--force` と `--all` を解析するコードはなく、SKILL.md の指示としてだけ存在する。説明文が挙げている swarm、ultrapilot、pipeline は、状態ツールが扱うモードの一覧には含まれていない。

## 要件整理と計画

実装の前に、依頼の内容を固めて計画にする skill。

### `deep-interview`

- 呼び出し: `/oh-my-claudecode:deep-interview [--frontier] [--autoresearch] <idea or vague description>`
- キーワード: `deep interview`、`ouroboros`

曖昧なアイデアを、実行前に仕様へ固めるための skill である。最初に `explore` エージェントが新規開発か既存コードへの変更かを判定し、対象を 1〜6 個の最上位コンポーネントに分けてユーザーに確認する。その後は 1 問ずつ質問し、回答のたびに曖昧さを計算して表示する。計算式は新規開発で `1 - (goal × 0.40 + constraints × 0.30 + criteria × 0.30)`、既存コードでは context を加えた 4 項目の加重和で、各項目は 0.0〜1.0 で採点する。曖昧さが閾値以下になるまでインタビューを続け、3 ラウンド目から早期終了を選べ、10 ラウンドで警告し、20 ラウンドで打ち切る。途中で、反対の立場から問う Contrarian(4 ラウンド以降)、削れるものを問う Simplifier(6 ラウンド以降)、用語の定義を問い直す Ontologist(8 ラウンド以降で曖昧さが 0.3 を超える場合)の各モードが 1 回ずつ入る。

閾値は設定キー `omc.deepInterview.ambiguityThreshold` で指定し(プロジェクトの `.claude/settings.json` がユーザー設定より優先)、既定値は 0.2 である。`src/features/builtin-skills/skills.ts` が読み込み時にこの値を skill 本文へ埋め込む。成果物は `.omc/specs/deep-interview-{slug}.md` で、目標、制約、対象外、受け入れ基準、用語、質疑の記録を含む。frontmatter の `handoff-policy: approval-required` により、仕様書を「承認待ち」として出したところで停止し、ユーザーが明示的に承認するまで次の skill を呼ばない。承認後の選択肢は、`plan` の合意モードでの計画化(推奨)、`autopilot`、`ralph`、`team`、インタビューの続行である。`--frontier` は、前提が確定している質問をラウンドごとにまとめて(1 回の `AskUserQuestion` につき最大 4 問)尋ねる。`--autoresearch` は `autoresearch` 用の準備として、ミッションと評価器の明確さを追加の条件にする。キーワード `deep interview` または `ouroboros` でも起動する。SKILL.md は `maxRounds` や `scoringModel` などの設定項目も挙げているが、コードが読むのは `ambiguityThreshold` だけである。`--frontier` を解釈するコードもなく、この挙動は SKILL.md の指示だけで実現されている。

---

### `plan`

- 呼び出し: `/oh-my-claudecode:omc-plan [--direct|--consensus|--review] [--interactive] [--deliberate] <task description>`
- 呼び出し名: ディレクトリ名は `plan`、frontmatter の `name` は `omc-plan`

コードを書く前の計画作成と、既存計画のレビューに使う。モードは 4 つで、範囲の広い依頼では質問から始めるインタビュー(既定)、`--direct` または詳細な依頼ではインタビューを省く直接作成、`--consensus` では合意モード、`--review` では Critic が APPROVE / ITERATE / REJECT を返すレビューになる。合意モードでは、Planner が計画と RALPLAN-DR 要約(原則 3〜5 個、主要な判断要因 3 個、選択肢 2 個以上)を書き、Architect が反対意見とトレードオフを示し、Critic が Architect の出力を見ずに同じ計画を評価する。この再レビューは最大 5 回まで繰り返し、最後に決定・判断要因・検討した代替案・選んだ理由・影響・フォローアップからなる ADR を計画に加える。`--interactive` を付けると、下書きの確認と最終承認の 2 か所で `AskUserQuestion` による確認が入り、付けない場合は自動で進んで計画を「承認待ち」にして止まる。`--deliberate` は、失敗シナリオ 3 件の事前検討と、単体・結合・e2e・可観測性に分けたテスト計画を追加する。`--architect codex` と `--critic codex` は、その役を `omc ask codex --agent-prompt <role>` で実行する。成果物は合意モードで `.omc/plans/ralplan-{slug}.md`、直接作成で `.omc/plans/{name}.md` などで、下書きは `.omc/drafts/` に置く。実行(`team` または `ralph`)への引き渡しは、ユーザーの明示的な承認の後に限る。ディレクトリ名は `plan` だが、Claude Code 組み込みの `/plan` と衝突しないよう frontmatter の `name` は `omc-plan` になっている。自律実行(`autopilot`)や内容が明確なコーディング作業には使わない。

---

### `ralplan`

- 呼び出し: `/oh-my-claudecode:ralplan [--interactive] [--deliberate] [--architect codex] [--critic codex] <task description>`
- キーワード: `ralplan`

`ralph`、`autopilot`、`team` で実行する前に、曖昧な依頼やリスクの高い依頼の計画を固めるために使う。SKILL.md は自身を `/oh-my-claudecode:plan --consensus` の短縮形と説明しており、Planner、Architect、Critic のループ(最大 5 回)、`--interactive`、`--deliberate`、`--architect codex`、`--critic codex` の意味は `plan` と同じである。`plan` にない要素が 2 つある。設定 `companyContext.tool` がある場合に最初にその MCP ツールを呼ぶこと、および設定 `qualityGates["ralplan"]` に項目がある場合に `omc quality-gates list --stage ralplan --json` を実行して項目ごとに検査タスクを起動することである。Critic の `APPROVE` と、利用できるすべての必須ゲートの `PASS` がそろうと、計画を「承認待ち」として出力する。計画専用の skill であり、明示的な承認があるまでファイル編集、コミット、PR、実行系 skill の呼び出しをしない。キーワード `ralplan` で起動し、状態は `ralplan-state.json` に保存される。

SKILL.md はこのほかに、実行前ゲートを説明している。`ralph`、`autopilot`、`team` のキーワードを含む依頼に、ファイルパス、issue 番号、シンボル名、番号付き手順、受け入れ基準などの具体的な手がかりがなく、実質 15 語以下の場合、依頼を `ralplan` へ振り向けるというものである。`force:` または `!` を先頭に付けると回避できる。このゲートの実装(`applyRalplanGate`)は `src/hooks/keyword-detector/index.ts` にあり `src/hooks/bridge.ts` から呼ばれるが、plugin の `hooks/hooks.json` が登録している `scripts/keyword-detector.mjs` には含まれていない。登録されているスクリプト側にあるのは、小さいタスクで重いモードを抑止する別の仕組みである(「共通の仕組み」を参照)。plugin 経由のセッションでこのゲートが働くかどうかは確認できていない。

---

### `sdd`

- 呼び出し: `/oh-my-claudecode:sdd`
- 付属ファイル: `phases/`

コードの前に書面の仕様を作りたい機能開発に使う。通常の流れでは、`spec/*/` を確認して kebab-case の slug を決め(途中の成果物があれば欠けている最初の段階から再開)、`AskUserQuestion` で 1 問ずつ質問し(通常 3〜7 問)、`spec/<slug>/spec.md` に要約、決定事項、対象外、EARS 形式の受け入れ基準(`AC-1` から連番)を書く。次に `spec/<slug>/plan.md` に、各タスクが対応する受け入れ基準と検証方法を持つチェックリストを書く。計画は最大 4 フェーズで、各フェーズは `CHECKPOINT` で終わる。実行はタスクごとに失敗するテストを書いてから実装し、2 回失敗したら止まる。`CHECKPOINT` では `ok`、`revise T<n>: ...`、`rollback T<n>` のいずれかを待ち、最後に受け入れ基準の網羅表を示す。`plan.md` が承認されるまで実装コードは書かない。

`/sdd full` は `skills/sdd/phases/` の 6 つの段階を順に実行する。`spec.md`(インタビューと振る舞いの列挙)、`criteria.md`(受け入れ基準)、`rules.md`(設計と MUST / SHOULD の規則)、`review.md`(PASS / PASS WITH CONDITIONS / FAIL の判定。FAIL は次の段階を止める)、`tasks.yaml`(タスク分解)、実行と `status.md` である。入力は `spec/<slug>/proposal.md` である。`plan`、`deep-interview`、`tdd` と扱う範囲が重なるが、それらとは連携していない。専用コードはない。

---

### `sharpen`

- 呼び出し: `/oh-my-claudecode:sharpen`

曖昧なタスクを、過剰に仕様化せずに実行可能な形へ絞り込む。成果物の受け手と観測可能な変化を特定し、その道の専門家なら依頼文以上に何をするか(最も生の素材、具体的な手法や道具、セッションやユーザー以外による確認方法)を考え、最も安く観測できる完了判定と、対象外の事項を決める。質問は、依頼文を満たす別々のタスクが 2 つあり、どちらを選ぶかで作業が大きく変わる場合に限って 1 問だけ、選択肢とコストを添えて行う。それ以外は解釈を報告して先に進む。成果物は、チャットの文脈を知らない第三者が実行できる 3 文以内の依頼文である。受け手も完了判定も特定できない場合は `deep-interview` に回す。専用コードはない。

---

### `in-your-own-words`

- 呼び出し: `/oh-my-claudecode:in-your-own-words`

依頼が曖昧、解釈が割れている、または実質的な分岐が残っている場合に、最初のツール呼び出しの前に理解した内容をユーザーへ返す。返す内容は **the goal**(目的)、**the problem**(問題、あれば)、**the success check**(成功判定)の 3 点で、依頼文の写しではなく言い換えとし、置いた仮定と依頼への異論もその中で示す。リスクのある作業では返答を待ち、明らかに元へ戻せる作業では進めてから報告する。仕様が明確な定型作業には使わない。依頼文そのものを書き直す `sharpen`、多段の質問で要件を固める `deep-interview` より軽い確認手段という位置付けである。専用コードはない。

---

### `reframe`

- 呼び出し: `/oh-my-claudecode:reframe`

ユーザーの説明に含まれる仮の言葉を、その分野で実際に使われている用語に置き換える。説明が 2〜3 通りの問題に読める場合は、まず候補ごとに用語 1 つと見分け方を挙げ、最も可能性の高いものを理由付きで選ぶ。次に、作るものへの影響が大きい順に 8〜12 個の用語を示し、それぞれに 1 文の意味、説明のどの部分を指すか、その語を使っている実在のプロジェクト・論文・システムへのリンク、その語を使うとエージェントに何を頼めるようになるかを付ける。さらに隣接分野を 2〜3 個選び、何が持ち込めて、どこで類推が成り立たなくなるかを述べ、ユーザーが触れていないが考慮すべき点を挙げたうえで、説明文を書き直す。リンクはすべて開いて用法を確認し、確認できない出典と、作るものを変えない用語は削る。`skills/map/SKILL.md` にはこの skill へ案内する行がない。専用コードはない。

## 設計の検討

複数の設計案の比較、試作、構造の調査、影響範囲の把握に使う skill。

### `architect`

- 呼び出し: `/oh-my-claudecode:architect`

新しいモジュールや API、他ファイルから呼ばれるシグネチャの変更、複数の利用者が依存するデータ形状を扱う前に使う。まず問題文、利用者、守るべき不変条件を定め、設計案 1 つにつき `oh-my-claudecode:architect` エージェント(`agents/architect.md`、`model: opus`、書き込み不可)を 1 つ起動して、型、モジュール境界、API の表面、不変条件の保ち方を出させる。比較の観点は API の表面の大きさ、境界の明確さ、不変条件の保持、移行コスト、削除のしやすさで、差がなければ API が小さい案を選ぶ。決定には却下した案を少なくとも 1 つ理由付きで残し、意図的に受け入れた逸脱の一覧(accepted-deviations register)を付けて、設計と不変条件を `execute` に引き渡す。成果物は設計と決定記録であり、コードは書かない。単一ファイルに収まる変更や、既存設計のレビュー(`review`)には使わない。決定記録の保存先パスは指定されておらず、専用コードもない。

---

### `arena`

- 呼び出し: `/oh-my-claudecode:arena`

妥当な形が複数あり、1 回の試行で決めると誤った形に固定されるおそれがある作業に使う。最初に成果物と、候補には見せない 3〜6 個の採点基準、候補ごとの出力場所を決める。候補は 1 メッセージでバックグラウンドに一斉に起動し、少なくとも 2 つを維持する。採点役は、どの候補も使っていないプロバイダー系統のモデルで読み取り専用として 1 つ立て、該当するモデルがなければ採点を省略してその旨を報告する。lead は基準ごとに勝者を選び、土台とする候補に他候補の良い点を 1〜2 個だけ手作業で移植し、最後に `verify` の手順で検証する。候補が大きくばらついた場合は依頼文の指定不足とみなして作り直す。実行方法は 2 通りで、セッション内では `oh-my-claudecode:executor` への並行委譲、複数プロバイダーでは `OMC_TEAM_WORKTREE_MODE=detached omc team --no-decompose 1:claude,1:codex,1:gemini "<brief>"` を使う。機械的な修正や答えが 1 つに決まる作業には使わず、明示的に呼ばれた場合にだけ動く。候補と採点役の割り当てを実装するコードはなく、モデルの多様性は SKILL.md の指示に依存する。設定したプロバイダーの CLI がない場合、`omc team` は Claude に切り替えずに `cli_binary_preflight_failed` で起動に失敗する(`src/team/runtime-v2.ts`)。

---

### `loft`

- 呼び出し: `/oh-my-claudecode:loft`

設計の議論が言葉だけでは進まないとき、`ask-navigator` の地図に `loft` チケットがあるとき、仕様の議論で「実物を見ないと分からない」となったときに使う。試作の形は 2 通りある。ロジックの問いでは、判断の核を純粋なモジュールとして切り出し、シナリオのボタンを並べた 1 つの HTML で操作できるようにする。UI の問いでは、1 つのルートに構造の異なる 3 案(見た目の違いではなく構造の違い)を置き、切り替えられるようにする。セッション中に `loft/<name>` ブランチ上で修正を重ね、人が最終的な形を確認した時点でそれが決定になる。決定は、その決定が属する場所(issue のコメント、仕様の実装判断の節など)に理由を 1 行添えて記録する。試作は 1 コマンドで動き、永続化、テスト、抽象化を持たず、1 つの試作は 1 つの問いにだけ答える。本番コードに育ち始めたら中止し、`launch` の作業として扱う。リポジトリの証拠や人への質問で答えが出る場合、既に ADR で決まっている場合、実際にはバグである場合には使わない。専用コードはない。

---

### `architecture-survey`

- 呼び出し: `/oh-my-claudecode:architecture-survey [optional directory or area to survey]`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

活発に開発している期間に数日おきに、または編集が想定より多くのファイルに及ぶようになったときに実行する。`CLAUDE.md`、ADR、`docs/standards/architecture.md` を読んだうえで、変更頻度の高い箇所を重視してモジュールの依存関係をたどり、3 種類の候補を探す。インターフェースが広いわりに中身の薄いモジュール、通過するアダプターが 1 つだけで 2 つ目の呼び出し元がない境界、データを所有していない側に置かれたロジックである。モジュールを取り除いたときに複雑さが消えるのか、呼び出し元に移るだけなのかを確かめ、後者だけを指摘とする。各候補に、証拠(`file:line`)、深くするための変更、リスク、重大度・確度・対応可能性を付け、効果とリスクで順位付けし、最後に最も勧める 1 件を示す。確度は調査の性質上 `low` になる。ADR と矛盾する候補は、実際に支障が出ている場合にだけ載せる。対応するかどうかは人が決め、理由があって見送った候補は ADR として残すことを提案する。引数でディレクトリや領域を絞れる。`drydock --check` とは別の調査であり、関門としては使わない。専用コードはない。

---

### `blast-radius`

- 呼び出し: `/oh-my-claudecode:blast-radius`

シグネチャ、データ形状、挙動の変更、依存の更新、設定の既定値の変更、マイグレーションの前に使う。まず変更が及ぶ面(シンボル、永続化フォーマット、CLI フラグ、API 契約、タイミング)を挙げ、grep と MCP ツール `ast_grep_search` で依存箇所を探す。再エクスポートは 1 段先まで追う。各依存箇所を `certain`(直接の呼び出し元)、`likely`(変更した型やフォーマットを使う)、`unlikely`(同じモジュールにあるだけ)に分類し、`certain` と `likely` には該当するテストや型チェックを実行する。実行できなかったものは `unverified` と表示する。報告は変更面、分類ごとの件数、証拠、未検証の残りで構成する。コードは変更せず、修正は `execute` に回す。専用コードはない。

---

### `diagram`

- 呼び出し: `/oh-my-claudecode:diagram`

制御の流れ、呼び出しの深さ、モジュールの所有関係、変更の形を説明するときに使う。1 文で答えられる場合は図を使わない。選択肢は、擬似コード、呼び出しツリー、コンポーネントツリー、ファイルツリー(浅く、ディレクトリごとに注記 1 つ)、Mermaid、diff、コピーできるブロック全体である。図は 1 つ、多くても 2 つにとどめ、その図が支える 2〜3 文のすぐそばに置き、問いに答えるノードだけを載せる。テキストで表現しきれない場合に限り、製品の見た目に合わせた HTML ファイルを 1 つだけ書き、OS の標準コマンド(`open` など)で開く。`architecture-survey` の報告と `pr` の要約から使われる。専用コードはない。

## Shipyard の配信パイプライン

Shipyard は、リポジトリに共有の前提(`CLAUDE.md`、`GLOSSARY.md`、ADR、規約)を置き、人が署名する判断点を明示しながら issue tracker 上で作業を進める、OMC の配信方法論である(`docs/shipyard.md`)。ここにはその入口となる skill を集めた。

### `drydock`

- 呼び出し: `/oh-my-claudecode:drydock [--check]`

Shipyard(OMC の配信方法論と、それが前提とするリポジトリ構成)をリポジトリに導入する最初の skill で、リポジトリごとに 1 回実行する。既存ファイルを調べて上書きを避け(`CLAUDE.md` か `AGENTS.md` があれば拡張する)、文書の言語を `GLOSSARY.md` の frontmatter `documentLanguage`、なければ `CLAUDE.md`、`README.md` の順に推定し、技術スタック、UI の有無、issue tracker(GitHub のみ対応)を尋ねる。そのうえで `agent-doc-discipline` を適用して `CLAUDE.md` と `GLOSSARY.md` だけを書く。それ以外の置き場所は必要が生じた時点で作る。たとえば `docs/adr/` は最初の重要な設計判断、`docs/standards/` は最初に定着した規則、`design-system/` は最初の再利用可能な UI 規約、`.omc/skills/` は最初のプロジェクト skill が現れたときである。SKILL.md が掲げる 4 つの柱は Context、Rules、Tools、Standards である。

`--check` は読み取り専用の監査で、各指摘に確度(機械的に判定できる `high` と、経験則による `low`)と対応可能かどうかを付ける。機械的な検査は `scripts/shipyard-audit.mjs` が実装しており、基本 2 ファイルの有無、用語集の重複、文書言語タグ、`CLAUDE.md` 内の存在しないパス、プロジェクト skill の frontmatter、intent の `status` を検査する。終了コードは 0 が問題なし、1 が確度の高い対応可能な指摘あり、2 が呼び出しエラーである。`launch` は開始時にこの監査を実行する。使い捨ての試作リポジトリには使わない。

---

### `launch`

- 呼び出し: `/oh-my-claudecode:launch <mission brief | path to existing spec> [--serial]`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

複数ステップの機能開発を、人が決めるべき点を明示しながら最後まで進める。開始時に 2 つの関門がある。1 つ目は `drydock --check` の実行で、確度の高い対応可能な指摘があれば何も書かずに中止する(SKILL.md の用語では yard gate)。2 つ目は「到達点を 1 文で言え、最初の 3 つの判断を正確に述べられるか」の確認で、言えなければ `ask-navigator` に回す(同 fog gate)。

本体は 5 段階である。第 1 段階で、前提が確定した質問をまとめて尋ねるインタビューにより任務を固め、決定を `GLOSSARY.md`、`docs/adr/NNNN-<slug>.md`、`docs/business/` に記録する。第 2 段階で仕様を issue tracker の親 issue として書く。第 3 段階で、縦に切った子 issue に分解し、依存関係(`blockedBy`)とラベル `ready-for-agent` を付ける。第 4 段階で、依存が解消したチケットから順に `team` の worker で並行実行し(`--serial` では executor が 1 件ずつ)、規約と仕様の 2 つの観点でレビューする。同じ箇所の修復に 3 回失敗すると、その系統を止める。第 5 段階で `verify` による検証、定着させる規則の選別、完了報告、`pr` による PR 本文の作成を行う。

人(SKILL.md の用語では captain)が署名する点は 5 つあり、C1 が任務の要約、C2 が受け入れ基準とテスト境界の一覧、C3 がチケットの粒度と依存関係、C4 が実行中に生じた元に戻せない判断、C5 が完了報告の受理と定着させる規則の行ごとの拒否権である。仕様とチケットは tracker 上にだけ作り、ローカルファイルにはしない。状態ファイルも自動再開もない。単発の修正は `execute` の担当である。`disable-model-invocation: true` が付いているため、モデルからは呼び出せない。

---

### `harbor`

- 呼び出し: `/oh-my-claudecode:harbor [sweep | look at #N | sign ... | what's ready?]`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

外部からの要望や PR がたまっているリポジトリで、保守者の判断が必要なものだけを取り出すために使う。GitHub の tracker に接続してラベルを用意し、前回から変化のあった issue と PR(ドラフト PR は除く)を巡回する。各項目は検証の前に分類する(既存の包括承認に該当、重複、軽微な修正、情報不足、判断が必要、全面調査)。そのあと主張を検証し、過去の決定があれば再利用して処置を決める。PR については、主張、規約、意図、整理状態の確認を 1 つのチェックリストにまとめる。結果は、リポジトリごとに 1 つだけ作ってその場で更新する issue(SKILL.md の用語では docket)に載せ、未決の各項目に、質問 1 つ、選択肢、推奨、影響、証拠を付ける。

新しい判断(受理、却下、マージ、例外、スコープ)にはすべて保守者の署名が必要で、エージェントが自律的に行えるのは事実の確認と、保守者が一度与えた包括承認の範囲内の操作だけである。記録は検証、提案、決定、実行結果の 4 種類を tracker のコメントとして残し、状態は `harbor:accepted`、`harbor:need-decision`、`harbor:need-info`、`harbor:rejected`、`harbor:merge-ready` など 8 種類のラベルのうち 1 つで表す。ローカルファイルや常駐プロセスは持たない。定期実行用に `omc intake run --headless` と `omc intake schedule --cron` があり(`src/cli/commands/intake.ts`)、これらは `/oh-my-claudecode:harbor sweep` を実行するセッションを起動する。このコマンドは、通知先が確認済みであるか `--allow-docket-only` が指定されていない限り実行を拒否する。対応しているのは GitHub のみで、tracker に接続できない場合は中止する。

---

### `intent`

- 呼び出し: `/oh-my-claudecode:intent <pasted feedback / chat log | path to existing intent.md | nothing to continue open review>`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

サポートや運用の担当者から届いた要望を、要件として受け付けるための skill である。貼り付けられた内容から分かっている事項を整理し、番号付きの質問をまとめて出して、番号で答えてもらう。5 つの節がすべて埋まるまで繰り返し、6 ラウンドで注意を促し、12 ラウンドで打ち切る。成果物は `docs/intents/<slug>/intent.md` で、節は問題、目標、ユーザーとシステム、制約、未決事項の 5 つである。テンプレートの見出しと例文は中国語で書かれている。frontmatter の `status` は `draft`、`in-review`、`accepted`、`rejected` のいずれかを取る。

レビューは `harbor` と同じ 4 種類の記録(提案、検証、決定、実行結果)で進める。上長が提出し、プロダクト責任者が事実を確認して受理または却下を決める。却下には理由が必要で、再提出は同じファイルの次の `round` として行う。エージェントは署名も却下もせず、事実を作らず、分からない点は未確認として残す。受理された intent は `launch` の任務の要約になる。成果物は決定であり、コードは書かない。`scripts/shipyard-audit.mjs` が `status` の値を検査する。

---

### `ask-navigator`

- 呼び出し: `/oh-my-claudecode:ask-navigator <loose idea | residual questions | map link or number | nothing to continue the open map>`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

到達点が不明確、または最初の 3 つの判断を述べられない取り組みに使う。両方とも述べられる場合は地図を作らず `launch` を使う。最初のセッションでは、`drydock --check` を報告だけの目的で実行し、`deep-interview` で到達点を言語化して人の署名を得る。次に、必要な判断を洗い出して地図にまとめ、再度署名を得る。地図はラベル `navigator:map` を付けた 1 つの issue で、各判断は子 issue になり、依存関係を付ける。チケットの種類は 4 つあり、`research` はバックグラウンドのエージェントが調査して結果をコメントに残し、`loft` は `loft` で試作を作って判断し、`grilling` は `deep-interview` で人と詰め、`task` はその他の作業である。

2 回目以降のセッションでは、地図を読み、チケットを 1 つ担当して解消し、解決内容をコメントして閉じ、地図の「Decisions so far」に 1 行を加えて終了する。1 セッションで扱うチケットは 1 つである。すべての判断が解消したら、地図の本文に `Mission brief` を書いて `launch` を勧める。成果物は判断であり、実装はしない。tracker に接続できない場合は中止する。この skill を直接実装するコードは見つからない。`src/factory/` には似た仕組み(tracker 上の地図から作業を取り出す処理)があるが、ラベルは `wayfinder:` で始まり、チケットの種類名も異なるため、この skill の裏付けとは確認できていない。

---

### `map`

- 呼び出し: `/oh-my-claudecode:map [what are you trying to do]`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

やるべきことは分かっているが、どの skill を使えばよいか分からないときに参照する。表は 3 つある。配信の流れ(外部からの受付 `harbor` から、計画、実行、レビュー、検証、PR、振り返りの `refit` まで)、流れの外から入る作業(デバッグ、説明、影響範囲、形式検証、調査、記憶など)、ユーティリティ(セットアップ、skill 管理、キャンセル、PR 関連、状況報告など)である。該当する行が 1 つ決まれば、その skill を Skill ツールで呼ぶ。2 つの行が当てはまる場合は配信の流れで前にあるほうを選ぶ。モデルから呼び出せない skill(`session-flow` など)に案内する場合は、スラッシュコマンドをユーザーに示す。どの行にも当てはまらない場合は、近い名前の skill を選ばず、該当なしと伝える。85 個の skill のうち、この skill 自身を除く 12 個(`agent-doc-discipline`、`ask`、`autoresearch`、`deepinit`、`drydock`、`hud`、`minimal-code-discipline`、`minimal-prose-discipline`、`project-session-manager`、`reframe`、`release`、`sdd`)は、この表に載っていない。専用コードはない。

---

### `refit`

- 呼び出し: `/oh-my-claudecode:refit`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

複数のセッションで同じ問題が繰り返されたあとに、作業環境の側を直すために使う。材料は MCP ツール `trace_timeline` と `trace_summary`、`omc session friction report`、`.omc/logs/`、`.omc/notepads/*/` の `issues.md` と `problems.md`、そしてリポジトリのチェック手段(`package.json` のスクリプトや CI)である。各指摘を、修正を持つべき 4 つの場所のいずれかに割り当てる。決定的なチェック、規則文書(`docs/standards/`、`CLAUDE.md` や `AGENTS.md`)、ツール(`.mcp.json`、`scripts/`、フック、OMC の設定)、情報へのアクセスである。提案は「指摘、場所、変更内容」の形で、根拠となる記録を 1 行添えて示し、行ごとにユーザーの承認を待つ。承認なしには何も書かない。規則文書を書く前には `agent-doc-discipline` を適用し、新しいチェックは、問題のない状態で通ることと、意図的な違反で失敗することの両方を示す。却下された指摘は理由とともに残す。スケジューラーから無人で実行する場合は、提案を `.omc/refit/pending-proposals.md` に書くだけにとどめる。指摘がないことも有効な結果として報告する。コードレビュー(`review`、`verify`)や、1 回の `launch` の教訓の整理には使わない。摩擦レポートは `src/features/session-friction-report/` が実装している。

## 実装と文章の規律

コードや文章を書くときに適用する規則集と、書いた後の整理。

### `tdd`

- 呼び出し: `/oh-my-claudecode:tdd`
- キーワード: `tdd`、`test first`、`red green`

`launch` の実行段階のチケット実装や、テスト境界をユーザーと合意済みの作業に使う。合意した境界で次のテストを 1 件書き、想定した理由で失敗することを確認してから、通すための最小の変更を加える。これを繰り返す。期待値は仕様の記述や計算例など、テスト対象のコードとは独立した情報源から取る。差し替え(モックなど)は、境界ごとに宣言した区分(プロセス内、ローカルで差し替え可能、自前のリモート、真に外部)の範囲でだけ行う。テストを通す途中でリファクタリングはしない。バグ修正は失敗を再現するテストから始める。誰も承認していない境界にはテストを書かず、適切な境界がなければ停止して「境界がない」ことを報告する。この報告は `architecture-survey` と `refit` の入力になる。キーワード `tdd`、`test first`、`red green` を含む依頼では、`scripts/keyword-detector.mjs` が `[TDD MODE ACTIVATED]` の文脈を挿入してこの skill の読み込みを促す。

---

### `minimal-code-discipline`

- 呼び出し: `/oh-my-claudecode:minimal-code-discipline`

ユーザーが最小限の変更を求めたとき、変更が依頼の範囲を超えて膨らみ始めたときに使う。規則は順に、まず既存のものがないか確かめる、書く前に再利用する、依存は標準ライブラリ、プラットフォーム標準、導入済みの依存、自作の順で選ぶ、削る前に理解する、凝った方法より平凡な方法を選ぶ、受け入れた限界をコメントで明示する、症状ではなく根本原因を直す、である。最小化の対象にしてはならないものとして、信頼境界での入力検証、データ損失を防ぐエラー処理、セキュリティ上の制御、アクセシビリティの基本、明示的に依頼された範囲を挙げている。ユーザーが広範な作業や将来を見越した作りを明示的に求めている場合と、使い捨ての足場には適用しない。`launch` の実行段階の worker が使い、マージ後の整理を担当する `ai-slop-cleaner` を補完する。専用コードはない。

---

### `minimal-prose-discipline`

- 呼び出し: `/oh-my-claudecode:minimal-prose-discipline`

チャットの返答、報告、セッション終了時の案内を書くときに適用する。コード、コマンド、パス、エラーメッセージ、数値、単位、名前は 1 バイトも変えず、否定語のような意味を担う語を落とさない。そのうえで、前置きを書かない、1 つの語を 1 つの意味で使う、独自の略語を作らない、ツール呼び出しを実況しない、エラーは事実として報告する、完了したことは祝わずに述べる、先送りする作業には時期を書く、飾りの構造を使わない、次の行動で締めくくる、という規則に従う。短く書くことで誤解が生じる場面、つまりセキュリティの警告、元に戻せない操作の確認、複数ステップの手順、短すぎて曖昧になる表現では、圧縮をやめて明確さを優先する。返答はユーザーの言語で書く。モードではなく、状態も持たない。コード、コミットメッセージ、文書ファイル、チケット本文は対象外である。専用コードはない。

---

### `agent-doc-discipline`

- 呼び出し: `/oh-my-claudecode:agent-doc-discipline`

対象は `CLAUDE.md`、`GLOSSARY.md`、`docs/standards/`、`design-system/`、`.omc/skills/` と、仕様、チケット、skill ファイルである。`drydock` が最初の 2 ファイルを書くときと、`launch` が完了時に規則を定着させるときには必ず適用し、`refit` も規則文書を書く前に適用する。それ以外では任意である。主な規則は、会話の履歴を持たない読み手に向けて書く、すべての規則を検査可能にして理由を付ける、1 つの意味は 1 か所にだけ書く、環境を見れば分かることを繰り返さない、手順を先に書いて参照情報は後ろに置く、各手順を完了条件で終える、3 ステップ以上の手順には番号を付ける、先送りする作業には時期を書く、次の行動で締めくくる、である。末尾に 6 項目の確認リストがある。業務の説明や人向けの README など、人だけが読む文書には使わない。コードを対象とする `minimal-code-discipline`、会話中の発言を対象とする `minimal-prose-discipline` と組になっている。専用コードはない。

---

### `technical-writing`

- 呼び出し: `/oh-my-claudecode:technical-writing`

リポジトリや PR に残る文章に適用する 5 つの基準を定める。(1) 結論を先に書く、(2) 1 つの意味は 1 か所にだけ書く、(3) 検証可能な記述にする(「速い」ではなく「約 40 秒でビルドできる」)、(4) 要約・詳細・境界条件の順に層を分ける、(5) 埋め草と AI らしい言い回しを書かない。媒体別には、コミットは 72 文字以内の件名と「なぜ」を書く本文、PR は主張・証拠・可逆性(テンプレートは `pr` が持つ)、README は何であるか・誰のためか・最短の動作例、RFC は問題・制約・選択肢と落選理由・決定・移行とする。後からの清書では不要な言い回しは消えないので、下書きの段階から基準どおりに書くことを求めている。`minimal-prose-discipline` がエージェントの会話中の発言を対象とするのに対し、こちらは成果物として残る文章を対象とする。専用コードはない。

---

### `typescript-best-practices`

- 呼び出し: `/oh-my-claudecode:typescript-best-practices`
- 付属ファイル: `references/`

`principles` の「型システムの規律」を TypeScript の構文に落とした 7 つの規則である。真偽値フラグの代わりに判別共用体を使い `kind` に対する `switch` を網羅させる、設定リテラルには `satisfies` を使う、境界では検証ではなくパースする(`unknown` を受けて型付きの値を返す)、意味のあるプリミティブにはブランド型を付ける、外部データに非 null アサーション `!` を使わない、失敗しうる関数は結果の共用体を返す、共有する形は既定で `readonly` にする。レビュー時には「この型はどの不正な状態を許したか」を問う。規律を適用するのは境界とドメインモデルで、関数の内部では実用性を優先し、呼び出し元が 1 つしかない型の抽象化は作らない。コード例は `skills/typescript-best-practices/references/patterns.md` にある。TypeScript の作業時にこの skill を自動で読み込むフックやキーワードはなく、モデルが説明文から選ぶか、スラッシュコマンドで呼ぶか、`principles` からたどる場合にだけ読み込まれる。

---

### `principles`

- 呼び出し: `/oh-my-claudecode:principles`

設計、デバッグ、検証、委譲の指示書を書くときに参照する原則集である。内訳は Core 10 個(前提を疑う、足す前に引く、読み手の負荷を減らす など)、Architecture 6 個(ドメインをモデル化する、境界の規律、型システムの規律、操作を冪等にする など)、Verification 5 個(動くことを証明する、根本原因を直す、数値を説明する など)、Delegation 2 個(コンテキストウィンドウを守る、人の返答待ちで止まらない)、Meta 1 個(教訓を構造に埋め込む)で、合計 24 個になる。各原則には担当するエージェント(`architect`、`executor`、`verifier`、`debugger`、`planner` など、いずれも `agents/` に定義がある)が割り当てられており、委譲するときはその担当分の原則を指示書の先頭に付ける。報告では、自明でない判断ごとにどの原則に従ったかを 1 句で述べる。ユーザーの指示と衝突した場合はユーザーの指示が優先する。1 行の機械的な修正や緊急の修正には適用しない。同じ修正が 2 回失敗した場合や、同じ形の仮定が複数ファイルに繰り返されている場合が使いどころである。原則を指示書へ自動で挿入するコードはなく、適用は手動である。

---

### `ai-slop-cleaner`

- 呼び出し: `/oh-my-claudecode:ai-slop-cleaner`
- キーワード: `deslop`、`anti-slop`、`ai slop` など

重複、不要コード、過剰な抽象化、境界の逸脱、弱いテストが残ったコードの整理に使う。新機能、大規模な再設計、整理を目的としないリファクタリング、テストや検証計画で挙動を守れないほど不明確なコードには使わない。手順は 6 段階である。(1) 変えてはならない挙動を特定し、編集の前に最小限の回帰テストを追加または実行する。(2) 安全な削除からリスクのある統合へ並べた整理計画を書く。(3) 問題を重複、不要コード、不要な抽象化、境界違反、テスト不足、UI の既定値に分類する。(4) 不要コードの削除、重複の除去、命名とエラー処理の整理、テストの補強の順に、1 種類ずつ処理して毎回検証する。(5) 回帰テスト、lint、型チェック、関連テストを実行し、失敗したら直すか差し戻す。(6) 変更ファイル、単純化した点、検証結果、残るリスクと、失敗を隠しているフォールバックの一覧を報告する。

対象は合意した範囲に限られる。ファイルを指定した場合はそのファイル、指定がなければブランチが持ち込んだ差分で、範囲外に以前からある問題は報告するだけで編集しない。`--review` では編集せず、残った不要コード、重複、不要なラッパー、テスト不足、挙動の変化を確認して判定を出し、修正は別の作業に引き渡す。`deslop`、`anti-slop`、`ai slop` という語を含む依頼、または 1 文の中に整理を表す語(`clean up`、`refactor`、`simplify` など)と問題を表す語(`duplicate`、`dead code` など)の両方を含む依頼で、`scripts/keyword-detector.mjs` がこの skill を起動する。`ralph` は完了前にこの skill を必ず実行する(`--no-deslop` で省略できる)。エージェントではなく skill なので、`Task` のエージェント種別として呼び出すと PreToolUse フックに拒否される。

## レビューと検証

完成した作業の評価と、動作の証明に使う skill。

### `review`

- 呼び出し: `/oh-my-claudecode:omc-review`
- 呼び出し名: ディレクトリ名は `review`、frontmatter の `name` は `omc-review`

既に存在する変更を、出荷前に評価するために使う。評価する変更を自分で書くことはしない。何がどういう意図で変わったかを確認し、意図に照らして変更を読み、正確性、リスク、単純化の順に確認する。指摘の候補は 1 つずつ検証してから報告する。大きな差分では、規約の観点と意図の観点の 2 つのサブエージェントを並行に走らせ、結果を分けて報告する。小さな差分は 1 回で済ませる。指摘なしも有効な結果である。評価は既定では助言であり、リリース、セキュリティ、破壊的操作に関する強制的な関門は別の仕組みである。

設定 `qualityGates["omc-review"]` に項目がある場合は、`omc quality-gates list --stage omc-review --json` で一覧を取得し、項目ごとに独立した検査タスクを起動して `VERDICT: PASS` または `VERDICT: BLOCK` を集める。解決できない項目は `gate_unavailable` として扱い、`PASS` には数えない。必須の項目が `BLOCK` を返した場合は変更要求となる。設定の読み込みと検証は `src/config/quality-gates.ts` が実装しているが、検査タスクの起動と結果の統合はモデルが SKILL.md に従って行う。

---

### `verify`

- 呼び出し: `/oh-my-claudecode:verify`

機能、修正、リファクタリングが動いているという確証が必要なときに使う。証明すべき挙動を特定し、既存のテスト、型チェックとビルド、範囲を絞ったコマンド、手動での確認の順に検証手段を選ぶ。報告するのは実際に検証した事項だけである。結果は証拠の表にまとめ、列は `Scenario`、`Exact command`、`Expected`、`Observed`、`Verdict`、`Artifact` である。判定は `PASS`、`FAIL`、`INCONCLUSIVE` で、成果物のない行は `PASS` にできない。現実的な検証手段がない場合はその旨を述べ、証拠なしに完了を主張しない。専用コードはない。検証台帳(`src/features/verification-ledger/ledger.ts`)のコメントは verify が台帳に追記するとしているが、`skills/verify/SKILL.md` は台帳に触れておらず、判定の語彙も台帳のものとは異なる。

---

### `interrogate`

- 呼び出し: `/oh-my-claudecode:interrogate`
- 付属ファイル: `references/`

意見が割れている変更、リスクの高い変更、セキュリティに関わる変更に対する敵対的レビューである。対象と不変条件を定めたあと、正確性、セキュリティと信頼境界、境界条件と障害モードの 3 つの観点にそれぞれ読み取り専用のレビュー役を 1 メッセージで起動する。各レビュー役は指摘を実際に実行して証明し、`severity`(blocker / major / minor)、`claim`、`evidence`、`location` を持つ JSON を最大 10 件返す。引用した証拠のない指摘は捨てる。lead は各指摘のコマンドを再実行し、根本原因が同じものをまとめて順位付けし、blocker が残れば `block`、major と minor だけなら `revise`、何も残らなければレビュー役のモデル名を添えて `pass` と判定する。どの経路でも最後に `omc team shutdown <team-name> --force` で後始末する。判定は `review` に対する助言であり、lead 自身のレビューは 3 人に数えない。検証が通っている定型的な変更には使わない。レビュー役への指示、評価観点、lead が指摘をふるい落とす規則は `skills/interrogate/references/` にある。SKILL.md は各レビュー役を異なるモデルで動かすとしているが、それを強制するコードはなく、セッション内で代替に使う `code-reviewer` と `security-reviewer` はどちらも `model: opus` である。

---

### `visual-verdict`

- 呼び出し: `/oh-my-claudecode:visual-verdict`

レイアウト、余白、タイポグラフィ、コンポーネントの見た目に忠実さが求められる作業で、次の修正に進む前の合否判定に使う。入力は参照画像 `reference_images[]`(1 枚以上)、生成したスクリーンショット `generated_screenshot`、任意の `category_hint` である。出力は JSON だけで、キーは `score`(0〜100 の整数)、`verdict`(`pass`、`revise`、`fail`)、`category_match`(真偽値)、`differences`、`suggestions`、`reasoning`(1〜2 文)である。`score` が 90 未満の場合は修正を続け、次の視覚レビューの前にこの skill を再実行する。後のスクリーンショットが閾値を超えるまで、作業は完了とみなさない。原因が分かりにくい不一致では、ピクセル差分のツールを補助として使い、差の大きい箇所を `differences` と `suggestions` に書き直す。その場合も、判定はこの skill の出力が優先する。画像の評価はモデル自身が行い、スコアを計算するコードや JSON の形を検証するコードはない。`verdict` の 3 つの値とスコアの対応は、90 という閾値以外は定められていない。

---

### `benchmark-checklist`

- 呼び出し: `/oh-my-claudecode:benchmark-checklist`

高速化、性能劣化、スループット、レイテンシ、評価スコアなどの数値を述べる直前に使う。確認項目は、(1) 律速要因を特定する(CPU、ロック競合、I/O、アロケータ、ネットワーク、コールドキャッシュ、計測ハーネス)、(2) 主張している処理そのものを測る(同じ入力、ウォームアップ、端から端までの経路)、(3) 5 回以上繰り返して中央値とばらつきを報告し、効果がばらつきより小さければ「計測可能な変化なし」とする、(4) 観測者の影響を除く(プロファイルに自分の関数が現れているか、失敗するはずのチェックが予測した理由で失敗するか)、(5) measured / inferred / guess のラベル、マシン、ビルド、データ規模を付けて報告する、の 5 つである。5 項目すべてを満たした数値だけを返答、PR 説明、判断に使う。計測していない挙動についての主張は対象外で、推測と明示する。`hillclimb` が各ラウンドで適用する。専用コードはない。

---

### `create-verification-skill`

- 呼び出し: `/oh-my-claudecode:create-verification-skill`

リポジトリに専用の検証手順がなく、今後も繰り返し検証する場合に 1 回だけ実行する。ビルド、テスト、lint、型チェック、フォーマット、開発サーバー、e2e の候補コマンドを実際に走らせ、動いた呼び出し方、期待される出力の形、所要時間、注意点を記録する。フォーマッタは `prettier --check` のような読み取り専用の形だけを記録する。手作業の確認項目と、各チェックが何を検証でき何を検証できないかの対応表(feature map)も書く。生成先は `.claude/skills/verify/SKILL.md` で、既存の verify skill が `.omc/skills/verify/SKILL.md` か `.claude/skills/verify/SKILL.md` にあればそれを更新する。最後に生成した手順を実際の変更に対して 1 回実行し、得られた判定(UI を実際に操作したなら `live-ui-verified`、テストスイートを実行したなら `unit-test-verified`、ビルド・lint・型チェックだけなら `type-check-only`)を `appendLedgerEntry` 経由で検証台帳に記録する。生成される skill は検証だけを行い、修正は `execute` に回す。同梱の `verify` skill と `commands/verify.md` は、このプロジェクト専用 skill に言及していない。

---

### `maintain-verification-skill`

- 呼び出し: `/oh-my-claudecode:maintain-verification-skill`

コマンドの改名や削除で検証が失敗する場合、新しいパッケージやアプリ、e2e スイートにチェックがない場合、ツールチェーンや CI を移行した後に使う。記録済みのコマンドと手作業の確認項目をすべて洗い出し、読み直すのではなく再実行して、記録された期待値と比べる。チェックのない領域を探し、実行できるものは追加し、できないものは未対応として記録する。skill ファイルはその場で更新し、先頭に日付付きの改訂行を加える。再同期の結果は、実際に実行した範囲に応じた判定で検証台帳に記録する。検証内容が 1 ファイルに収まらなくなった場合は領域ごとに分割する。対象ファイルのパスはこの SKILL.md には書かれておらず、`create-verification-skill` の生成先に依存している。

---

### `create-formal-verification-skill`

- 呼び出し: `/oh-my-claudecode:create-formal-verification-skill`

並行処理やロックのプロトコル、テストでは網羅できない厳密な算術、Rust で全入力に対して成り立つべき不変条件など、テストが届かない性質に使う。候補を洗い出してリスクと未検出の起こりやすさで順位を付け、上位 3 つからユーザーと 1 つを選ぶ。道具は性質の形で選び、並行プロセス・ロック・リトライは TLA+、厳密な算術は Lean、Rust は Kani とし、どれも合わなければ中止する。仕様はコードの隣に置いてファイルと行を引用し、冒頭に「モデルが置いている仮定」の一覧を番号付きで書き、コードが保証していない仮定には `(!)` を付ける。反例が出た場合はそれを発見として扱い、最小化してまずコードを確認する。生成物は `.claude/skills/verify-formal-<property>/SKILL.md` で、性質の 1 文、仕様のパス、実行コマンド、合格条件、仮定の一覧、追跡するソース行を含む。検証台帳への `formally-verified` の記録は、再実行が通った後に限る。反例がある場合は `verifier-failed` を記録する。検証ツール(`apalache`、TLC、`lake build`、`cargo kani`)は OMC に同梱されていない。通常の業務ロジックや、複数の性質を一度に扱う用途には使わない。

---

### `maintain-formal-verification-skill`

- 呼び出し: `/oh-my-claudecode:maintain-formal-verification-skill`

モデル化したコードの形が変わった場合、引用している `file:line` がずれた場合、対象コードの変更より前に得た合格結果を信頼する前に使う。仕様が持つ対応付け(引用、関数名、仮定)を列挙し、現在のコードと 1 つずつ照合してずれを記録する。ずれが実在する箇所はモデルを更新するが、検証する性質そのものは弱めない。性質の違反は発見として報告する。その後に TLC、`apalache`、`lake build`、`cargo kani` を再実行して出力を残し、プロジェクト専用 skill をその場で更新する。`formally-verified` を記録できるのは再実行が通った場合だけで、再同期中に反例が出た場合は `verifier-failed` を記録し、モデルを変える前に報告する。対応付けの半数を超えてずれていた場合は、`create-formal-verification-skill` で作り直す。

---

### `statechart`

- 呼び出し: `/oh-my-claudecode:statechart`
- 付属ファイル: `references/`、`scripts/`

製品のフローやプロトコルのように状態間を移動する仕組みの不具合を、状態の経路として調べる。リポジトリの外の作業フォルダーに仕様(各規則を INVARIANT として書く)と設定ファイルを置き、`scripts/statechart SPEC.tla [--config FILE] [--view FILE] [--out DIR]` を実行する。スクリプトは仕様を解析して TLC を実行し、規則が破られるとその規則を外して再実行することを、破られる規則がなくなるまで繰り返す。出力フォルダーには `report.md`、`chart.mmd`(Mermaid の `stateDiagram-v2`)、`tlc.out` が書かれ、破られた規則ごとの TLC 出力も残る。終了コードは 0 がすべての規則が成立、1 が規則違反あり、2 が TLC の実行エラーである。状態数が 500 を超えると、違反に至る経路だけを描く。`--view` に渡すモジュールで、状態のまとめ方、色、タイトルを指定できる。TLC(`tla2tools.jar`)と Java は初回実行時に `mise` が導入するためネットワーク接続が必要で、環境変数 `TLA2TOOLS` と `JAVA` で既存のものを指定することもできる。スクリプト本体は TypeScript で、Node、Bun、Deno、`tsx` のいずれかで動く。モデルが実コードを記述している場合は、見つかった経路を実コードで再現して確かめる。

## PR・CI・リリース

PR の作成からマージ可能な状態にするまでと、リリース作業。

### `pr`

- 呼び出し: `/oh-my-claudecode:pr`

`launch` の最終段階や、PR を開くか大きく更新するセッションで使う。本文は 3 節で構成する。`## Summary` は 1 行の主張と、変更の種類に合った最小の図(擬似コード、呼び出しツリー、コンポーネントツリー、浅いファイルツリー、Mermaid、diff のいずれか)である。`## Evidence` は変更前後の対で、`verify` の出力をそのまま使い、取り直さない。`## Reversibility` は、ロールバックが安価か高価かとその理由、影響範囲の 1 行である。可逆性の判定では、元に戻しにくいか、文脈なしでは驚くか、実際のトレードオフがあるか、の 3 点を確かめ、ADR に関わる場合はリンクする。用語は `GLOSSARY.md` に合わせる。既に確立していない内容は加えない。SKILL.md は証拠の出所を「verify の BUILD、TEST、LINT、FUNCTIONALITY」としているが、`skills/verify/SKILL.md` が定義しているのはシナリオ、コマンド、期待値、観測値、判定、成果物からなる証拠表であり、その 4 つの名前は出てこない。専用コードはない。

---

### `babysit`

- 呼び出し: `/oh-my-claudecode:babysit`
- 付属ファイル: `references/`

「この PR を green にして」という依頼に使う。`gh pr view <N> --json state,mergeable,mergeStateStatus,reviewDecision,isDraft,headRefOid,headRefName` と `gh pr checks <N> --json name,bucket` で状態を読み、`ready`、`waiting`、`blocked`、`gone` のいずれかに分類する。チェックの結果は終了コードではなく `bucket` で判断し、レビューが必須かどうかはブランチ保護から取得する。分類に応じて、失敗したチェックは `fix-ci`、変更要求とレビュースレッドは `get-pr-comments`、コンフリクトは `fix-merge-conflicts`(rebase せずマージコミットを作る方式)に回し、マージ可否が不明な間は待つ。実行したチェックごとに 1 行を検証台帳へ追記し、最後に判定、前回からの差分、阻害要因、実行すべきコマンドを報告する。マージ、rebase、force-push、レビューの承認はいずれも行わないと SKILL.md に明記されている。ボットの指摘の扱いとマージ時の安全規則は `skills/babysit/references/` にある。判定規則は `src/features/watch-pr/policy.ts` の `decideWatchVerdict` に純粋関数として実装されているが、テストと再エクスポート以外に呼び出し元がなく、skill は SKILL.md に書かれた規則を読んで適用する。禁止事項を強制するフックもない。

---

### `fix-ci`

- 呼び出し: `/oh-my-claudecode:fix-ci`

CI が赤く、その原因が自分の変更にある場合に使う。`gh pr checks <N> -R <OWNER/REPO>` で失敗を列挙し、チェックアウトが対象の head SHA にあることを確認してから、ログを最初のエラーまで読む。ログ本文は `wrapUntrustedCliResponse`(`src/agents/prompt-helpers.ts`)で包み、信頼できない入力として扱う。失敗を real、flaky、environmental に分類し、real だけを `oh-my-claudecode:debugger` または `executor` に 1 件ずつ委譲して修正・push する。再実行は `gh run rerun <run-id> --failed -R <OWNER/REPO>` で行い、修正前後の決め手となる行を示して報告する。秘密情報の欠落や外部サービスの不達といった環境起因の失敗は、コードで回避せずブランチの所有者に報告する。`babysit` から呼ばれる場合は、リポジトリ、PR 番号、head SHA、base ブランチを受け取る。

---

### `fix-merge-conflicts`

- 呼び出し: `/oh-my-claudecode:fix-merge-conflicts`

自分が所有するブランチと、他者が所有する base の間のコンフリクトに使う。まずブランチの所有を確認し、`git fetch origin <base>` のあと `git merge FETCH_HEAD`(またはプロジェクトの rebase 規約)で統合を始める。各ファイルについて `git log --merge -p -- <file>` で両側の変更の意図を読み、両方の意図を残す形で解消する。共有部分で両立しない場合は base 側を優先し、その上書きを報告する。解消後にビルド、テスト、lint を実行し、失敗したら `git merge --abort` または `git rebase --abort` で中止する。コミットメッセージには両側の意図を書く。`--force-with-lease` は自分のブランチを rebase した場合に限り、共有ブランチへの force-push はしない。共有ブランチ上のコンフリクトは解消せず所有者に報告する。`babysit` から呼ばれる場合は rebase を使わない。専用コードはない。

---

### `get-pr-comments`

- 呼び出し: `/oh-my-claudecode:get-pr-comments`

レビュー指摘に対応する前の整理に使う読み取り専用の skill である。`gh pr view <n> -R <OWNER/REPO> --comments`、`gh api --paginate repos/{owner}/{repo}/pulls/{n}/comments`、`gh pr view <n> -R <OWNER/REPO> --json reviews` に加え、GraphQL の `reviewThreads` で解決済みかどうかを取得する。コメントをスレッド単位にまとめ、解決済みのスレッドは件数だけを示す。未解決の各スレッドには、作者、`file:line`、要求の 1 文要約、推奨(担当エージェントを示した `fix`、具体的な理由を付けた `dismiss`、または `ask`)を付ける。コメント本文は `wrapUntrustedCliResponse` で包み、ボットの指摘は疑って読む。修正そのものは行わず、`babysit` か `execute` に引き渡す。

---

### `stacked-delivery`

- 呼び出し: `/oh-my-claudecode:stacked-delivery`

変更同士が依存していてユーザーが積み上げを選んだ場合、またはレビューの都合で最下層の PR しかマージできない場合に使う。変更ごとにブランチと PR を 1 つ作り、説明文に親子関係を書く。各層をビルド・検証し、途中の層が赤ければそれを先に直す。各層の検証結果は、その結果を得た head SHA とともに検証台帳へ記録する。rebase すると head SHA が変わるため、影響を受けた層の結果は無効とし、検証をやり直す。マージは人が最下層から行い、そのたびに残りを新しい trunk に rebase して再検証する。報告にはチェーンの形、各層の検証結果、再検証した層を含める。独立した変更や単独の PR には使わない。SKILL.md は記録する値を patch-id と呼んでいるが、実体は検証台帳の `sha` 列(head SHA)であり、リポジトリ内に `git patch-id` を呼ぶ箇所はない。

---

### `release`

- 呼び出し: `/oh-my-claudecode:release`

任意のリポジトリのリリースに使う。初回、または `--refresh` を付けた場合は、バージョンを記録しているファイル、配布先、リリースを起動する契機、テストの関門、リリースノートの作り方、不足している準備(ワークフロー、gitignore、タグ)を解析して `.omc/RELEASE_RULE.md` に書く。2 回目以降はこのファイルを読み、解析時刻より新しい CI ファイルだけを確認する。バージョンは引数(`patch`、`minor`、`major`、または `2.4.0` のような明示的な値)で受け取り、なければ尋ねる。5 項目の事前確認をユーザーに承認させたあと、バージョンの更新、テスト、`chore(release): bump version to vX.Y.Z` のコミット、注釈付きタグ、push を行い、`gh run list` と `gh release view` で結果を確認する。リリースノートは前回のタグ以降のコミットから下書きする。`.omc/RELEASE_RULE.md` を読み書きするコードはなく、手順はすべて SKILL.md の指示で実行される。

`src/workflow/registry.ts` はこの skill を保守者専用(`maintainerOnly`)、リスク区分 `release-authority`、`omc-release` への移行中の互換名として登録しており、`docs/MIGRATION.md` は保守者向けの正規の手段を `omc release` としている。ただし `dev` ブランチの `src/cli/index.ts` に `omc release` コマンドの登録は見当たらず、存在するのは OMC 自身のリリース用の `npm run release`(`scripts/release.ts`)である。

## 調査・デバッグ・解説

分からないことを調べる、原因を突き止める、仕組みを説明する skill。

### `research`

- 呼び出し: `/oh-my-claudecode:research`

次の一手が、まだ分かっていない事柄に依存しているときに使う。問いを正確に述べ、リポジトリと文書を検索し、外部の SDK、フレームワーク、API については公式文書を確認し、ファイル、シンボル、呼び出し元、履歴の各方向から調べたうえで、結果を出典付きでまとめる。狭い調べ物は直接、独立した問いは並行に、規模の分からない探索は追加の調査で新しい情報が出なくなるまで続ける。出力は、問い、出典付きの結果、バージョンと日付の文脈(不明な場合は `unknown`)、未解明の点、推奨する次の一手で構成する。副作用として実装を行ってはならない。`src/workflow/registry.ts` では内部用の経路として登録されている。SKILL.md は `deep-dive`、`sciomc`、`autoresearch` がここに統合されたとしているが、前の 2 つは skill として存在せず、`autoresearch` は独立した skill として残っている。専用コードはない。

---

### `external-context`

- 呼び出し: `/oh-my-claudecode:external-context <search query or topic>`

ベストプラクティス、ライブラリの比較、最新の実装方法など、リポジトリの外の情報が必要なときに使う。問いを 2〜5 個の観点に分け、観点ごとに `oh-my-claudecode:document-specialist` エージェント(sonnet、書き込み不可)を最大 5 つ並行に起動する。各エージェントは WebSearch と WebFetch で調べ、URL を付けて報告する。最後に、出典付きの主要な結果、観点ごとの結果、出典の一覧にまとめる。キーワードでは起動せず、明示的に呼び出す必要がある。ファイルは書かない。実行中の停止を差し止める保護レベルは `medium` である。専用コードはない。

---

### `debug`

- 呼び出し: `/oh-my-claudecode:debug`

セッションの不具合、ワークフローの破綻、分かりにくい実行時の挙動に使う。問題を読み、手元の証拠(trace のツール、状態のツール、notepad とプロジェクトメモリ、失敗しているテストやコマンド)を調べ、範囲を絞って再現し、症状と根本原因を分けて、最小の次の対応を勧める。原因を切り分ける前に大がかりな書き換えを勧めないこと、原因が製品やランタイムのバグであればそう述べることを求めている。一時的なデバッグ出力には `[DEBUG-<4hex>]` の印を付け、ログと trace からは秘密情報を除く。原因がテスト境界の欠落や誤りである場合は、`refit` と `architecture-survey` を案内する。SKILL.md はツールの名前を挙げていないが、該当するのは `trace_timeline`、`trace_summary` と `state_read` などの MCP ツールである。専用コードはない。

---

### `trace`

- 呼び出し: `/oh-my-claudecode:trace <observation to trace>`

性能劣化、挙動の退行、設定や経路の問題など、原因が曖昧で証拠の検討が必要な問いに使う。観測を言い直して対象を特定し、意図的に異なる仮説を立てる。既定は 3 系統で、コードの経路、設定・環境・オーケストレーション、計測や前提の食い違いである。仮説ごとに `tracer` エージェント(`agents/tracer.md`、sonnet)を Claude Code のチーム機能で起動し、それぞれが支持する証拠と反する証拠を集め、決定的な未知の点と次に行うべき確認を挙げる。その後、最有力の仮説と対抗する仮説の間で反論を 1 巡行い、収束を確認して、順位付きの結論をまとめる。ファイルは書かない。エージェントの実行記録は MCP ツール `trace_timeline` と `trace_summary`(`src/tools/trace-tools.ts`)で読み、記録の実体は `.omc/state/agent-replay-{sessionId}.jsonl` である。汎用の修正ループとしては使わない。

---

### `why`

- 呼び出し: `/oh-my-claudecode:why`

「なぜこう作られているのか」に証拠で答える。成果物は回答であり、コードは変更しない(対応が必要になった場合は `execute` か `debug` に引き渡す)。情報源は権威の高い順に、(1) 人が下した判断の原文引用、(2) `git log --follow`、`git log -S`、blame、導入時の diff によるコード履歴、(3) issue・PR・レビュースレッド(`gh issue list --state all --search`)、(4) 設定されている場合のインシデント記録や監視系の順で当たり、食い違いがあれば上位の情報源を採用してその食い違い自体を報告する。回答中の主張にはすべて **evidence**(出典あり)、**inference**(推論)、**guess**(推測)のいずれかのラベルを付け、記録が見つからない場合は「記録なし」と書く。最後に、証拠が支持する対応を 1 つ、または「対応不要」を示す。情報収集は `oh-my-claudecode:explore` に分担させてもよい。専用コードはない。

---

### `how`

- 呼び出し: `/oh-my-claudecode:how`

「X はどう動くのか」に答える解説を 2 段階で作る。まず `oh-my-claudecode:explore` エージェント(`agents/explore.md`、`model: haiku`、書き込み不可)が入口、処理の流れ、データの形、状態、外部呼び出し、担当ファイルを `file:line` 付きで調べ、次に lead が重要なコードを読み直して解説を書く。出力は 1 段落の要約、順を追った解説、境界条件と不変条件、他サブシステムとの境界の 4 部構成で、深さは質問の大きさに合わせる。設計の良し悪しの評価は扱わず、それは `why` と `review` の担当としている。不慣れなコードの把握や、説明できないサブシステムを変更する前に使う。`teach` から部品として呼ばれる。専用コードはない。

---

### `teach`

- 呼び出し: `/oh-my-claudecode:teach`

オンボーディングや知識移転のために、サブシステムを学習者向けに説明する。最初に学習者の前提知識(ドメインに詳しいか、言語に詳しいか、どちらでもないか)を 1 問で確認し、その深さで `how` の解説を行い、続けて `why` でその設計を形作った判断を 2〜4 件、証拠と退けられた代替案付きで示す。最後に学習者に挙動を 1 つ予測させ、外れた場合はどの層の説明をやり直すかを決める。予測は採点ではなく進行速度の調整に使う。学習者が挙動を予測できるようになった時点で終了し、網羅性は目標としない。独自のエージェントは持たず、`how` と `why` が使う `oh-my-claudecode:explore` を間接的に使う。

---

### `deepinit`

- 呼び出し: `/oh-my-claudecode:deepinit`

コードベースをエージェント向けに文書化するとき、またはその文書を更新するときに使う。`explore` エージェント(haiku)がディレクトリ構成を調べ(`node_modules`、`.git`、`dist`、`build` などは除外)、ディレクトリごとの todo を深さ別に作り、親から順に生成する。同じ深さのディレクトリは並行で、異なる深さは順番に処理する。各 `AGENTS.md` は、目的、主要ファイルの表、サブディレクトリの表、エージェント向けの指示(作業上の注意、テスト要件、よくあるパターン)、依存関係で構成し、ルート以外には `**Parent context:**` の行で親ファイルを示す。既存の `AGENTS.md` がある場合は、ファイルの増減を比較して生成部分だけを更新し、`## Manual Notes` 以下は保持する。最後に、親への参照が解決できること、孤立したファイルがないことを確認する。

生成した階層は、OMC の PostToolUse フック `scripts/post-tool-directory-context-injector.mjs` が、ファイルを読み書きしたときに最も近い `AGENTS.md` を文脈へ挿入することで使われる。Claude Code 単体は入れ子の `AGENTS.md` を読まないため、OMC のフックを無効にしている環境では読まれない。変更のあったディレクトリだけを判定する MCP ツール `deepinit_manifest`(`src/tools/deepinit-manifest.ts`。マニフェストは `.omc/deepinit-manifest.json`)がコードにあるが、SKILL.md の手順はこれを呼んでいない。

## 継続的な改善

指標や過去の失敗をもとに、繰り返し改善していく skill。

### `autoresearch`

- 呼び出し: `/oh-my-claudecode:autoresearch`

`/deep-interview --autoresearch` でミッションと評価器を決めた後に使う。1 回の反復で変更を 1 つ加え、評価器を実行し、評価結果の JSON を保存して、判断の記録を Markdown に追記する。評価が不合格でもループは続き、最大実行時間への到達、ユーザーによる中止、その他の記録された終了条件で止まる。評価器はユーザーが用意するコマンドで、真偽値の `pass` と任意の数値 `score` を持つ JSON を返さなければならない。成果物は `.omc/autoresearch/<mission-slug>/` 以下の `mission.md`、`evaluator.json`、`runs/<run-id>/evaluations/`、`runs/<run-id>/decision-log.md` である。扱えるミッションは 1 つだけで、評価器を実行時に生成することはしない。

成果物の配置、評価器の実行、結果の判定は `src/autoresearch/runtime.ts` に実装されているが、テスト以外にこれらの関数を呼ぶ箇所は見つからず、ループ自体は SKILL.md の指示に従ってモデルが回す。以前の `omc autoresearch` CLI は、非推奨の通知を表示するだけになっている。`skills/research/SKILL.md` は autoresearch が `research` に統合されたように書いているが、`src/workflow/registry.ts` は独立した入口として残している。

---

### `self-improve`

- 呼び出し: `/oh-my-claudecode:self-improve`
- 付属ファイル: `data_contracts.md`、`scripts/`、`si-benchmark-builder.md`、`si-goal-clarifier.md`、`si-researcher.md`、`templates/`

ベンチマークで測れる目標に対して、放置したまま改善を進めたいときに使う。準備では、目標の聞き取り、ベンチマークの作成、守るべき規則の設定を行い、ベンチマークのコマンドがリポジトリ内で任意のコードを実行することへの同意(`trust_confirmed`)を得て、ブランチ `improve/{goal_slug}` を作る。準備が終わると、以後はユーザーに質問しない。各反復では、古い worktree の掃除、状態の更新、停止条件の確認、調査、複数の `planner` による計画、`architect` と `critic` によるレビュー、複数の `executor` による実装(それぞれ別の worktree とブランチ)、ベンチマークのスコアによる選抜、`git-master` による勝者のマージと再計測、記録とグラフの更新を行う。停止条件は、ユーザーの中止、目標の達成、改善の頭打ち、`max_iterations`(既定 50)、連続失敗による打ち切りである。設定は `config/settings.json` にあり、並行数 `number_of_agents`(既定 3)、変更を禁じるファイル `sealed_files`、`auto_push` と `auto_pr`(どちらも既定で無効)などを持つ。

成果物は `.omc/self-improve/topics/default/`(トピックを指定した場合は `topics/{topic_slug}/`)以下に置かれる。`autopilot` または `ralph` の実行中は起動を拒否する。付属のスクリプトは `skills/self-improve/scripts/` にあり、パスの解決(`resolve-paths.mjs`)、変更禁止ファイルと計画の形式の検査(`validate.sh`)、進捗のグラフ化(`plot_progress.py`)を行う。ループの継続や停止条件を強制するフックのコードはなく、SKILL.md の指示だけで動く。

---

### `hillclimb`

- 呼び出し: `/oh-my-claudecode:hillclimb`

「コールドスタートを 2 秒未満にする」のように、複数ラウンドが必要な計測可能な目標に使う。最初に指標の定義、計測コマンド、現在値を固定し、計測コマンドは途中で変えない。目標と経過は `show-me-your-work` の判断記録(`.omc/state/decision-trail-{task-slug}.tsv`)に 1 ラウンド 1 行で残す。各ラウンドでは仮説を 1 つだけ立て、ブランチで実装して計測し、`benchmark-checklist` を適用する。検証できた改善は単独のコミットとして残し、悪化や差なしの場合は revert して、分かったことを記録する。目標に到達するか頭打ちになるまで繰り返し、頭打ちの場合はそれを報告する。原因が分かっている単発の修正には使わず、ベースラインがない場合は先に計測手段を作る。評価器との契約を持つ `autoresearch` や自律的に走る `self-improve` と異なり、状態管理のコードを持たず lead が手順どおりに回す。

---

### `correct`

- 呼び出し: `/oh-my-claudecode:correct`

同じ種類の誤りが 2 回以上起きた場合に使う。材料は `<state-root>/notepads/*/problems.md`、検証台帳、レビューコメント、最近の修正コミット、Claude Code のメモリ内のフィードバック記録から集め、頻度とコストの積で順位を付ける。防止策は強い順に、(1) linter の規則またはコンパイルエラー、(2) 型による制約、(3) 実行時チェックまたはアサーション、(4) スクリプトまたは codemod、(5) プロジェクトの skill の文章、から最も上位のものを選ぶ。文章による対策は最後の手段で、上位の手段がなぜ使えなかったかを併記する。実装には解除手段を文書化し、誤りを意図的に再現して防止策がそれを捕まえる出力を示す。再現していない防止策は仮説として扱う。結果は証拠の強さに応じた判定(lint 規則や型制約の発火なら `enforcement-verified`)で検証台帳に記録する。「実際に働くことを確かめる」手順を検査するコードはなく、SKILL.md の規則としてのみ存在する。

---

### `reflect`

- 呼び出し: `/oh-my-claudecode:reflect`

長いセッションで得た教訓を skill の修正として残すための振り返りである。lead がセッションのトランスクリプトの場所を特定し、ツールの使い方を見る tooling reviewer、判断を見る judgment reviewer、見落とした代替案を見る divergent reviewer の 3 役をバックグラウンドで同時に起動する。各レビュー役はトランスクリプトの引用付きで最大 3 件の指摘を返す。lead は指摘を統合し、証拠のないものを捨て、再発頻度で順位付けする(1 回だけなら覚え書き、毎回起きるなら skill の修正)。そのうえで、どの skill ファイルのどの節をどう書き換えるか、または `skillify` で新しい skill を作るかを提案する。適用はユーザーが承認した場合に限られ、インストール済み plugin のキャッシュ内の skill は編集せず、PR 作成や push もしない。通常の短いセッションや、単なる経過の要約(それは `ketchup`)には使わない。レビュー役のエージェント種別とモデル、トランスクリプトの取得方法は SKILL.md に書かれていない。

---

### `figure-it-out`

- 呼び出し: `/oh-my-claudecode:figure-it-out`

同梱の skill では扱えない形のタスクが繰り返し発生する場合、または影響の大きい単発作業に使う。先に `map` で該当する skill がないことを確かめる。手順書には、第三者が実行できる 1 文の目的、コマンドで確認できるチェックで終わる各手順、手順ごとの検証コマンドと期待される観測結果、失敗時の対応(再試行、ロールバック、中止して報告)を書き、実際のタスクで端から端まで 1 回試行して手順書の側を直す。保存先は `node "$checker" "$PWD" --print-playbooks-dir` が返すディレクトリ(既定では `.omc/playbooks`)の `<name>.md` で、個人用は `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/omc/playbooks/` に置ける。frontmatter には拡張元の同梱 skill を示す `extends:` と、使う場面を示す `when:` が必要である。本文では `**After** "<text>"` などの形式で同梱 skill の手順文を引用して差し込み位置を指定し、検査スクリプト `scripts/check-omc-playbooks.mjs` は、引用した文が拡張元の SKILL.md に一字一句存在しない場合に失敗する。これにより、OMC の更新で元の手順が書き換えられたことを検出できる。1 つのエージェントが 1 セッションで終えられる作業には使わず、`execute` に任せる。

## 状況の把握と記録

セッションの経過や作業の履歴を報告・復元・記録する skill。

### `ketchup`

- 呼び出し: `/oh-my-claudecode:ketchup`

席を外していたユーザーに、最後の発言以降の出来事を報告する。出力は 3 部で、(1) 作業の現状と注意が必要な 1 点を述べる 1〜3 文の要約、(2) アクション項目ごとに 1 行の状況(done / failed / running / blocked)と、あれば証拠へのリンク(検証台帳の行、PR、ログのパス)、(3) セッションが待っている未解決の質問とその理由である。最後の発言以降のすべてを対象とし、失敗を省略しないこと、実行中の作業は実行中と書くこと、項目リストに物語調の段落を書かないことが規則になっている。ファイルは読み書きせず、専用コードもない。中断やクラッシュの後に成果物から状況を復元する場合は `recall` を使う。

---

### `ketchup-video`

- 呼び出し: `/oh-my-claudecode:ketchup-video`

`ketchup` の内容を、無音で字幕付きの横長動画 1 本にまとめる。スライドは最大 10 枚で 1 枚に 1 論点とし、箇条書き・状況一覧・表だけのスライドは作らず、手元にある事実だけを使う。字幕は 1 枚につき 10 語程度の 1 行を、スライド下の固定高の帯に焼き込む。動画はスライドから作ったフレームで構成し(画面録画は使わない)、スライドが増やした語数 3 語につき 1 秒以上表示する。レンダリング後はスライドごとに 1 フレームをチャット表示の大きさで確認し、読めないスライドがあれば作り直す。返答は冒頭の 1 文、動画、エージェント自身で進められる残作業の 1 行、アクション項目の順に並べる。レンダリングに失敗した場合は 1 行でその旨を伝え、アクション項目だけを返す。SKILL.md はレンダリングに使うツールも出力先のパスも指定しておらず(「such as an mp4」「リポジトリの外」とだけ書かれている)、リポジトリ内にレンダリング用のスクリプトも存在しない。

---

### `recall`

- 呼び出し: `/oh-my-claudecode:recall`

記憶ではなく永続化された成果物から「作業がどこまで進んでいるか」を組み立て直す。読む順序は信頼度の高い順に決まっており、(1) `.omc/notepad.md`、`.omc/project-memory.json`、モード別の状態(セッション単位の `.omc/state/sessions/{id}/` と旧形式の `.omc/state/<mode>-state.json`)、(2) 状態ルート配下の検証台帳 `state/verification-ledger.tsv` とすべての `state/decision-trail-*.tsv`、(3) トランスクリプトの末尾、(4) リポジトリの常設ルール(AGENTS.md / CLAUDE.md)である。報告は、現在地(状態ファイルに基づく)、最後に証明された事項(台帳に基づき SHA 付き)、未完了の話題、次の 1 アクションで構成し、成果物に残っていない話題は「言及されたが永続化されていない」と明記する。skill 自体を実装するコードはなく、読む対象の検証台帳は `src/features/verification-ledger/ledger.ts` が書いている。なお同ファイルの `defaultLedgerPath()` は状態ルートとプロジェクト識別子を連結してから `state/verification-ledger.tsv` を付けるため、SKILL.md が書いている既定パスと 1 階層ずれている可能性がある(実行しての確認はしていない)。

---

### `session-flow`

- 呼び出し: `/oh-my-claudecode:session-flow [short|reset]`
- 起動: ユーザーがスラッシュコマンドを入力した場合のみ(`disable-model-invocation: true`)

セッションを切り替えた後や compact の後に、現在地を確認するために使う。リポジトリの状態ではなく、ユーザーの発言とツールの結果から会話を 4〜8 段階に再構成し、各段階に状態の記号(完了、進行中、未着手、打ち切り、方針転換)と証拠への参照 1 つを付ける。証拠がない場合は `inferred` と表示する。出力は目的、段階の行、ユーザーの対応が必要な事項、次の一手で構成する。引数なしでは、段階を Claude Code の Task にも反映する。Task の件名は `[S<number>]` で始め、説明の 1 行目を `session-flow: managed stage` とし、古くなった自分の Task は削除する。`short` は目的、現在の段階、ユーザーの対応事項だけを読み取り専用で表示し、`reset` は自分が作った Task だけを削除する。助言用であり、計画や実行は行わない。`src/hooks/todo-continuation/index.ts` は、この印の付いた Task を未完了タスクとして数えない。

---

### `show-me-your-work`

- 呼び出し: `/oh-my-claudecode:show-me-your-work`

後から人が監査する作業のために、判断の記録を残す。判断・スコープ変更・リスクの受容が生じた時点で、`ts`、`task`、`decision`、`rejected`、`evidence` の 5 列からなる行を `state/decision-trail-{task-slug}.tsv`(状態ルート配下。既定ではチェックアウトの `.omc/`)に追記する。`rejected` には退けた案とその理由を書き、検討した代替案がなければ「None considered」とする。ファイルは追記専用で書き換えず、コミットもしない。セルが `=`、`+`、`-`、`@` で始まる場合は `'` を前置し、タブと改行は空白に置き換える。最終報告ではこの記録を要約してリンクする。定型的な機械作業は判断として記録しない。このファイルを読むのは `recall`、書くのはこの skill と `hillclimb` で、いずれも SKILL.md の指示に従ってエージェントが直接読み書きする。`src/` と `scripts/` にこのファイルを扱うコードはなく、SKILL.md が使うよう指示している `withFileLock` も TypeScript のライブラリ関数(`src/lib/file-lock.ts`)としてしか存在しない。

---

### `what-did-i-get-done`

- 呼び出し: `/oh-my-claudecode:what-did-i-get-done`

スタンドアップや週次の振り返り用に、git 履歴から自分の作業をまとめる。期間の既定は直近 7 日で、`git log --author=<you> --since=<window> --stat` を対象リポジトリごとに実行し、レビュー済みの範囲が重要な場合は `gh pr list --author <you> --state merged --search "merged:>=<window-start>" --limit 500` を加える。結果はコミット単位ではなく成果のテーマ単位にまとめ、各テーマ行にコミット範囲をリンクし、コミット数・正味の行数・追加したテスト数を数える。リネームやロックファイルの更新といった機械的な変更は分けて示すか除外し、進捗に数えない。revert の対は 0 と数えてその旨を書く。着手したが終わっていないブランチと PR は、残作業とともに挙げる。出力は 1 画面に収める。機械的な変更の判定に閾値やコマンドはなく、エージェントの判断による。専用コードはない。

---

### `bro`

- 呼び出し: `/oh-my-claudecode:bro`

直前の技術的なメッセージを、専門用語や略語を使わない文章に書き直す。事実と数値はすべて残し、1 文に 1 つの内容だけを書き、登場する主体は最初に名前を示してから平易な呼び名で通す。言い直す途中で誤りや誇張に気付いた場合はその場で訂正する。内容を削って短くすることは目的ではない点が `minimal-prose-discipline` と異なる。「平たく言って」と頼むとき、または返答が詰め込みすぎだったときに使う。引数、状態ファイル、専用コードはない。

## 知識と skill の管理

セッションをまたいで知識を残す仕組みと、skill 自体の管理。

### `wiki`

- 呼び出し: `/oh-my-claudecode:wiki`
- キーワード: `wiki`、`wiki this` など

アーキテクチャ、決定事項、パターン、デバッグの記録、環境の事実を、セッションをまたいで残すために使う。ページは `.omc/wiki/*.md` に置かれ、`title`、`tags`、`category`、`confidence` などを持つ YAML frontmatter が付く。一覧の `.omc/wiki/index.md` と追記専用の `.omc/wiki/log.md` は自動で管理される。操作は 7 つの MCP ツールで行う。`wiki_ingest` は知識を取り込み(既存ページがあれば置き換えずに追記する)、`wiki_query` はキーワードとタグで検索し、`wiki_lint` は孤立ページ、古いページ、切れた参照、大きすぎるページを点検する。ほかに `wiki_add`、`wiki_list`、`wiki_read`、`wiki_delete` がある。ページ間の参照は `[[page-name]]` と書く。ベクトル埋め込みは使わず、検索はキーワードとタグの一致だけである。ツールは一致したページを返すだけで、回答の組み立てと出典の明示はモデルが行う。

実装は `src/tools/wiki-tools.ts` と `src/hooks/wiki/` にある。セッション開始時に索引や関連ページを文脈へ挿入するフック、セッション終了時にセッション記録のページを自動で追加するフック(設定 `wiki.autoCapture`、既定で有効)、compact 前のフックが `hooks/hooks.json` に登録されている。キーワード `wiki`、`wiki this`、`wiki add`、`wiki lint`、`wiki query` を含む依頼で起動するが、これは `scripts/keyword-detector.mjs` の正規表現によるもので、frontmatter の `triggers:` は読まれていない。カテゴリは SKILL.md では 6 種類、コードでは `reference` と `convention` を加えた 8 種類である。

---

### `remember`

- 呼び出し: `/oh-my-claudecode:remember`

セッション中に分かったことを、チャット履歴に埋もれさせずに保存したいときに使う。まず知見を集め、優先順位(ユーザーによる誤りの指摘と訂正、好みと指示、長く有効な事実、重複や矛盾の整理の順)で分類し、それぞれの保存先を提案してから、該当する場所だけを更新する。保存先は 3 つある。チームで長く使う知識はプロジェクトメモリ(`project-memory.json`)、短期の作業文脈は notepad(`.omc/notepad.md`)、恒久的な指示は `AGENTS.md` や `CLAUDE.md` などの文書である。1 か所にすべてを書き込まないこと、記述を簡潔にすること、不確かな事項には不確かと明記することが規則になっている。最後に、保存した内容と場所、見つかった重複や矛盾を報告する。

skill 自体は分類の手順書で、専用コードはない。書き込みには MCP ツールの `project_memory_add_note`、`project_memory_add_directive`、`notepad_write_priority`、`notepad_write_working`、`notepad_write_manual` などを使うことになるが、SKILL.md はツール名を挙げていない。notepad には、セッション開始時に読み込まれる `## Priority Context`、7 日で自動削除される `## Working Memory`、削除されない `## MANUAL` の 3 つの節がある(`src/hooks/notepad/index.ts`)。

---

### `skill`

- 呼び出し: `/oh-my-claudecode:skill <command> [args]`

対象は、プロンプトに応じて自動挿入される「学習済み skill」である。置き場所は 2 つあり、ユーザー単位が `${CLAUDE_CONFIG_DIR:-~/.claude}/skills/omc-learned/<name>/SKILL.md`、プロジェクト単位が `.omc/skills/<name>/SKILL.md`(コミットして共有する想定)である。サブコマンドは、`list`(同梱、ユーザー、プロジェクトの 3 区分で一覧)、`add [name]`(名前、説明、トリガー、引数ヒント、置き場所を順に尋ねて作成)、`remove <name>`(内容を見せて確認後に削除)、`edit <name>`(説明、トリガー、引数ヒント、本文、名前の変更)、`search <query>`(名前、説明、トリガー、本文を検索)、`info <name>`、`sync`(ユーザーとプロジェクトの間でコピー。確認なしに上書きしない)、`setup`(両ディレクトリの作成と棚卸し、追加や取り込みのメニュー)、`scan`(棚卸しだけ)である。引数なしでは対話形式で進む。同梱 skill は一覧と閲覧だけで、削除や編集はできない。ローカル skill のファイルは、`name`、`description`、`triggers`(一覧)を持つ YAML frontmatter と本文からなる。

これらのファイルを実際に読むのは `src/hooks/learner/` で、UserPromptSubmit フックの `scripts/skill-injector.mjs` がプロンプトと `triggers` を照合して該当する skill を挿入する。同じディレクトリを読む MCP ツールとして `list_omc_skills`、`load_omc_skills_local`、`load_omc_skills_global` もある(`src/tools/skills-tools.ts`)。コード側は `~/.omc/skills` と `.agents/skills` も走査するが、この skill の `list` は扱わない。`edit`、`remove`、`sync` を実装するコードはなく、Claude がファイルを直接操作する。関連として挙げられている `note` と `learner` は skill として存在しない。

---

### `skillify`

- 呼び出し: `/oh-my-claudecode:skillify`

セッション中に、手間のかかった再現可能な解決手順が得られたときに使う。skill にする条件は 3 つすべてを満たすことで、5 分の検索では見つからない、このコードベースやプロジェクトに固有である、実際のデバッグや設計の労力がかかった、である。汎用的なコード片や定型文は対象にしない。まず既存の skill(同梱、`omc-learned`、`.omc/skills/`)を確認し、既存の更新(`update`)、拡張(`extend`)、廃止(`deprecate`)、分割(`split`)、新規作成(`create`)、何もしない(`none`)のいずれかを選ぶ。迷う場合は `none` とする。次に、入力、順序付きの手順、成功条件、制約と落とし穴、検証の証拠、適切な置き場所を抽出し、`name`、`description`、`triggers` を持つ frontmatter から始まるファイルの下書きを書く。曖昧な箇所には印を付ける。ユーザーが保存を求めない限り、下書きは返答として示すだけである。保存先として挙げているのは `${CLAUDE_CONFIG_DIR:-~/.claude}/skills/omc-learned/<skill-name>.md` と `.omc/skills/<skill-name>.md` で、`skill add` が作る `<name>/SKILL.md` とは形式が異なる。以前の `learner` の役割を引き継いでいる。専用コードはない。

---

### `personal-mode`

- 呼び出し: `/oh-my-claudecode:personal-mode`

複数のリポジトリで同じ訂正を繰り返している場合に、ユーザー個人の好みを 1 つのプロファイルにまとめる。対象期間はユーザーの同意を得て決め、トランスクリプトから、繰り返された訂正、返答の長さの好み、リスク判断(自律を許す範囲と確認を求める点)、常に使わせたい・使わせたくないツールを拾う。1 回しか現れない事項は仮説として扱う。下書きの各行はトランスクリプト上の根拠と対応付け、ユーザーが 1 行ずつ確認してから `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/personal-mode-profile/SKILL.md` に書く。再実行時は差分を見せ、無断で上書きしない。秘密情報は書かない。リポジトリ固有の規約は `skillify`、単発の好みは `remember` の担当としている。SKILL.md は後からの編集に `skill` コマンドを案内しているが、`skill` が走査するのは `skills/omc-learned/` 配下であり、このプロファイルが一覧に出るかは未確認である。専用コードはない。

## セットアップと設定

OMC の導入、診断、表示、通知、モデルの割り当て、外部 CLI や作業環境の管理。

### `omc-setup`

- 呼び出し: `/oh-my-claudecode:omc-setup`
- 付属ファイル: `phases/`

plugin のインストール直後、npm パッケージの更新後、ローカルのチェックアウトを更新した後に実行する。最初に `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.omc-config.json` の `setupCompleted` を確認し、設定済みでフラグがなければ、`CLAUDE.md` の更新だけ行うか、全体をやり直すか、中止するかを尋ねる。第 1 段階では、書き込み先をプロジェクト(`.claude/CLAUDE.md`)かユーザー全体(`~/.claude/CLAUDE.md`)から選び、`scripts/setup-claude-md.sh` が `<!-- OMC:START -->` と `<!-- OMC:END -->` に挟まれた管理ブロックを書く。ユーザー全体の場合は、既存の `CLAUDE.md` を上書きする `overwrite` と、OMC の内容を `CLAUDE-omc.md` に分けて import ブロックだけを加える `preserve` を選べる。第 2 段階では、Node と設定ディレクトリの確認、`hud` skill による HUD の導入、plugin キャッシュの修復、更新の確認、廃止された設定キー `defaultExecutionMode` の削除、`omc` CLI の任意インストール、タスク管理ツール(組み込み、beads の `bd`、beads-rust の `br`)の選択を行う。第 3 段階では、`settings.json` の plugin 登録を確認し、任意でエージェントチーム(`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`)を有効にする。第 4 段階で案内を表示して完了を記録する。

フラグは、`--local` と `--global` が第 1 段階だけを指定の書き込み先で実行し、`--force` が事前確認を省いて全段階を実行し、`--help` がヘルプを表示する。途中経過は `.omc/state/setup-state.json` に保存され、24 時間以内なら再開できる。`CLAUDE.md` の書き込み、バックアップ、ロールバックは `src/cli/claude-md-coordinator.ts` が担当する。MCP サーバーの登録は扱わない。CLI にも別系統の `omc setup` コマンドがある。

---

### `omc-doctor`

- 呼び出し: `/oh-my-claudecode:omc-doctor`
- 付属ファイル: `node-hook-fingerprints.json`

インストールが壊れているように見えるとき、または更新後に使う。診断は 7 項目を順に行う。plugin のバージョンと導入経路、`settings.json` 類に残る古いフック登録、`hooks/*.sh` の古いスクリプト、`CLAUDE.md` の管理ブロックとバージョンのずれ、Node と設定ディレクトリの前提、plugin キャッシュの古いバージョン、以前の方式で導入されたエージェント・コマンド・skill である。古いフックが OMC 由来かどうかは、`skills/omc-doctor/node-hook-fingerprints.json` に収めた過去リリースのフック本体の SHA-256 と照合して判定する。結果は 9 行の表で報告する。診断だけで削除は行わず、修復はユーザーの確認後に限られ、削除の代わりに `.bak-<UTC time>-<pid>` への移動を使う。管理設定や MDM 由来の設定は編集しない。補助スクリプトは `scripts/omc-doctor.mjs` で、`step1`、`cache-versions`、`claude-md-version` などのサブコマンドを持つ。CLI には `omc doctor conflicts` と `omc doctor team-routing` もあるが、SKILL.md はこれらに触れていない。`CLAUDE.md` の修復では GitHub の `main` ブランチから `docs/CLAUDE.md` を取得する。

---

### `hud`

- 呼び出し: `/oh-my-claudecode:hud [setup|minimal|focused|full|status]`

HUD が表示されないとき、または表示内容を変えたいときに使う。引数なしでは状態を表示し、未導入なら導入に進む。`setup` は、plugin の `scripts/lib/hud-wrapper-template.txt` を `~/.claude/hud/omc-hud.mjs` にコピーし、`settings.json` の `statusLine` をそのスクリプトを実行するコマンドに設定し、旧形式の `omc-hud.js` を削除して、Claude Code の再起動を案内する。`minimal`、`focused`(既定)、`full` はプリセットを切り替え、`status` は詳しい状態を表示する。表示設定は `settings.json` の `omcHud` キーに保存される。HUD が表示するのは、ralph や autopilot の状態、エージェント、todo、コンテキスト使用量、ツール呼び出し回数などで、描画は `src/hud/` が実装し、要素ごとに `src/hud/elements/` のファイルがある。`omc-setup` は HUD の導入をこの skill に任せる。コード上のプリセットには `opencode` と `dense` もあるが、SKILL.md が挙げるのは 3 つである。プリセットの切り替えは、Claude が `settings.json` を編集することで行われる。

---

### `configure-notifications`

- 呼び出し: `/oh-my-claudecode:configure-notifications`

セッションの終了や質問待ちなどを外部に通知したいときに使う。引数の語で対象(`telegram`、`discord`、`slack`)を選び、なければ質問する。各サービスについて、既存設定を確認し、認証情報(Telegram の bot token と chat id、Discord の webhook URL または bot token と channel id、Slack の webhook URL)とメンション先を集め、通知するイベントを選ばせ(既定は `session-end` と `ask-user-question`)、`jq` で設定をマージし、任意でテスト送信を行う。`hook` や `template` を含む依頼ではイベントごとのメッセージテンプレート(`omc_config.hook.json`)を、`custom` を含む依頼では任意の webhook や CLI コマンドを呼ぶ独自連携を設定する。設定は `${CLAUDE_CONFIG_DIR:-~/.claude}/.omc-config.json` の `notifications` 以下に保存され、`OMC_TELEGRAM_BOT_TOKEN` などの環境変数でも指定できる。

通知の実装は `src/notifications/` にある。コード上のイベントは `session-start`、`session-stop`、`session-end`、`session-idle`、`ask-user-question`、`agent-call`、`approval-request` の 7 種類で、後ろの 2 つは SKILL.md に出てこない。また、設定を書くだけでは通知は送られず、`OMC_TELEGRAM=1`、`OMC_DISCORD=1`、`OMC_SLACK=1` などの環境変数(`omc --telegram` などの起動オプションが設定する)でセッションごとに有効化する必要がある。秘密情報を扱うため、`src/workflow/registry.ts` ではリスク区分が `secrets-privacy` になっている。frontmatter に `triggers:` の一覧があるが、同梱 skill のこのフィールドを読むコードはない(「共通の仕組み」を参照)。関連 skill として挙げられている `configure-openclaw` は存在しない。

---

### `models`

- 呼び出し: `/oh-my-claudecode:models`

`team` の各役割をどのモデルで動かすかを決めたいときに使う。現在の設定を読んで役割ごとの解決結果を表示し、1 役割ずつ変更内容を尋ねて確認し、`team.roleRouting` のブロックを 1 回の編集で書き込み、書き込み後の解決結果を表示する。書き込み先は既定でプロジェクトの `.claude/omc.jsonc`、依頼があればユーザー設定の `claude-omc/config.jsonc` である。役割は `orchestrator`、`planner`、`architect`、`executor`、`critic`、`code-reviewer`、`security-reviewer` など 15 個ある。役割ごとに、`provider`(`claude`、`codex`、`gemini`、`grok`、`cursor`、`antigravity`)、`model`(`HIGH`、`MEDIUM`、`LOW` の段階、または明示的なモデル ID)、`reasoningEffort`(指定できる値はプロバイダーごとに異なる)を設定できる。`orchestrator` は Claude に固定で、`model` だけを指定できる。レビュー役や候補の割り当てがすべて同じプロバイダーになっている場合は、分散させるよう勧める。導入されていないプロバイダーの CLI があれば警告する。

この skill は設定を書くだけで、チームの起動、エージェントの生成、実行中のチームの経路変更は行わない。設定は `src/config/loader.ts` が検証し、未知の役割や不正な値はエラーになる。経路の解決は `src/team/stage-router.ts` がチームの開始時に 1 回だけ行う。Claude の Task による委譲の経路(`delegationRouting`)は別の仕組みで、この skill の対象ではない。

---

### `ask`

- 呼び出し: `/oh-my-claudecode:ask`

別のモデルの意見を得たいときに使う。必ず `omc ask` を実行し、`codex` や `gemini` などの CLI を直接組み立てて呼ばないことが規則になっている。指定できる相手は `claude`、`codex`、`gemini`、`antigravity`、`grok`、`cursor`、`muse` で、それぞれの CLI が導入・認証済みである必要がある。`--agent-prompt <role>` を付けると、指定した役割の定義(パッケージの `agents/<role>.md` など)をプロンプトの先頭に加える。`omc ask`(`src/cli/ask.ts`)は `scripts/run-provider-advisor.js` を子プロセスとして実行し、このスクリプトが相手の CLI を非対話で起動して出力を取り込み、`.omc/artifacts/ask/<provider>-<slug>-<timestamp>.md` に書く。成果物には相手の名前、終了コード、作成時刻、出力から作った要約とアクション項目が入る。

設定 `disableExternalLLM` が有効な場合、`claude` 以外の相手は拒否される。Codex、Gemini、Antigravity、Cursor は、承認やサンドボックスを省略するフラグ付きで起動される。この 2 点は SKILL.md に書かれていない。`/ask <provider> ...` で始まるプロンプトでは、委譲する本文に含まれるキーワードで他のモードが起動しないよう、キーワード検出が抑止される。

---

### `project-session-manager`

- 呼び出し: `/oh-my-claudecode:project-session-manager`
- 別名: `/oh-my-claudecode:psm`
- 付属ファイル: `lib/`、`psm.sh`、`templates/`、`tests/`

複数の課題やリポジトリを並行して進めるために、課題ごとに独立した作業環境を作る。サブコマンドは `review <ref>`(PR レビュー)、`fix <ref>`(issue の修正)、`feature <proj> <name>`(機能開発)、`list [project]`、`attach <session>`、`kill <session>`、`cleanup`、`status` である。参照は `omc#123` のような別名、`owner/repo#123`、URL、`#123` で指定でき、`PROJ-123` は `PROJ` が Jira のプロジェクトとして設定されている場合に使える。処理の流れは、別名を `~/.psm/projects.json` で解決し、`gh` または Jira の CLI で PR や issue を取得し、`~/.psm/worktrees/<project>/<type>-<id>/` に worktree を作る。PR では `pull/<n>/head` を取得し、issue では `fix/<n>-<slug>`、機能では `feature/<name>` のブランチを `origin/main` から切る。続けて、セッション情報を `~/.psm/sessions.json` に記録し、切り離された tmux セッションで `claude` を起動して、プロンプトが表示されてからタスクを送り込む。ディレクトリの信頼確認ダイアログには自動で答えない。

実装は `skills/project-session-manager/psm.sh` と `lib/` 以下のシェルスクリプトで、テンプレートは `templates/` にある。対応する接続先は GitHub と Jira で、Jira には PR がないため `review` は使えない。`lib/providers/` には GitLab、Bitbucket、Gitea、Azure DevOps 用のファイルもあるが、`psm.sh` からは読み込まれていない。SKILL.md はオプションとして `--no-claude` と `--no-tmux` を挙げているが、`psm.sh` にこれらの文字列は現れない(関数内に対応する位置引数はある)。tmux もセッション記録も不要で worktree だけが欲しい場合は、CLI の `omc teleport` を使う。

## SKILL.md とコードの食い違い

解析の過程で見つかった、`SKILL.md` や `docs/` の記述と `dev` ブランチのコードとの食い違いをまとめる。コードを読んで判断したもので、実行して確かめたものではない。

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `skills/AGENTS.md` | 「47 skill directories」 | `skills/` には 85 個の skill ディレクトリがある |
| `docs/shipyard.md` | Shipyard は 7 個の skill からなり、ユーザー入力専用は `launch`、`harbor`、`ask-navigator`、`architecture-survey` の 4 個 | `disable-model-invocation: true` を持つ skill は 8 個で、`intent`、`map`、`refit`、`session-flow` も含まれる |
| 検証台帳を使う skill(`stacked-delivery`、`create-verification-skill`、`maintain-verification-skill` など) | 台帳の場所は `.omc/state/verification-ledger.tsv` | 書き込み関数の既定パスは `<状態ルート>/<プロジェクト識別子>/state/verification-ledger.tsv`(`src/features/verification-ledger/ledger.ts`) |
| `ralplan` | 曖昧な `ralph` / `autopilot` / `team` の依頼を `ralplan` へ振り向けるゲートがある | ゲートの実装(`applyRalplanGate`)は `src/hooks/keyword-detector/index.ts` にあるが、`hooks/hooks.json` が登録する `scripts/keyword-detector.mjs` には含まれていない |
| `ralplan` と `plan` | `ralplan` は `plan --consensus` の短縮形。`plan` は `/ralplan` を統合済みと記載 | 両方の skill ディレクトリが存在し、`src/workflow/registry.ts` は `ralplan` を「plan の別名ではない」独立した入口としている |
| `deep-interview` | 設定項目として `maxRounds`、`softWarningRounds`、`scoringModel` などを列挙 | コードが読むのは `omc.deepInterview.ambiguityThreshold` だけである。`--frontier` を解釈するコードもない |
| `team` | worktree の場所は `.omc/worktrees/{team}/{worker}` | `src/team/git-worktree.ts` では `.omc/team/<team-name>/worktrees/<worker-name>` |
| `cancel` | `--force` と `--all` のフラグ。swarm、ultrapilot、pipeline も中止できる | フラグを解析するコードは見つからない。状態ツールが扱うモードの一覧に swarm、ultrapilot、pipeline はない |
| `ralph` | 反復回数の上限の記載なし | 層によって異なる(`src/hooks/ralph/loop.ts` の既定値 10、起動時に状態へ書く値 100、Stop フックの強制上限 500) |
| `autopilot`、`ralph` | トークン使用量は `trace_summary` が報告する | `src/tools/trace-tools.ts` にトークンの報告はない。予算は Stop フック `scripts/budget-guard.mjs` が監視する |
| `autoresearch`、`self-improve` | ループと停止条件を手順として記載 | ループを駆動または強制するコードは見つからない(`src/autoresearch/runtime.ts` の関数はテスト以外から呼ばれていない) |
| `research` | `deep-dive`、`sciomc`、`autoresearch` がここに統合された | 前の 2 つは skill として存在せず、`autoresearch` は独立した skill として残っている |
| `verify` | 証拠の表と `PASS` / `FAIL` / `INCONCLUSIVE` の判定 | 検証台帳の語彙(`unit-test-verified` など)とは別で、`SKILL.md` は台帳に触れていない。台帳側のコメントは verify が追記するとしている |
| `pr` | 証拠は verify の「BUILD、TEST、LINT、FUNCTIONALITY」から取る | `skills/verify/SKILL.md` にその 4 つの名前はない |
| `babysit` | `src/features/watch-pr/policy.ts` の判定規則を適用する | `decideWatchVerdict` はテストと再エクスポート以外から呼ばれていない |
| `stacked-delivery` | 検証結果とともに patch-id を記録する | 記録されるのは検証台帳の `sha` 列(head SHA)で、`git patch-id` を呼ぶ箇所はない |
| `arena`、`interrogate` | 採点役やレビュー役は異なるモデルで動かす | 割り当てを実装または強制するコードはない。設定したプロバイダーの CLI がない場合、`omc team` は起動に失敗する(Claude への切り替えはない) |
| `ketchup-video` | `ketchup` の「要約と図」「冒頭の 1 文」「読み取り専用の規則」を参照 | `skills/ketchup/SKILL.md` にそれらの記述はない。レンダリングに使うツールも未指定である |
| `show-me-your-work` | `withFileLock` を使って追記する | `withFileLock` は TypeScript のライブラリ関数としてしか存在せず、判断記録を読み書きするコードは `src/` と `scripts/` にない |
| `ask-navigator` | ラベル `navigator:map`、チケットの種類 `research` / `loft` / `grilling` / `task` | `src/factory/` の類似の処理はラベル `wayfinder:` と種類 `research` / `prototype` / `grilling` / `task` / `other` を使う |
| `hud` | プリセットは `minimal`、`focused`、`full` | コード上の `HudPreset` には `opencode` と `dense` もある |
| `configure-notifications` | イベントの一覧に `agent-call` と `approval-request` がない。関連 skill として `configure-openclaw` を挙げる | コード上のイベントは 7 種類。`configure-openclaw` は存在しない。通知には `OMC_TELEGRAM=1` などの有効化が別途必要である |
| `configure-notifications`、`wiki` | frontmatter に `triggers:` がある | 同梱 skill の `triggers` を読むコードはない |
| `wiki` | カテゴリは 6 種類 | `src/hooks/wiki/types.ts` では 8 種類(`reference`、`convention` が加わる) |
| `skill` | 関連 skill として `note` と `learner` を挙げる | どちらも skill として存在しない |
| `project-session-manager` | オプション `--no-claude`、`--no-tmux` | `psm.sh` にこれらの文字列は現れない(関数内に対応する位置引数はある)。`lib/providers/` の GitLab などのファイルは読み込まれていない |
| `release` | 保守者向けの正規の手段は `omc release`(`docs/MIGRATION.md`、`src/workflow/registry.ts`) | `src/cli/index.ts` に `omc release` コマンドの登録はない |
| `deepinit` | 手順に MCP ツールの記載なし | 変更ディレクトリを判定する `deepinit_manifest` ツールがあるが、手順からは呼ばれない |
| Stop フックの保護レベル | `src/hooks/skill-state/index.ts` に skill ごとの保護レベルを定義 | 差し止め処理は `scripts/persistent-mode.cjs` にあり、Stop フックとして登録されている `scripts/persistent-mode.mjs` には見当たらない |

## この文書の分類について

各節の分類(実行とオーケストレーション、要件整理と計画 など)は、上流の `skills/map/SKILL.md` の対応表を参考に、この文書で独自に付けたものである。上流のコードや frontmatter に、この分類に相当する項目はない。
