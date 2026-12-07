# oh-my-claudecode 設定リファレンス

Claude Code plugin「oh-my-claudecode」(以下 OMC)が読む設定項目を、
設定ファイルと環境変数の別に網羅してまとめたものである。
各項目について、型、既定値、上書きする環境変数、その項目を読むコード、実行時に何が変わるかを、
上流リポジトリのソースコードの解析に基づいて記載する。

| 項目 | 内容 |
|---|---|
| 対象リポジトリ | https://github.com/Yeachan-Heo/oh-my-claudecode |
| ブランチ / コミット | `dev` / `8eece40`(コミット日時 2026-12-06 14:09:36 UTC、`git log` による) |
| パッケージバージョン | 5.8.9(`package.json`。npm パッケージ名は `oh-my-claude-sisyphus`) |
| 対象とした設定面 | plugin 設定 147 項目、実行時設定 121 項目(うち `omc_config.hook.json` が 7)、HUD 86 項目、その他の設定ファイル 98 項目(グローバル OMC 設定 4、MCP レジストリ 7、プロバイダーのプロファイル 86、`settings.json` の `omc` キー 1)、環境変数 620 個 |
| この文書の作成日時 | 2026-12-07 06:45:05 JST(`date` コマンドによる) |

## この文書の読み方

- 「設定面」とは、OMC が設定を読む 1 つの場所(ファイル、またはファイル内の 1 つのキー)を指す。
  設定面ごとに 1 つの章を設け、章の冒頭でファイルの場所、形式、書き込む主体、優先順位を述べ、
  続けて「全項目一覧」の表、最後に項目ごとの段落を置く。
  表はすべての葉のキー(値を持つ末端のキー)を 1 行ずつ載せる。
  段落は表と同じ順に並び、各段落はキー名で始まる。
- キーの表記はドット区切りのパスである。
  `<name>` のような山括弧は、利用者が任意の名前を入れるマップの要素を表す。
- 既定値はソースコードの値をそのまま写した。
  モデル ID のように版によって変わる値も、`dev` の `8eece40` 時点の値である。
- 表の「読み手の状態」列は、その項目を読むコードが実際に動くかどうかを次のラベルで示す。
  OMC では、設定の型や既定値は定義されていても、
  読むコードが登録済みのフックから到達しない項目が多い。
  ラベルはその区別を見えるようにするためのものである。

  | ラベル | 意味 |
  |---|---|
  | `有効` | `hooks/hooks.json` に登録されたフック、`omc` CLI のコマンド、team のランタイム、または HUD の statusline から到達するコードが読む |
  | `SDK のみ` | ライブラリの入口 `createOmcSession()`(`src/index.ts`)を通じてしか読まれない。リポジトリ内でこれを呼ぶのは `omc info` と `omc test-prompt` だけである |
  | `bridge のみ` | `src/hooks/bridge.ts` の分岐からしか読まれず、登録済みの plugin フックはその分岐に到達しない |
  | `呼び出し元なし` | 値を読む関数はあるが、その関数をテスト以外から呼ぶコードがない |
  | `プロンプトのみ` | コードは読まず、skill の `SKILL.md` がモデルに読むよう指示しているだけである |
  | `読み手なし` | `src/` と `scripts/` に読み手が見つからない(型、既定値、スキーマ、書き込み側にだけ現れる。値を別の変数へ写すだけで、その先で使うコードがない場合も含む) |
  | `手動実行のみ` | 利用者が直接実行するスクリプト(`scripts/provider/` 配下)だけが読み、フック、`omc` CLI、skill からは読まれない |
  | `表示のみ` / `保存のみ` | 値を表示する、または保存するだけで、動作は変わらない |

  読み手の探索は `dist/`、`bridge/`(ビルド済みの成果物)とテストを除いて `rg` で行った。
  動的なキーアクセスは文字列検索で見落とすことがあるため、
  `読み手なし` は「見つからない」という意味であり、
  「使われていないことが証明された」という意味ではない。
- 次のファイルは設定項目を持つが、この文書の対象から外した。
  `tools/five-hour-guard/` の設定ファイル(`OMC_FIVE_HOUR_GUARD_CONFIG` が指す JSON)は、
  plugin にも npm パッケージにも含まれない単独の Python ツールのもので、
  そのツールの `README.md` に説明がある。
  `scripts/record-pane-frames.mjs` が作る `hook-settings.json` は開発用の録画スクリプトの一時ファイルである。
  `.omc-launch-profile.json`(`omc` の起動時に生成)、`mcp-registry-state.json`、
  Codex 用の一時ディレクトリの `.omx-config.json` は OMC が自分で書く状態ファイルで、
  利用者が設定する項目ではない。
  `jev-session.mjs` が調べる `.config.json` は、
  旧形式のファイルが残っているかどうかだけを見ており、中身は読まない。
- 環境変数の章は、テスト以外のコードが `process.env` などで読む変数をすべて載せる。
  採録の規則は章の冒頭に書いた。
  利用者が設定するための変数には段落を設け、
  OMC が自分の子プロセスへ渡すための内部用の変数はサブシステムごとにまとめて説明する。
- 文書の記述(`docs/`、`SKILL.md`、コード中のコメント)とコードが食い違う箇所は、
  各章の末尾に表で示した。
  そのうち設定が効かない原因になるものを、
  文書末尾の「[文書とコードの食い違い](#文書とコードの食い違い)」に抜き出した。
  いずれもコードを読んで判断したもので、実行して確かめたものではない。

## 共通の仕組み

### 設定ファイルの一覧

OMC の設定は 1 つのファイルにまとまっておらず、読み込むコードの系統ごとに別のファイルを読む。
同じキー名(`agents`、`routing`、`team` など)が複数のファイルに現れるが、
ファイルが違えば意味も読み手も違う。

| ファイル | 場所 | 形式 | 主な読み手 | 章 |
|---|---|---|---|---|
| ユーザーの plugin 設定 | `<XDG_CONFIG_HOME または ~/.config>/claude-omc/config.jsonc`(Windows は `<APPDATA>/claude-omc/config.jsonc`) | JSONC | `loadConfig()`(`src/config/loader.ts`)と一部のフックスクリプト | [plugin 設定ファイル](#plugin-設定ファイルconfigjsonc-と-claudeomcjsonc) |
| プロジェクトの plugin 設定 | `<カレントディレクトリ>/.claude/omc.jsonc` | JSONC | 同上 | 同上 |
| 実行時設定 | `<CLAUDE_CONFIG_DIR または ~/.claude>/.omc-config.json` | JSON | セットアップ、自動更新、通知、フックスクリプト | [実行時設定ファイル](#実行時設定ファイルomc-configjson-と関連ファイル) |
| プロジェクトの実行時設定 | `<プロジェクト>/.omc/config.json` | JSON | フックスクリプト(`routing.forceInherit` など一部のキー) | 同上 |
| wiki の設定 | `<OMC の状態ルート>/.omc-config.json`(既定は `.omc/.omc-config.json`) | JSON | `src/hooks/wiki/session-hooks.ts` | 同上 |
| 通知テンプレート | `<CLAUDE_CONFIG_DIR または ~/.claude>/omc_config.hook.json`(`OMC_HOOK_CONFIG` で変更可) | JSON | `src/notifications/hook-config.ts` | 同上 |
| HUD の設定 | `<CLAUDE_CONFIG_DIR または ~/.claude>/settings.json` の `omcHud` キー | JSON | `src/hud/state.ts` | [HUD の設定](#hud-の設定settingsjson-の-omchud) |
| HUD の旧設定 | `<CLAUDE_CONFIG_DIR または ~/.claude>/.omc/hud-config.json` | JSON | 同上 | 同上 |
| deep-interview の設定 | ユーザーの `settings.json` と `<カレントディレクトリ>/.claude/settings.json` の `omc` キー | JSON | `skills/deep-interview/SKILL.md` の指示に従うモデル | [その他の設定ファイル](#その他の設定ファイル) |
| グローバル OMC 設定 | `OMC_HOME` があれば `$OMC_HOME/config.json`。なければ Linux では `<XDG_CONFIG_HOME または ~/.config>/omc/config.json`、次に `~/.omc/config.json`。macOS と Windows では `~/.omc/config.json` | JSON | code-simplifier、Stop フック | [その他の設定ファイル](#その他の設定ファイル) |
| MCP レジストリ | グローバル OMC 設定と同じ場所の `mcp-registry.json`(`OMC_MCP_REGISTRY_PATH` で変更可) | JSON | `omc setup` などが Claude Code と Codex の MCP 設定へ写す | 同上 |
| プロバイダーのプロファイル | `<XDG_CONFIG_HOME または ~/.config>/claude-omc/providers.jsonc`(`OMC_PROVIDER_PROFILES_FILE` で変更可) | JSONC | `scripts/provider/lib/profile.cjs` | 同上 |
| 環境変数 | プロセスの環境 | 文字列 | 各所 | [環境変数](#環境変数) |

ディレクトリの決め方は 2 系統ある。
plugin 設定と `providers.jsonc` は `getConfigDir()`(`src/utils/paths.ts`)で決まり、
Windows 以外では `XDG_CONFIG_HOME`、なければ `~/.config` を使う。
`CLAUDE_CONFIG_DIR` はこちらには影響しない。
実行時設定と HUD の設定は `getClaudeConfigDir()`(`src/utils/config-dir.ts`)で決まり、
`CLAUDE_CONFIG_DIR` の値(前後の空白を除き、`~` を展開し、末尾の区切り文字を 1 つ取り除く)、
なければ `~/.claude` を使う。

### 2 つの設定系統

`loadConfig()` が読むのは plugin 設定の 2 ファイルと環境変数だけで、`.omc-config.json` は読まない。
一方、セットアップ(`omc-setup` skill、`omc setup`)が書き込むのは `.omc-config.json` である。
この食い違いのため、次のことが起こる。

- `omc-setup` は team の設定(`team.ops.maxAgents` など)を `.omc-config.json` に書くが、
  これを読むコードはない。
  `omc team` が使う `team.ops.defaultAgentType` は `config.jsonc` / `.claude/omc.jsonc` からしか読まれない。
- `routing.forceInherit` は、`loadConfig()` 経由では plugin 設定から読まれるが、
  実際に動いている PreToolUse フック(`scripts/pre-tool-enforcer.mjs`)と SessionStart フック(`scripts/session-start.mjs`)は `.omc-config.json` と `.omc/config.json` から読む。
  したがって、エージェントのモデル指定を外す目的でこの値を設定するなら、
  `.omc-config.json` に書くか、環境変数 `OMC_ROUTING_FORCE_INHERIT=true` を使う必要がある。
- `.omc-config.json` の `agents.sharedMemory.enabled` は共有メモリ機能の切り替えであり、
  plugin 設定の `agents.<name>.model`(エージェントごとのモデル)とは無関係である。

### 優先順位とマージ

`loadConfig()` は、既定値、ユーザーの `config.jsonc`、プロジェクトの `.claude/omc.jsonc`、
環境変数の順に設定を重ね、後のものを優先する。
オブジェクトはキー単位で併合されるが、配列とスカラー値は後のもので丸ごと置き換わる。
ただし、モデルの環境変数(`OMC_MODEL_*` など)は既定値を作るためにしか使われないため、
ファイルに書いたモデル指定のほうが優先される。
また、フックスクリプトの多くは `loadConfig()` を通らずにファイルを直接読み、
それぞれ独自の優先順位を持つ。
`.omc-config.json` と `.omc/config.json` のどちらを優先するかも読み手ごとに異なる。
詳細は各章の冒頭で述べる。

### `routing.forceInherit` の自動有効化

ファイルや環境変数で `routing.forceInherit` を `true` にしていなくても、
`OMC_ROUTING_FORCE_INHERIT` が未設定で、
かつ `shouldAutoForceInherit()`(`src/config/models.ts`)が真を返すと、
`loadConfig()` は `forceInherit` を `true` にする。
真を返すのは、`CLAUDE_CODE_USE_BEDROCK` または `CLAUDE_CODE_USE_VERTEX` が `1` か `true` の場合、
`CLAUDE_MODEL` または `ANTHROPIC_MODEL` が Bedrock や Vertex AI のモデル ID、
あるいは Claude 以外のモデル ID(CC Switch や LiteLLM 経由など)を指す場合、
`ANTHROPIC_BASE_URL` が `anthropic.com` を含まない URL か SSRF 対策の検査で拒否される URL の場合である。
階層ごとのモデル環境変数(`OMC_MODEL_*` など)は、それだけではこの判定を起こさない。
これらの環境で Claude の階層名(`sonnet`、`opus`、`haiku`)を渡すと 400 エラーになるための措置である。
ファイルに `forceInherit: false` と書いても自動有効化は止まらず、
止めるには環境変数 `OMC_ROUTING_FORCE_INHERIT` を(値を問わず)設定する必要がある。

### 設定の誤りへの反応

ファイルがない場合はどの読み手も既定値を使い、
構文の誤りもほとんどの読み手は「ファイルがない」ものとして扱う。
値の検証があるのは plugin 設定の `team.ops`、`team.roleRouting`、`autopilot` の一部のキーだけで、
これらに不正な値があると `loadConfig()` は例外を投げる。
それ以外のキーは型の誤りも未知のキーも検証されない。
`omc config --validate` も設定ファイルのスキーマは検査しない。

## plugin 設定ファイル(`config.jsonc` と `.claude/omc.jsonc`)

OMC の plugin 設定は 2 つの JSONC ファイルに書く。
ユーザー設定は `join(getConfigDir(), "claude-omc", "config.jsonc")`、
プロジェクト設定は `join(process.cwd(), ".claude", "omc.jsonc")` で、
どちらも `loadConfig()`(`src/config/loader.ts:840-894`、パスの組み立ては `:211-218`)が読む。
`getConfigDir()`(`src/utils/paths.ts:60-65`)は、
Windows(`process.platform === 'win32'`)では `process.env.APPDATA || join(homedir(), 'AppData', 'Roaming')` を、
macOS を含むそれ以外では `process.env.XDG_CONFIG_HOME || join(homedir(), '.config')` を返す。
したがって既定のユーザー設定は、macOS と Linux では `~/.config/claude-omc/config.jsonc`、
Windows では `%APPDATA%\claude-omc\config.jsonc` である。
`XDG_CONFIG_HOME` の値は絶対パスかどうかを確かめずにそのまま使われ、
`CLAUDE_CONFIG_DIR` はこのパスに影響しない。
プロジェクト設定はカレントディレクトリ直下のファイルだけを見て、リポジトリのルートまで遡らない。
そのため、サブディレクトリで起動したセッションはルートの `.claude/omc.jsonc` を読まない(例外は後述する名前付き autopilot ワークフローの実行時処理である)。
`omc config --paths`(`src/cli/index.ts:226-235`)は解決後の 2 つのパスを表示する。
`skills/models/SKILL.md:17-24` は、`team.roleRouting` を書き込むようモデルに指示する。
同じディレクトリにある `providers.jsonc`(`scripts/provider/lib/profile.cjs:347-348` が読む別の loader で、
`XDG_CONFIG_HOME`、`$HOME/.config` の順に解決し、Windows の `APPDATA` 分岐を持たない)、
および `~/.claude/.omc-config.json` と `<cwd>/.omc/config.json` は別の設定面であり、
この節では扱わない。

優先順位は、既定値 < ユーザー設定 < プロジェクト設定 < 環境変数 である。
`loadConfig()` は呼ばれるたびに両ファイルを読み直し(loader 自体にキャッシュはない)、
`buildDefaultConfig()`(`src/config/loader.ts:45-205`)で既定値を作り、
ユーザー設定、プロジェクト設定、
`loadEnvConfig()`(`src/config/loader.ts:284-479`)の結果の順に `deepMerge`(`src/config/loader.ts:241-270`)で重ねる。
`deepMerge` はプレーンなオブジェクト同士を再帰的に併合し、
配列、スカラー、`null` は後から来た値で丸ごと置き換え、値が `undefined` のキーは無視し、
`__proto__`、`constructor`、`prototype` というキーは飛ばす。
そのため、`magicKeywords.search`、`routing.escalationKeywords`、`qualityGates` の段階ごとのリスト、
`promptPrerequisites.blockingTools` などの配列をプロジェクト設定に書くと、
ユーザー設定と既定値のリストは置き換えられ、要素の和にはならない。
`autopilot.workflows` だけは扱いが異なる。
ファイルごとに `validateAutopilotWorkflows` で検証したあと、
`composeAutopilotWorkflows`(`src/config/loader.ts:741-760`)が `{ ...userWorkflows, ...projectWorkflows }` として組み直すので、
同名のプロファイルはプロジェクト側がフィールド単位の併合なしに丸ごと置き換える。
環境変数でプロファイルを定義する手段はない。

環境変数が最優先という規則には 2 つの例外がある。
1 つ目は、`OMC_MODEL_HIGH`、`OMC_MODEL_MEDIUM`、`OMC_MODEL_LOW`、`CLAUDE_CODE_BEDROCK_*_MODEL`、
`ANTHROPIC_DEFAULT_*_MODEL` が `buildDefaultConfig()` の既定値を作るためだけに使われる(`src/config/models.ts:118-127`、`:186-208`)ことである。
ファイルに書いた `routing.tierModels.*` や `agents.<name>.model` はこれらの環境変数より優先される。
`src/config/models.ts:92` のコメントは「Environment variables (highest precedence)」と書くが、
これは既定値を決める候補の中での順位である。
全項目一覧の環境変数の列では、これらを「既定値のみ」と明記した。
2 つ目は、`loadConfig()` を通らずにファイルを直接読む処理が、
それぞれ独自の優先順位を使うことである(後述の表)。
`security.*` も `OMC_SECURITY=strict` のもとでは、ファイルの値は制限を強める方向にしか効かない。

環境変数を重ねたあと、
`loadConfig()` は `routing.forceInherit` を自動で `true` にすることがある(`src/config/loader.ts:875-884`)。
条件は、併合後の値が `true` でないこと、`OMC_ROUTING_FORCE_INHERIT` が未設定であること、
`shouldAutoForceInherit()`(`src/config/models.ts:457-492`)が真を返すことの 3 つである。
`shouldAutoForceInherit()` は、
`CLAUDE_CODE_USE_BEDROCK` か `CLAUDE_CODE_USE_VERTEX` が `1` または `true` のとき、
`CLAUDE_MODEL` か `ANTHROPIC_MODEL` が Bedrock のモデル ID、
`vertex_ai/` で始まる ID、Claude 以外の ID のいずれかのとき、
`ANTHROPIC_BASE_URL` が設定されていて SSRF 検査に通らないか `anthropic.com` を含まないときに真を返す。
判定式は `config.routing?.forceInherit !== true` なので、
ファイルに明示的に `false` と書いても自動有効化は止まらない。
止めるには `OMC_ROUTING_FORCE_INHERIT` を設定するしかない(値は何でもよく、
`"true"` 以外なら `forceInherit` は `false` になる)。
`src/config/loader.ts:869-871` のコメントは「設定ファイルか環境変数で明示した場合は自動有効化しない」と書くが、
ファイルの `false` についてはコードと合わない。
さらに、実際に登録されている PreToolUse フック(`scripts/pre-tool-enforcer.mjs:2636-2657`)と SessionStart フック(`scripts/session-start.mjs:964-976`)は、
`routing.forceInherit` をこの 2 つのファイルからではなく、
`~/.claude/.omc-config.json`(`getClaudeConfigDir()` 配下)と `<cwd>/.omc/config.json`、
および `OMC_ROUTING_FORCE_INHERIT` から読む。
`config.jsonc` や `omc.jsonc` の `routing.forceInherit` と上記の自動有効化が効くのは、
SDK と bridge の経路だけである。
`routing.forceDelegation`(`scripts/lib/force-agent-delegation-preflight.mjs:8-24`、
`:96-101`)も `.omc/config.json` のキーで、この設定面には含まれない。
また、モデルルーター(`src/features/model-routing/router.ts`)には `loadConfig().routing` が一度も渡されない。
呼び出し元(`src/features/model-routing/index.ts:106`、`router.ts:330`)はどれも設定を渡さず、
ルーターは自前の既定値で動く。

JSONC の解析は `src/utils/jsonc.ts` が行う。
先頭の UTF-8 BOM、`//` の行コメント、`/* */` のブロックコメント、
`}` または `]` の直前の末尾カンマを取り除き(`:25-27`、`:34-90`、`:97-143`)、
文字列リテラルの中身はそのまま残すので、文字列中のコメント風の文字列やカンマは消えない。
閉じていないブロックコメントは `SyntaxError('Unterminated JSONC block comment')` を投げる(`:55`)。
それ以外は `JSON.parse` に渡す(`:14-17`)ので、
単一引用符、引用符のないキー、16 進数、`NaN` は使えない。

ファイルがない場合、`loadJsoncFile` は何も出力せずに `null` を返す(`src/config/loader.ts:223-226`)。
解析に失敗した場合は `console.error("Error loading config from <path>:", error)` を出してそのファイルをないものとして扱い、
もう一方のファイルと既定値は読み込まれる(`:229-235`)。
読み込んだ値は形を検査されないまま `PluginConfig` として扱われる。
`loadConfig()` が例外を投げて中断するのは次の場合で、例外を捕捉しない呼び出し元は失敗する。
`autopilot.workflows` の検証(ファイルごとと併合後、`:695-739`)、`autopilot.execution`、
`autopilot.planning`、`autopilot.team.agentTypes` の値の検証(`:762-810`)、
`team.ops.defaultAgentType`、`team.ops.worktreeMode`、`team.ops.multiplexer`、
`team.roleRouting` の検証(`:526-636`)である。
例外を握りつぶす呼び出し元もあり、
`resolveTeamMultiplexer` は何も言わずに tmux に戻り(`src/team/tmux-session.ts:937-942`)、
`loadGuardsConfig` は既定値に戻る(`src/hooks/factcheck/config.ts:126-129`)。
このため、`team.roleRouting` が不正だと、設定した `herdr` も黙って無効になる。
警告だけで済むのは、
`delegationRouting` が `codex` または `gemini` を指している場合(`src/config/loader.ts:503-505`)と、
`OMC_TEAM_ROLE_OVERRIDES` が JSON として不正かオブジェクトでない場合(`src/config/loader.ts:826-836`)である。
それ以外はすべて検査されずに受け入れられる。
`permissions.maxBackgroundTasks` に文字列を書くといった型の誤り、
ファイルに書いた範囲外の `maxBackgroundTasks`(1〜50 の検査 `src/config/loader.ts:272-279` は環境変数にだけ働く)、
未知のトップレベルキー、`qualityGates`(検証は `omc quality-gates list` だけが行う)がこれに当たる。
`omc config --validate`(`src/cli/index.ts:240-270`)が報告するのは `ANTHROPIC_API_KEY` の欠落と、
キーのない Exa の有効化だけで、ファイルのスキーマ検査はしない。
`generateConfigSchema()`(`src/config/loader.ts:1025-1503`)は公開されている(`src/config/index.ts:13`)が、
これを書き出すコマンドや `$schema` として参照する箇所はなく、呼ぶのはテストだけである。

次の処理は `loadConfig()` を通らず、ファイルを自分で読む。
どれも JSONC の除去処理(BOM、`//`、`/* */`、末尾カンマ)を独自に実装している。
解析エラーの扱いも異なり、
`keyword-detector.mjs:1859-1866`、`agent-model-config.mjs:79-86`、`security-config.ts:97-99`、
`persistent-mode.mjs:379-381` はエラーを握りつぶしてファイルがないものとして扱う。
`workflow-profile-runtime.mjs:30` は `invalid JSONC in <path>` を投げ、
`keyword-detector.mjs:2235-2239` がそれを `[AUTOPILOT WORKFLOW ERROR] ... No autopilot state was activated.` に変える。
この実行時処理の末尾カンマ除去は、
テキスト全体への正規表現(`workflow-profile-runtime.mjs:29`、`.replace(/,(\s*[}\]])/g, '$1')`)なので、
文字列リテラル中の `,}` や `,]` も書き換えてしまう。
他の除去処理は文字列の中身を飛ばす。

| 読み手 | 読むキー | 読むファイルと順序 | 優先順位 | 環境変数 |
|---|---|---|---|---|
| `scripts/keyword-detector.mjs:1877-1890`(`loadDisabledKeywords`) | `keywordDetector.disabled` | プロジェクト、ユーザーの順 | `keywordDetector.disabled` が配列である最初のファイルが丸ごと採用される。和は取らない | 参照しない |
| `scripts/keyword-detector.mjs:1897-1929`(`loadTaskSizeDetectionConfig`) | `taskSizeDetection.*` の 4 キー | ユーザー、プロジェクトの順 | フィールドごとに、プロジェクトの値がユーザーの値を上書きする | 参照しない |
| `scripts/lib/agent-model-config.mjs:133-148`(`resolveConfiguredAgentModel`、`scripts/pre-tool-enforcer.mjs:3484` から呼ばれる) | `agents.<key>.model` | プロジェクト、ユーザーの順(`getConfigPaths(cwd)`、`scripts/lib/agent-model-config.mjs:27-32`。`cwd` はフックに渡されたディレクトリ) | そのエージェントに空でない文字列を持つ最初のファイルが採用される | 参照しない(`OMC_MODEL_*` もこれらのファイルの `routing.forceInherit` も見ない) |
| `scripts/lib/workflow-profile-runtime.mjs:30-36`(`selectWorkflowProfile`、`scripts/keyword-detector.mjs:2229` から呼ばれる) | `autopilot.workflows` | ユーザー、そしてカレントディレクトリから git のトップレベル(または `.omc-workspace` マーカー)まで遡って最も近い `.claude/omc.jsonc`(`scripts/lib/workflow-profile-runtime.mjs:34`) | `{ ...user, ...project }[name]`。プロジェクトのプロファイルがユーザーのものを置き換える | なし(環境変数はプロファイルを定義できない) |
| `src/lib/security-config.ts:83-103`(`loadSecurityFromConfigFiles`) | `security.*` | プロジェクト、ユーザーの順 | `security` オブジェクトを持つ最初のファイルが丸ごと採用され、もう一方とはフィールド単位で併合しない | `OMC_SECURITY=strict`(`:112-137`) |
| `scripts/persistent-mode.mjs:365-384`(`readSecurityConfigValue`) | `security.hardMaxIterations` | プロジェクト(`process.cwd()`)、ユーザーの順 | `security` オブジェクトを持つ最初のファイルが採用される | `OMC_SECURITY=strict`(`:358-362`) |

全項目一覧の「読み手の状態」の列は、値を読むコードにどの経路で到達できるかを示す。
`有効` は `hooks/hooks.json` に登録されたフック、`omc` CLI のコマンド、
team ランタイムのいずれかから到達できることを表す。
`SDK のみ` は、ライブラリの入口 `createOmcSession()`(`src/index.ts:299`)を通じてしか読まれないことを表す。
リポジトリ内でこれを呼ぶのは `omc info` と `omc test-prompt`(`src/cli/index.ts:695`、`:742`)だけで、
Claude Code の plugin として動くセッションはこの経路を通らない。
`bridge のみ` は、`src/hooks/bridge.ts` の `processHook` を通じてしか読まれないことを表す。
`hooks/hooks.json` のフックは bridge を直接は起動せず、
plugin のスクリプトが bridge を呼ぶのは `scripts/persistent-mode.mjs:1731-1747`(`--hook=persistent-mode`、
ralph のレビュー判定に使う)の 1 箇所だけである(plugin でないインストールでは `templates/hooks/session-end.mjs:55` の `--hook=session-end` も呼ぶ)。
したがって bridge の `keyword-detector`、`session-start`、`pre-tool-use`、`autopilot` の各ケースは、
plugin のフックからは実行されない。
`呼び出し元なし` は、値を読む関数にテスト以外の呼び出し元が `src/` と `scripts/` に見つからないことを表し、
出荷されたコードが通らない経路の奥にある読み手もこれに含めた(該当する行の段落で経路を示す)。
読み手が複数の経路にまたがるキーは、
到達しやすい順(`有効` > `SDK のみ` > `bridge のみ` > `呼び出し元なし`)で最も上の状態を付け、
他の経路は段落で述べる。
警告やチェックの表示しか起きない読み手は `有効` に数えていない。
147 個のキーの内訳は、`有効` が 59、`SDK のみ` が 15、`bridge のみ` が 19、`呼び出し元なし` が 20、
`プロンプトのみ` が 5、`読み手なし` が 27、`表示のみ` と `保存のみ` が 1 ずつである。
plugin として使う場合に実際に効くのは半分以下である。

### 全項目一覧

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `agents.omc.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 読み手なし | 対応するエージェント名がない |
| `agents.explore.model` | string | `claude-haiku-4-5`(LOW 階層の既定値) | 既定値のみ: `OMC_MODEL_LOW` > `CLAUDE_CODE_BEDROCK_HAIKU_MODEL` > `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 有効 | `explore` の呼び出しに付けるモデル |
| `agents.analyst.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `analyst` の呼び出しに付けるモデル |
| `agents.planner.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `planner` の呼び出しに付けるモデル |
| `agents.architect.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `architect` の呼び出しに付けるモデル |
| `agents.debugger.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `debugger`(別名 `build-fixer`)の呼び出しに付けるモデル |
| `agents.executor.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `executor`(別名 `deep-executor`)の呼び出しに付けるモデル |
| `agents.verifier.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `verifier` の呼び出しに付けるモデル |
| `agents.securityReviewer.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `security-reviewer` の呼び出しに付けるモデル |
| `agents.codeReviewer.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `code-reviewer`(別名 `reviewer` など)の呼び出しに付けるモデル |
| `agents.testEngineer.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `test-engineer`(別名 `tdd-guide`)の呼び出しに付けるモデル |
| `agents.designer.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `designer` の呼び出しに付けるモデル |
| `agents.writer.model` | string | `claude-haiku-4-5`(LOW 階層の既定値) | 既定値のみ: `OMC_MODEL_LOW` > `CLAUDE_CODE_BEDROCK_HAIKU_MODEL` > `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 有効 | `writer` の呼び出しに付けるモデル |
| `agents.qaTester.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `qa-tester` の呼び出しに付けるモデル |
| `agents.scientist.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `scientist` の呼び出しに付けるモデル |
| `agents.tracer.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `tracer` の呼び出しに付けるモデル |
| `agents.gitMaster.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `git-master` の呼び出しに付けるモデル |
| `agents.codeSimplifier.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `code-simplifier` の呼び出しに付けるモデル |
| `agents.critic.model` | string | `claude-opus-4-8`(HIGH 階層の既定値) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `critic`(別名 `harsh-critic`)の呼び出しに付けるモデル |
| `agents.documentSpecialist.model` | string | `claude-sonnet-5`(MEDIUM 階層の既定値) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `document-specialist`(別名 `researcher` など)の呼び出しに付けるモデル |
| `features.parallelExecution` | boolean | `true` | `OMC_PARALLEL_EXECUTION`(`"true"` のときだけ真) | 表示のみ | `omc info` が表示するだけ |
| `features.lspTools` | boolean | `true` | `OMC_LSP_TOOLS`(`"true"` のときだけ真) | SDK のみ | SDK セッションの `allowedTools` に LSP ツールを含める |
| `features.astTools` | boolean | `true` | — | SDK のみ | SDK セッションの `allowedTools` に ast-grep ツールを含める |
| `features.continuationEnforcement` | boolean | `true` | — | SDK のみ | SDK のシステムプロンプトに継続の指示を追記する |
| `features.autoContextInjection` | boolean | `true` | — | SDK のみ | SDK のシステムプロンプトに AGENTS.md と CLAUDE.md を追記する |
| `mcpServers.exa.enabled` | boolean | `{ enabled: true }` | `EXA_API_KEY`(設定すると `true` に固定) | SDK のみ | SDK セッションに Exa の MCP サーバーを登録する |
| `mcpServers.exa.apiKey` | string | — | `EXA_API_KEY` | SDK のみ | Exa サーバーに渡す API キー |
| `mcpServers.context7.enabled` | boolean | `{ enabled: true }` | — | SDK のみ | SDK セッションに Context7 の MCP サーバーを登録する |
| `companyContext.tool` | string | — | — | プロンプトのみ | skill が呼ぶ MCP ツールの完全な名前 |
| `companyContext.onError` | `"warn" \| "silent" \| "fail"` | `"warn"` | — | プロンプトのみ | ツール呼び出しが失敗したときの扱い |
| `keywordDetector.disabled` | string[] | — | —(フック全体は `OMC_SKIP_HOOKS=keyword-detector` で止まる) | 有効 | 検出から外すキーワード(skill 名) |
| `permissions.allowBash` | boolean | `true` | — | SDK のみ | SDK セッションの `allowedTools` に `Bash` を加える |
| `permissions.allowEdit` | boolean | `true` | — | SDK のみ | SDK セッションの `allowedTools` に `Edit` を加える |
| `permissions.allowWrite` | boolean | `true` | — | SDK のみ | SDK セッションの `allowedTools` に `Write` を加える |
| `permissions.maxBackgroundTasks` | integer | `5` | `OMC_MAX_BACKGROUND_TASKS`(1〜50 の整数のときだけ採用) | SDK のみ | バックグラウンドタスクの同時実行数の上限 |
| `magicKeywords.search` | string[] | `["search", "find", "locate"]` | — | SDK のみ | search 強化の起動語 |
| `magicKeywords.analyze` | string[] | `["analyze", "investigate", "examine"]` | — | SDK のみ | analyze 強化の起動語 |
| `magicKeywords.ultrathink` | string[] | `["ultrathink", "think", "reason", "ponder"]` | — | SDK のみ | ultrathink 強化の起動語 |
| `routing.enabled` | boolean | `true` | `OMC_ROUTING_ENABLED`(`"true"` のときだけ真) | 読み手なし | モデルルーティングの有効化 |
| `routing.defaultTier` | `"LOW" \| "MEDIUM" \| "HIGH"` | `"MEDIUM"` | `OMC_ROUTING_DEFAULT_TIER`(大文字小文字を区別しない。不正な値は無視) | 読み手なし | 既定の tier |
| `routing.forceInherit` | boolean | `false` | `OMC_ROUTING_FORCE_INHERIT`(`"true"` のときだけ真。設定すると自動有効化も止まる) | SDK のみ | エージェントにセッションのモデルを継承させる |
| `routing.escalationEnabled` | boolean | `true` | `OMC_ESCALATION_ENABLED`(`"true"` のときだけ真) | 読み手なし | tier の引き上げの有効化 |
| `routing.maxEscalations` | number | `2` | — | 読み手なし | tier の引き上げ回数の上限 |
| `routing.tierModels.LOW` | string | `{ ...defaultTierModels }`(LOW は環境変数がなければ `claude-haiku-4-5`) | 既定値のみ: `OMC_MODEL_LOW` > `CLAUDE_CODE_BEDROCK_HAIKU_MODEL` > `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 有効 | `/team` で tier `LOW` になった Claude worker のモデル ID |
| `routing.tierModels.MEDIUM` | string | (MEDIUM は環境変数がなければ `claude-sonnet-5`) | 既定値のみ: `OMC_MODEL_MEDIUM` > `CLAUDE_CODE_BEDROCK_SONNET_MODEL` > `ANTHROPIC_DEFAULT_SONNET_MODEL` | 有効 | `/team` で tier `MEDIUM` になった Claude worker のモデル ID |
| `routing.tierModels.HIGH` | string | (HIGH は環境変数がなければ `claude-opus-4-8`) | 既定値のみ: `OMC_MODEL_HIGH` > `CLAUDE_CODE_BEDROCK_OPUS_MODEL` > `ANTHROPIC_DEFAULT_OPUS_MODEL` | 有効 | `/team` で tier `HIGH` になった Claude worker のモデル ID |
| `routing.agentOverrides.<agent>.tier` | `"LOW" \| "MEDIUM" \| "HIGH"` | architect/planner/critic/analyst は `HIGH`、explore/writer は `LOW` | — | 読み手なし | エージェントごとの tier |
| `routing.agentOverrides.<agent>.reason` | string | 例 `"Advisory agent requires deep reasoning"` | — | 読み手なし | その tier の理由 |
| `routing.modelAliases.haiku` | `ModelType`(`sonnet\|opus\|haiku\|fable\|inherit`) | — | `OMC_MODEL_ALIAS_HAIKU`(小文字に変換。検証なし) | 呼び出し元なし | 既定モデルが `haiku` のエージェントの置き換え先 |
| `routing.modelAliases.sonnet` | `ModelType`(`sonnet\|opus\|haiku\|fable\|inherit`) | — | `OMC_MODEL_ALIAS_SONNET`(小文字に変換。検証なし) | 呼び出し元なし | 既定モデルが `sonnet` のエージェントの置き換え先 |
| `routing.modelAliases.opus` | `ModelType`(`sonnet\|opus\|haiku\|fable\|inherit`) | — | `OMC_MODEL_ALIAS_OPUS`(小文字に変換。検証なし) | 呼び出し元なし | 既定モデルが `opus` のエージェントの置き換え先 |
| `routing.modelAliases.fable` | `ModelType`(`sonnet\|opus\|haiku\|fable\|inherit`) | — | `OMC_MODEL_ALIAS_FABLE`(小文字に変換。検証なし) | 呼び出し元なし | 既定モデルが `fable` のエージェントの置き換え先 |
| `routing.escalationKeywords` | string[] | `["critical", "production", "urgent", "security", "breaking", "architecture", "refactor", "redesign", "root cause"]` | — | 読み手なし | tier を上げる語 |
| `routing.simplificationKeywords` | string[] | `["find", "list", "show", "where", "search", "locate", "grep"]` | — | 読み手なし | tier を下げる語 |
| `externalModels.defaults.provider` | `"codex" \| "gemini" \| "antigravity"` | — | `OMC_EXTERNAL_MODELS_DEFAULT_PROVIDER`(不正な値は無視) | 保存のみ | team の状態に保存されるだけ |
| `externalModels.defaults.codexModel` | string | `BUILTIN_EXTERNAL_MODEL_DEFAULTS.codexModel`(`"gpt-5.3-codex"`) | `OMC_EXTERNAL_MODELS_DEFAULT_CODEX_MODEL` > `OMC_CODEX_DEFAULT_MODEL` | 有効 | モデル指定のない codex の `/team` worker の `--model` |
| `externalModels.defaults.geminiModel` | string | `"gemini-3.1-pro-preview"` | `OMC_EXTERNAL_MODELS_DEFAULT_GEMINI_MODEL` > `OMC_GEMINI_DEFAULT_MODEL` | 有効 | 同、gemini の worker |
| `externalModels.defaults.grokModel` | string | — | `OMC_EXTERNAL_MODELS_DEFAULT_GROK_MODEL` > `OMC_GROK_DEFAULT_MODEL` | 有効 | 同、grok の worker(空なら CLI の既定) |
| `externalModels.defaults.antigravityModel` | string | `"Gemini 3.1 Pro (High)"` | `OMC_EXTERNAL_MODELS_DEFAULT_ANTIGRAVITY_MODEL` > `OMC_ANTIGRAVITY_DEFAULT_MODEL` | 有効 | 同、antigravity の worker |
| `externalModels.defaults.cursorModel` | string | — | `OMC_EXTERNAL_MODELS_DEFAULT_CURSOR_MODEL` > `OMC_CURSOR_DEFAULT_MODEL` | 有効 | 同、cursor の worker(空なら CLI の既定) |
| `externalModels.rolePreferences.<role>.provider` | ExternalModelProvider | — | — | 読み手なし | ロールごとの外部プロバイダー |
| `externalModels.rolePreferences.<role>.model` | string | — | — | 読み手なし | ロールごとの外部モデル |
| `externalModels.taskPreferences.<task>.provider` | ExternalModelProvider | — | — | 読み手なし | タスク種別ごとの外部プロバイダー |
| `externalModels.taskPreferences.<task>.model` | string | — | — | 読み手なし | タスク種別ごとの外部モデル |
| `externalModels.fallbackPolicy.onModelFailure` | `"provider_chain" \| "cross_provider" \| "claude_only"` | `"provider_chain"` | `OMC_EXTERNAL_MODELS_FALLBACK_POLICY`(外部モデルの既定値を指定する環境変数が 1 つでもあると `"provider_chain"` に戻る) | 読み手なし | モデル失敗時の切り替え方針 |
| `externalModels.fallbackPolicy.allowCrossProvider` | boolean | `false` | — | 読み手なし | 別プロバイダーへの切り替えを許すか |
| `externalModels.fallbackPolicy.crossProviderOrder` | ExternalModelProvider[] | `["codex", "gemini"]` | — | 読み手なし | 切り替え先の順序 |
| `delegationRouting.enabled` | boolean | `false` | `OMC_DELEGATION_ROUTING_ENABLED` | 呼び出し元なし | 委譲ルーティングの有効化(非推奨) |
| `delegationRouting.defaultProvider` | `"claude" \| "codex" \| "gemini"` | `"claude"` | `OMC_DELEGATION_ROUTING_DEFAULT_PROVIDER`(claude、codex、gemini のみ) | 呼び出し元なし | 委譲先の既定。`codex`/`gemini` で非推奨の警告 |
| `delegationRouting.roles.<role>.provider` | DelegationProvider | `roles: {}` | — | 呼び出し元なし | ロールごとの委譲先。`codex`/`gemini` で非推奨の警告 |
| `delegationRouting.roles.<role>.tool` | `"Task"` | — | — | 呼び出し元なし | 委譲に使うツール |
| `delegationRouting.roles.<role>.model` | string | — | — | 呼び出し元なし | 委譲先のモデル |
| `delegationRouting.roles.<role>.agentType` | string | — | — | 呼び出し元なし | 委譲先のエージェント種別 |
| `delegationRouting.roles.<role>.fallback` | string[] | — | — | 呼び出し元なし | 委譲の代替先 |
| `team.ops.maxAgents` | integer | `ops: {}`(なし) | — | プロンプトのみ | lead モデルに示す worker 数の上限 |
| `team.ops.defaultAgentType` | TeamRoleProvider | —(実行時の既定は `DEFAULT_TEAM_CLI_AGENT_TYPE`) | — | 有効 | `N:type` を省いた `omc team` の worker 種別 |
| `team.ops.monitorIntervalMs` | integer | — | — | プロンプトのみ | lead モデルに示すタスク一覧の確認間隔 |
| `team.ops.shutdownTimeoutMs` | integer | — | — | プロンプトのみ | lead モデルに示す停止応答の待ち時間 |
| `team.ops.costMode` | `"normal" \| "downgrade"` | — | — | 読み手なし | 予約済み(未実装) |
| `team.ops.worktreeMode` | `"disabled" \| "off" \| "detached" \| "branch" \| "named"` | —(実行時は `disabled`) | `OMC_TEAM_WORKTREE_MODE`(ファイルより優先) | 有効 | worker ごとの git worktree |
| `team.ops.multiplexer` | `"tmux" \| "herdr"` | —(実行時は `tmux`) | `OMC_TEAM_MULTIPLEXER`(ファイルより優先) | 有効 | worker を tmux のペインと Herdr のタブのどちらで動かすか |
| `team.roleRouting.<role>.provider` | TeamRoleProvider | `roleRouting: {}` | `OMC_TEAM_ROLE_OVERRIDES`(JSON。ロールごとにファイルより優先) | 有効 | そのロールを担う worker の CLI |
| `team.roleRouting.<role>.model` | `HIGH\|MEDIUM\|LOW` またはモデル ID | — | `OMC_TEAM_ROLE_OVERRIDES`(JSON。ロールごとにファイルより優先) | 有効 | そのロールの worker のモデル |
| `team.roleRouting.<role>.agent` | KnownAgentName | — | `OMC_TEAM_ROLE_OVERRIDES`(JSON。ロールごとにファイルより優先) | 有効 | そのロールの worker に使うエージェントのプロンプト |
| `team.roleRouting.<role>.reasoningEffort` | string | — | `OMC_TEAM_ROLE_OVERRIDES`(JSON。ロールごとにファイルより優先) | 有効 | worker の CLI に渡す推論強度 |
| `team.roleRouting.orchestrator.model` | tier またはモデル ID | — | `OMC_TEAM_ROLE_OVERRIDES`(JSON。ロールごとにファイルより優先) | 有効 | orchestrator ロールのモデル |
| `autopilot.maxIterations` | number | — | — | 読み手なし | 反復回数の上限 |
| `autopilot.maxQaCycles` | number | — | — | 読み手なし | QA サイクルの上限 |
| `autopilot.maxValidationRounds` | number | — | — | 読み手なし | 検証ラウンドの上限 |
| `autopilot.pauseAfterExpansion` | boolean | — | — | 読み手なし | 要件展開のあとで止まる |
| `autopilot.pauseAfterPlanning` | boolean | — | — | 読み手なし | 計画のあとで止まる |
| `autopilot.skipQa` | boolean | — | — | 読み手なし | QA を省く |
| `autopilot.skipValidation` | boolean | — | — | 読み手なし | 検証を省く |
| `autopilot.planning` | `"ralplan" \| "direct" \| false` | —(パイプラインの既定は `"ralplan"`) | — | bridge のみ | team 実行時の計画段階 |
| `autopilot.execution` | `"team" \| "solo"` | `"solo"` | — | bridge のみ | 実行方式 |
| `autopilot.verification` | `false` またはオブジェクト | — | — | bridge のみ | `false` で ralph の検証段階を省く |
| `autopilot.verification.engine` | `"ralph"` | —(パイプラインの既定は `"ralph"`) | — | bridge のみ | 検証段階のエンジン |
| `autopilot.verification.maxIterations` | integer | —(パイプラインの既定は `100`) | — | bridge のみ | ralph 段階のプロンプトに書く反復上限 |
| `autopilot.qa` | boolean | —(パイプラインの既定は `true`) | — | bridge のみ | `false` で QA 段階を省く |
| `autopilot.workflows.<name>.version` | `1` | — | —(環境変数ではプロファイルを定義できない) | 有効 | プロファイルの版(必須) |
| `autopilot.workflows.<name>.stages` | AutopilotWorkflowStage[] | — | — | 有効 | `/autopilot --workflow <name>` が実行する段階の並び |
| `autopilot.team.agentTypes` | AutopilotTeamAgentType[] | — | — | bridge のみ | 実行段階のプロンプトに書く CLI worker の種別 |
| `planOutput.directory` | string | `".omc/plans"` | — | bridge のみ | autopilot の計画ファイルを置くディレクトリ |
| `planOutput.filenameTemplate` | string | `"{{name}}.md"` | — | bridge のみ | autopilot の計画ファイルの名前 |
| `qualityGates.deep-interview` | `(string \| {skill, mode?, model?})[]` | — | — | 有効 | deep-interview の最終仕様に追加するゲート |
| `qualityGates.ralplan` | `(string \| {skill, mode?, model?})[]` | — | — | 有効 | ralplan の各レビューに追加するゲート |
| `qualityGates.omc-review` | `(string \| {skill, mode?, model?})[]` | — | — | 有効 | review に追加するゲート |
| `qualityGates.<stage>[].skill` | string(要素を文字列だけで書いた場合も同じ) | — | — | 有効 | ゲートの Task が読み込む skill |
| `qualityGates.<stage>[].mode` | `"blocking" \| "advisory"` | —(省略時は `"advisory"`) | — | 有効 | BLOCK 判定で引き継ぎを止めるか |
| `qualityGates.<stage>[].model` | string | — | — | 有効 | ゲートの Task のモデル |
| `startupCodebaseMap.enabled` | boolean | `true` | — | bridge のみ | セッション開始時のコードベース地図の挿入 |
| `startupCodebaseMap.maxFiles` | number | `200` | — | bridge のみ | 地図に載せるファイル数の上限 |
| `startupCodebaseMap.maxDepth` | number | `4` | — | bridge のみ | 地図のディレクトリ深さの上限 |
| `guards.factcheck.enabled` | boolean | —(factcheck 側の既定は `false`) | — | 読み手なし | factcheck の有効化 |
| `guards.factcheck.mode` | `strict\|declared\|manual\|quick` | —(`'quick'`) | — | 呼び出し元なし | 検査モード |
| `guards.factcheck.strict_project_patterns` | string[] | —(`[]`) | — | 呼び出し元なし | strict モードにするプロジェクトのパターン |
| `guards.factcheck.forbidden_path_prefixes` | string[] | —(`['${CLAUDE_CONFIG_DIR}/plugins/cache/omc/']`) | — | 呼び出し元なし | 主張が触れてはならないパスの接頭辞 |
| `guards.factcheck.forbidden_path_substrings` | string[] | —(`['/.omc/', '.omc-config.json']`) | — | 呼び出し元なし | 主張が触れてはならないパスの部分文字列 |
| `guards.factcheck.readonly_command_prefixes` | string[] | —(`['ls ', 'cat ', 'find ', 'grep ', 'head ', 'tail ', 'stat ', 'echo ', 'wc ']`) | — | 呼び出し元なし | 禁止パス検査から外すコマンド |
| `guards.factcheck.warn_on_cwd_mismatch` | boolean | —(`true`) | — | 呼び出し元なし | 作業ディレクトリの不一致を警告 |
| `guards.factcheck.enforce_cwd_parity_in_quick` | boolean | —(`false`) | — | 呼び出し元なし | `quick` モードでも作業ディレクトリを検査 |
| `guards.factcheck.warn_on_unverified_gates` | boolean | —(`true`) | — | 呼び出し元なし | 未検証のゲートを警告 |
| `guards.factcheck.warn_on_unverified_gates_when_no_source_files` | boolean | —(`false`) | — | 呼び出し元なし | ソース変更がなくても未検証ゲートを警告 |
| `guards.sentinel.enabled` | boolean | —(sentinel 側の既定は `false`) | — | 有効 | team の成功報告前に `sentinel_stop.jsonl` を検査 |
| `guards.sentinel.readiness.min_pass_rate` | number | —(`0.60`) | — | 有効 | 合格率の下限 |
| `guards.sentinel.readiness.max_timeout_rate` | number | —(`0.10`) | — | 有効 | タイムアウト率の上限 |
| `guards.sentinel.readiness.max_warn_plus_fail_rate` | number | —(`0.40`) | — | 有効 | 警告と失敗を合わせた率の上限 |
| `guards.sentinel.readiness.min_reason_coverage_rate` | number | —(`0.95`) | — | 有効 | 理由の記載率の下限 |
| `teleport.symlinkNodeModules` | boolean | `true` | — | 有効 | `omc teleport` で `node_modules` をシンボリックリンクする |
| `taskSizeDetection.enabled` | boolean | `true` | — | 有効 | 小さなプロンプトでの重いモード抑止の主スイッチ |
| `taskSizeDetection.smallWordLimit` | number | `50` | — | 有効 | 小さいと判定する語数 |
| `taskSizeDetection.largeWordLimit` | number | `200` | — | 有効 | 大きいと判定する語数 |
| `taskSizeDetection.suppressHeavyModesForSmallTasks` | boolean | `true` | — | 有効 | 小さなプロンプトで重いモードを外す |
| `promptPrerequisites.enabled` | boolean | `true` | — | bridge のみ | 前提セクションの関門の有効化 |
| `promptPrerequisites.sectionNames.memory` | string[] | `["MÉMOIRE", "MEMOIRE", "MEMORY"]` | — | bridge のみ | memory セクションの見出しの別名 |
| `promptPrerequisites.sectionNames.skills` | string[] | `["SKILLS"]` | — | bridge のみ | skills セクションの見出しの別名 |
| `promptPrerequisites.sectionNames.verifyFirst` | string[] | `["VERIFY-FIRST", "VERIFY FIRST", "VERIFY_FIRST"]` | — | bridge のみ | verify-first セクションの見出しの別名 |
| `promptPrerequisites.sectionNames.context` | string[] | `["CONTEXT"]` | — | bridge のみ | context セクションの見出しの別名 |
| `promptPrerequisites.blockingTools` | string[] | `["Edit", "MultiEdit", "Write", "Agent", "Task"]` | — | bridge のみ | 前提が揃うまで拒否するツール |
| `promptPrerequisites.executionKeywords` | string[] | `["ralph", "autopilot"]` | — | bridge のみ | 関門を有効にするキーワード |
| `security.restrictToolPaths` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 有効 | ast-grep ツールのパスをプロジェクト内に限る |
| `security.pythonSandbox` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 有効 | python_repl をサンドボックスで起動する |
| `security.disableProjectSkills` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 読み手なし | プロジェクトの skill を無効にする |
| `security.disableAutoUpdate` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 有効 | 自動更新を止める |
| `security.hardMaxIterations` | integer >= 0 | —(`500`。strict では `200`。`0` は無制限) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 有効 | ralph と autopilot の反復回数の絶対上限 |
| `security.disableRemoteMcp` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 読み手なし | リモート MCP を無効にする |
| `security.disableExternalLLM` | boolean | —(`false`。strict では `true`) | `OMC_SECURITY=strict`(ファイルは制限を強める方向にだけ効く) | 有効 | `omc ask` と `/team` で Claude 以外のプロバイダーを拒否する |

---

### `agents`

`agents.<name>.model` を実際に使うのは、
登録済みの PreToolUse フック `scripts/pre-tool-enforcer.mjs` だけである。
`model` を指定せずに Task または Agent ツールでエージェントを呼ぶと、
フックは `scripts/lib/agent-model-config.mjs:133-148` の `resolveConfiguredAgentModel` で設定値を探し、
見つかれば `model: normalizeToCcAlias(value)` を呼び出しに加える(`scripts/pre-tool-enforcer.mjs:3479-3489`)。
探す順はプロジェクト設定、ユーザー設定で、
そのエージェントに空でない文字列を持つ最初のファイルが採用される。
フックはファイルだけを読むので、
全項目一覧の既定値(tier モデル)と環境変数 `OMC_MODEL_*` などはフックに届かない。
ファイルに値がなければフックは何も加えず、
Claude Code は `agents/*.md` の frontmatter の `model:` を使う。
値が `"inherit"` の場合と、フック自身の forceInherit 判定(`isForceInheritEnabled()`、`:2653-2657`。
`.omc-config.json` と `.omc/config.json` を読む)が真の場合も、何も加えない。
エージェント名の `oh-my-claudecode:` という接頭辞は取り除かれ(`agent-model-config.mjs:134`)、
非推奨の別名も受け付ける(`:89-125`)。
SDK の経路(`src/agents/definitions.ts:177`、`:264-269`)では、
`override.model ?? inheritModel(forceInherit) ?? 設定値 ?? agent の既定` の順で決まり(`:266`)、
既定値の列の tier モデルはこの経路でだけ使われる。

**`agents.omc.model`** は `buildDefaultConfig()` が `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)を入れるキーだが、
`omc` という名前は `AGENT_CONFIG_KEY_MAP`(`src/agents/definitions.ts:153-173`)にも `scripts/lib/agent-model-config.mjs:89-109` の対応表にもない。
`src/` と `scripts/` に読み手が見つからない。

**`agents.explore.model`** は `explore` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.LOW`(環境変数がなければ `claude-haiku-4-5`)で、
`OMC_MODEL_LOW`、`CLAUDE_CODE_BEDROCK_HAIKU_MODEL`、
`ANTHROPIC_DEFAULT_HAIKU_MODEL` の順に環境変数が既定値を決める。
`"inherit"` を書くと注入しない。

**`agents.analyst.model`** は `analyst` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(`OMC_MODEL_HIGH`、`CLAUDE_CODE_BEDROCK_OPUS_MODEL`、
`ANTHROPIC_DEFAULT_OPUS_MODEL` の順)である。

**`agents.planner.model`** は `planner` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)である。

**`agents.architect.model`** は `architect` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)である。

**`agents.debugger.model`** は `debugger` と別名 `build-fixer` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(`OMC_MODEL_MEDIUM`、
`CLAUDE_CODE_BEDROCK_SONNET_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL` の順)である。

**`agents.executor.model`** は `executor` と別名 `deep-executor` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.verifier.model`** は `verifier` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.securityReviewer.model`** は `security-reviewer` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.codeReviewer.model`** は `code-reviewer` と別名 `reviewer`、`quality-reviewer`、
`api-reviewer` などの呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)である。

**`agents.testEngineer.model`** は `test-engineer` と別名 `tdd-guide` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.designer.model`** は `designer` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.writer.model`** は `writer` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.LOW`(環境変数がなければ `claude-haiku-4-5`)である。

**`agents.qaTester.model`** は `qa-tester` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.scientist.model`** は `scientist` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.tracer.model`** は `tracer` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.gitMaster.model`** は `git-master` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

**`agents.codeSimplifier.model`** は `code-simplifier` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)である。

**`agents.critic.model`** は `critic` と別名 `harsh-critic` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.HIGH`(環境変数がなければ `claude-opus-4-8`)である。

**`agents.documentSpecialist.model`** は `document-specialist` と別名 `researcher`、`vision`、
`dependency-expert` の呼び出しに付けるモデルである。
SDK 経路の既定値は `defaultTierModels.MEDIUM`(環境変数がなければ `claude-sonnet-5`)である。

---

### `features`

`features`、`mcpServers`、`permissions`、`magicKeywords` の 4 つのブロックは、
`createOmcSession()`(`src/index.ts:299-411`)と `enhancePrompt()`(`:416-419`)だけが使う。
これは Claude Agent SDK のセッションを組み立てるライブラリ API で、
Claude Code の plugin のフックはこれらのブロックを読まない(例外は bridge の pre-tool-use ケースが読む `permissions.maxBackgroundTasks` だが、
plugin のフックはそのケースに到達しない)。
なお `createOmcSession()` は引数 `options.config` を `deepMerge` ではなく浅いスプレッドで重ねる(`src/index.ts:302-305`)ので、
そこで渡した入れ子のオブジェクトは読み込んだブロック全体を置き換える。

**`features.parallelExecution`** は、動作を変える読み手を持たない。
`omc info` が値を表示するだけである(`src/cli/index.ts:710`)。
既定値は `true`、環境変数 `OMC_PARALLEL_EXECUTION` が値 `"true"` のとき真、
それ以外の値のとき偽として両ファイルより優先する(`src/config/loader.ts:296-301`)。

**`features.lspTools`** は、
SDK セッションの `allowedTools` に LSP ツールの名前を含めるかどうかである(`src/index.ts:368`)。
既定値は `true`。
環境変数 `OMC_LSP_TOOLS` が値 `"true"` のときだけ真として両ファイルより優先する(`loader.ts:303-308`)。

**`features.astTools`** は、
SDK セッションの `allowedTools` に ast-grep ツールの名前を含めるかどうかである(`src/index.ts:369`)。
既定値は `true` で、環境変数はない。

**`features.continuationEnforcement`** は、
SDK のシステムプロンプトに `continuationSystemPromptAddition` を追記するかどうかである(`src/index.ts:320`)。
既定値は `true`。

**`features.autoContextInjection`** は、
作業ディレクトリから上へ遡って見つけた AGENTS.md と CLAUDE.md を SDK のシステムプロンプトに追記するかどうかである(`src/index.ts:309`)。
既定値は `true`。

---

### `mcpServers`

**`mcpServers.exa.enabled`** は、
SDK セッションに Exa の MCP サーバーを登録するかどうかである(`src/index.ts:340`)。
既定値は `{ enabled: true }`。
環境変数 `EXA_API_KEY` を設定すると `exa: { enabled: true, apiKey }` が環境変数側から入り、
ファイルに `false` と書いてあっても有効になる(`loader.ts:288-293`)。
`omc config --validate` もこの値を読み、
キーなしで有効になっている場合に報告する(`src/cli/index.ts:252`)が、
これは表示だけなので状態は `SDK のみ` とした。

**`mcpServers.exa.apiKey`** は、Exa サーバーの定義に渡す API キーである(`src/index.ts:339`)。
既定値はなく、`EXA_API_KEY` が両ファイルより優先する。

**`mcpServers.context7.enabled`** は、
SDK セッションに Context7 の MCP サーバーを登録するかどうかである(`src/index.ts:341`)。
既定値は `{ enabled: true }` で、環境変数はない。

---

### `companyContext`

このブロックを読むコードはない。
`skills/autopilot/SKILL.md:84`、`skills/ralplan/SKILL.md:44`、
`skills/ralph/SKILL.md:139`、`skills/deep-interview/SKILL.md:406` が、
両ファイル(プロジェクト設定を優先)を読んで決められた段階で MCP ツールを呼ぶよう、
モデルに指示している。

**`companyContext.tool`** は、skill がモデルに呼ばせる MCP ツールの完全な名前である。
既定値はない。
`src/` と `scripts/` に読み手が見つからず、上記の SKILL.md の指示だけが参照する。

**`companyContext.onError`** は、そのツール呼び出しが失敗したときにモデルがどう振る舞うかで、
`"warn"`、`"silent"`、`"fail"` のいずれかである。
既定値は `"warn"`。
値の検証はスキーマにしかなく、`src/` と `scripts/` に読み手が見つからない。

---

### `keywordDetector`

**`keywordDetector.disabled`** は、
UserPromptSubmit フック `scripts/keyword-detector.mjs` が検出したキーワードのうち、
競合の解決より前に取り除く skill 名の配列である(読み込み `:1884`、適用 `:2380-2386`)。
`"cancel"` は取り除けない(一覧から除外される)。
既定値はない。
このフックは `loadConfig()` を通らず、プロジェクト設定、ユーザー設定の順に見て、
この値が配列である最初のファイルを丸ごと採用する(和は取らない)。
空の配列も配列なので、プロジェクト設定に `[]` と書くとユーザー設定のリストは無視される。
環境変数による上書きはなく、フック全体を止めるには `OMC_SKIP_HOOKS=keyword-detector` を使う。
このキーは `generateConfigSchema()` のスキーマに含まれない。

---

### `permissions`

**`permissions.allowBash`** は、
SDK セッションの `allowedTools` に `Bash` を加えるかどうかである(`src/index.ts:349`)。
既定値は `true`。

**`permissions.allowEdit`** は、
SDK セッションの `allowedTools` に `Edit` を加えるかどうかである(`src/index.ts:353`)。
既定値は `true`。

**`permissions.allowWrite`** は、
SDK セッションの `allowedTools` に `Write` を加えるかどうかである(`src/index.ts:357`)。
既定値は `true`。

**`permissions.maxBackgroundTasks`** は、`run_in_background` で同時に動かせるタスク数の上限である。
既定値は `5`。
読むのは SDK 経路の `src/features/background-tasks.ts:234` と、
plugin のフックが到達しない bridge の pre-tool-use ケース(`src/hooks/bridge.ts:2693`)である。
スキーマは 1〜50 とするが、ファイルの値は検査されない。
環境変数 `OMC_MAX_BACKGROUND_TASKS` は `^[1-9]\d*$` に一致し 50 以下のときだけ採用され、
それ以外は無視される(`loader.ts:275-279`、`:310-318`)。
採用された場合は両ファイルより優先する。

---

### `magicKeywords`

このブロックは SDK の `processPrompt` と `detectKeywords` だけが使い(`src/features/magic-keywords.ts:163-180`、
`src/index.ts:375`、`:403`、`:417`)、
登録済みの UserPromptSubmit フック `scripts/keyword-detector.mjs` は読まない。
値は配列なので、プロジェクト設定に書くとユーザー設定と既定値を丸ごと置き換える。

**`magicKeywords.search`** は、search 強化を起動する語の配列である(`magic-keywords.ts:163-168`)。
既定値は `["search", "find", "locate"]`。

**`magicKeywords.analyze`** は、analyze 強化を起動する語の配列である(`magic-keywords.ts:169-174`)。
既定値は `["analyze", "investigate", "examine"]`。

**`magicKeywords.ultrathink`** は、
ultrathink 強化を起動する語の配列である(`magic-keywords.ts:175-180`)。
既定値は `["ultrathink", "think", "reason", "ponder"]`。

---

### `routing`

モデルルーティングのエンジン(`src/features/model-routing/router.ts`)には `loadConfig().routing` が渡されない。
呼び出し元はどれも設定を渡さない(`src/features/model-routing/index.ts:106`、`router.ts:330`)ので、
ルーターは自前の既定値(`src/features/model-routing/types.ts:211` など)で動く。
このため `enabled`、`defaultTier`、`escalationEnabled`、`maxEscalations`、`agentOverrides`、
`escalationKeywords`、`simplificationKeywords` は既定値を持ち、うち 3 つは環境変数でも設定できるが、
`src/` と `scripts/` に読み手が見つからない。
`generateConfigSchema()` のスキーマの `routing` には `enabled`、`defaultTier`、
`forceInherit` しかない(`loader.ts:1231-1252`)。

**`routing.enabled`** はモデルルーティングの有効化を表すキーで、
既定値は `true`、環境変数 `OMC_ROUTING_ENABLED` が値 `"true"` のとき真として両ファイルより優先する。
`src/` と `scripts/` に読み手が見つからない(`router.ts:44` が同名のフィールドを読むが、
それはルーター自身の `RoutingConfig` で、この設定は渡されない)。

**`routing.defaultTier`** は既定の tier(`"LOW"`、`"MEDIUM"`、`"HIGH"`)で、既定値は `"MEDIUM"`。
ファイルの値は検証されない。
環境変数 `OMC_ROUTING_DEFAULT_TIER` は大文字小文字を区別せず、不正な値は無視され、
有効な値は両ファイルより優先する。
`src/` と `scripts/` に読み手が見つからない。

**`routing.forceInherit`** は、エージェントの定義にセッションのモデルを継承させ、
呼び出しの `model` を取り除くか拒否する設定である。
既定値は `false`。
読み手は SDK 経路の `src/agents/definitions.ts:255`、
呼び出し元のない `src/features/delegation-enforcer.ts:279`、
plugin のフックが到達しない bridge のケース(`src/hooks/bridge.ts:2205`、`:2500`)で、
状態は最も到達しやすい `SDK のみ` とした。
環境変数 `OMC_ROUTING_FORCE_INHERIT` は値 `"true"` のとき真、
それ以外の値のとき偽として両ファイルより優先し、設定されていれば値にかかわらず自動有効化を止める。
自動有効化は冒頭で述べたとおりで、ファイルに書いた `false` では止まらない。
登録済みの PreToolUse フックと SessionStart フックはこのキーをこれらのファイルから読まず、
`~/.claude/.omc-config.json` と `<cwd>/.omc/config.json` から読む(`scripts/pre-tool-enforcer.mjs:2636-2657`、
`scripts/session-start.mjs:964-976`)。

**`routing.escalationEnabled`** は tier の引き上げを許すかどうかで、既定値は `true`。
環境変数 `OMC_ESCALATION_ENABLED` が値 `"true"` のとき真として両ファイルより優先する。
`src/` と `scripts/` に読み手が見つからない。

**`routing.maxEscalations`** は tier を引き上げる回数の上限で、既定値は `2`。
`src/` と `scripts/` に読み手が見つからない。

**`routing.tierModels.LOW`** は、
`/team` のロールルーティングで Claude の worker が tier `LOW` に解決されたときに使うモデル ID である(`src/team/stage-router.ts:100-109`、`:106`。
`src/team/runtime-v2.ts:6485` から呼ばれる)。
既定値は `{ ...defaultTierModels }` の LOW で、
環境変数がなければ `claude-haiku-4-5` になる(`src/config/models.ts:22-38`)。
`OMC_MODEL_LOW`、`CLAUDE_CODE_BEDROCK_HAIKU_MODEL`、
`ANTHROPIC_DEFAULT_HAIKU_MODEL` はこの既定値を決めるだけで、ファイルの値のほうが優先する。

**`routing.tierModels.MEDIUM`** は同じく tier `MEDIUM` のモデル ID で、
環境変数がなければ `claude-sonnet-5` になる。
`OMC_MODEL_MEDIUM`、`CLAUDE_CODE_BEDROCK_SONNET_MODEL`、
`ANTHROPIC_DEFAULT_SONNET_MODEL` は既定値だけを決める。

**`routing.tierModels.HIGH`** は同じく tier `HIGH` のモデル ID で、
環境変数がなければ `claude-opus-4-8` になる。
`OMC_MODEL_HIGH`、`CLAUDE_CODE_BEDROCK_OPUS_MODEL`、
`ANTHROPIC_DEFAULT_OPUS_MODEL` は既定値だけを決める。

**`routing.agentOverrides.<agent>.tier`** はエージェントごとの tier 指定で、
既定値は architect、planner、critic、analyst が `HIGH`、explore と writer が `LOW` である。
ルーターは自前の既定値 `agentOverrides: {}`(`src/features/model-routing/types.ts:211`)を読み、
この設定は渡されない。
`src/` と `scripts/` に読み手が見つからない。

**`routing.agentOverrides.<agent>.reason`** はその tier の理由を書く文字列で、
既定値には `"Advisory agent requires deep reasoning"` などが入っている。
`src/` と `scripts/` に読み手が見つからない。

**`routing.modelAliases.haiku`** は、既定モデルが `haiku` のエージェントを別のモデル(`sonnet`、
`opus`、`haiku`、`fable`、`inherit`)に置き換える指定である。
適用するのは `enforceModel()`(`src/features/delegation-enforcer.ts:307-318`)だけで、
この関数にはテスト以外の呼び出し元がなく、パッケージのルートからも公開されていない。
既定値はない。
環境変数 `OMC_MODEL_ALIAS_HAIKU` は小文字に変換されるだけで検証されず、
両ファイルより優先する(`loader.ts:345-362`)。

**`routing.modelAliases.sonnet`** は、既定モデルが `sonnet` のエージェントの置き換え先である。
扱いは `routing.modelAliases.haiku` と同じで、環境変数は `OMC_MODEL_ALIAS_SONNET` である。

**`routing.modelAliases.opus`** は、既定モデルが `opus` のエージェントの置き換え先である。
環境変数は `OMC_MODEL_ALIAS_OPUS` である。

**`routing.modelAliases.fable`** は、既定モデルが `fable` のエージェントの置き換え先である。
環境変数は `OMC_MODEL_ALIAS_FABLE` である。

**`routing.escalationKeywords`** は tier を引き上げる手がかりの語の配列で、
既定値は `["critical", "production", "urgent", "security", "breaking", "architecture", "refactor", "redesign", "root cause"]`。
`src/` と `scripts/` に読み手が見つからない。

**`routing.simplificationKeywords`** は tier を下げる手がかりの語の配列で、
既定値は `["find", "list", "show", "where", "search", "locate", "grep"]`。
`src/` と `scripts/` に読み手が見つからない。

---

### `externalModels`

効果があるのは `defaults.*Model` だけで、それも `/team` の CLI worker に限られる。
ロールルーティング(`src/team/stage-router.ts:135-162`)と、
モデル指定のない worker の既定モデル(`src/team/runtime-v2.ts:6517-6520`、
`:6626-6628` から `src/team/model-contract.ts:637-655`、`:680-693`)がこれを使う。
`buildDefaultConfig()` は `codexModel`、`geminiModel`、
`antigravityModel` を必ず設定する(`loader.ts:148-153`)ので、
`loadConfig()` を通して `runtime-v2` で始めた team は、ファイルか環境変数で別の値を指定しない限り、
codex の worker を `gpt-5.3-codex`、gemini を `gemini-3.1-pro-preview`、
antigravity を `Gemini 3.1 Pro (High)` で起動する。
grok と cursor には組み込みの既定値がなく、CLI 自身の既定を使う。
値は team 作成時に一度だけ取り込まれ(`runtime-v2.ts:6480-6485`)、実行中に編集しても反映されない。

**`externalModels.defaults.provider`** は外部プロバイダーの既定(`"codex"`、`"gemini"`、`"antigravity"`)である。
既定値はない。
環境変数 `OMC_EXTERNAL_MODELS_DEFAULT_PROVIDER` は不正な値なら無視され、
有効なら両ファイルより優先する。
`src/team/model-contract.ts:674-675` が正規化して team の状態に保存するが、
その値に基づいて動作するコードは見つからない。

**`externalModels.defaults.codexModel`** は、
モデル指定のない codex の `/team` worker に渡す `--model` である(`stage-router.ts:146`)。
既定値は `BUILTIN_EXTERNAL_MODEL_DEFAULTS.codexModel`(`"gpt-5.3-codex"`)。
`OMC_EXTERNAL_MODELS_DEFAULT_CODEX_MODEL`、
なければ旧名の `OMC_CODEX_DEFAULT_MODEL` が両ファイルより優先する。

**`externalModels.defaults.geminiModel`** は同じく gemini の worker のモデルである(`stage-router.ts:161`)。
既定値は `"gemini-3.1-pro-preview"`。
`OMC_EXTERNAL_MODELS_DEFAULT_GEMINI_MODEL`、
なければ `OMC_GEMINI_DEFAULT_MODEL` が両ファイルより優先する。

**`externalModels.defaults.grokModel`** は同じく grok の worker のモデルである(`stage-router.ts:149`)。
既定値はなく、空なら grok CLI の既定を使う。
`OMC_EXTERNAL_MODELS_DEFAULT_GROK_MODEL`、
なければ `OMC_GROK_DEFAULT_MODEL` が両ファイルより優先する。

**`externalModels.defaults.antigravityModel`** は同じく antigravity の worker のモデルである(`stage-router.ts:159`)。
既定値は `"Gemini 3.1 Pro (High)"`。
`OMC_EXTERNAL_MODELS_DEFAULT_ANTIGRAVITY_MODEL`、
なければ `OMC_ANTIGRAVITY_DEFAULT_MODEL` が両ファイルより優先する。

**`externalModels.defaults.cursorModel`** は同じく cursor の worker のモデルで、
`cursor-agent --list-models` が示す ID を書く(`stage-router.ts:156`)。
既定値はなく、空なら CLI の既定を使う。
`OMC_EXTERNAL_MODELS_DEFAULT_CURSOR_MODEL`、
なければ `OMC_CURSOR_DEFAULT_MODEL` が両ファイルより優先する。

**`externalModels.rolePreferences.<role>.provider`** はロールごとの外部プロバイダーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`externalModels.rolePreferences.<role>.model`** はロールごとの外部モデルである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`externalModels.taskPreferences.<task>.provider`** はタスク種別ごとの外部プロバイダーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`externalModels.taskPreferences.<task>.model`** はタスク種別ごとの外部モデルである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`externalModels.fallbackPolicy.onModelFailure`** はモデルが失敗したときの切り替え方針(`"provider_chain"`、
`"cross_provider"`、`"claude_only"`)で、既定値は `"provider_chain"`。
環境変数 `OMC_EXTERNAL_MODELS_FALLBACK_POLICY` が両ファイルより優先する。
注意点として、`OMC_EXTERNAL_MODELS_DEFAULT_*` または旧名のモデル指定の環境変数が 1 つでも設定されていると、
`loadEnvConfig()` が `fallbackPolicy` ごと `"provider_chain"` を入れるので、
ファイルの値は上書きされる(`loader.ts:421-445`)。
`src/` と `scripts/` に読み手が見つからない。

**`externalModels.fallbackPolicy.allowCrossProvider`** は別のプロバイダーへの切り替えを許すかどうかで、
既定値は `false`。
`src/` と `scripts/` に読み手が見つからない。

**`externalModels.fallbackPolicy.crossProviderOrder`** は切り替え先のプロバイダーの順序で、
既定値は `["codex", "gemini"]`。
`src/` と `scripts/` に読み手が見つからない。

---

### `delegationRouting`

非推奨のブロックである。
`resolveDelegation()`(`src/features/delegation-routing/resolver.ts:37`)にはテスト以外の呼び出し元がなく、
しかも `codex` と `gemini` に対しては常に `provider: 'claude', tool: 'Task'` を返す(`:91-101`、`:139-152`)。
実際に起きることは、`defaultProvider` または `roles.*.provider` のいずれかが `codex` か `gemini` のとき、
`loadConfig()` が読み込みのたびに `[OMC] delegationRouting to Codex/Gemini is deprecated and falls back to Claude Task. Use /team for Codex/Gemini CLI workers instead.` を `console.warn` で出すことだけである(`loader.ts:484-506`)。
この警告は表示だけなので、状態は `呼び出し元なし` とした。

**`delegationRouting.enabled`** は委譲ルーティングの有効化で、既定値は `false`。
環境変数 `OMC_DELEGATION_ROUTING_ENABLED` が両ファイルより優先する。
読むのは `src/features/delegation-routing/types.ts:94`(`resolver.ts:50` 経由)だけで、
テスト以外の呼び出し元がない。

**`delegationRouting.defaultProvider`** は委譲先の既定(`"claude"`、`"codex"`、`"gemini"`)で、
既定値は `"claude"`。
環境変数 `OMC_DELEGATION_ROUTING_DEFAULT_PROVIDER` は claude、codex、gemini だけを受け付け、
両ファイルより優先する。
`codex` か `gemini` にすると、環境変数から設定した場合も含めて上記の警告が出る。
ルーティングとしての読み手(`resolver.ts:139`)には呼び出し元がなく、
委譲は常に Claude の Task で終わる。

**`delegationRouting.roles.<role>.provider`** はロールごとの委譲先で、既定値は `roles: {}`。
`codex` か `gemini` にすると上記の警告が出る(`loader.ts:491-496`)。
ルーティングとしての読み手(`resolver.ts:82`、`:91-101`)には呼び出し元がない。

**`delegationRouting.roles.<role>.tool`** は委譲に使うツールで、受け付ける値は `"Task"` だけである。
読み手(`resolver.ts:83`、`:105-108`)には呼び出し元がない。

**`delegationRouting.roles.<role>.model`** は委譲先のモデルである。
読み手(`resolver.ts:84`)には呼び出し元がない。

**`delegationRouting.roles.<role>.agentType`** は委譲先のエージェント種別である。
読み手(`resolver.ts:84`、`:92`)には呼び出し元がない。

**`delegationRouting.roles.<role>.fallback`** は委譲の代替先の配列である。
読み手(`resolver.ts:85`)には呼び出し元がない。

---

### `team`

`team.roleRouting` は team の作成時に一度だけ `resolved_routing` に解決される(`src/team/runtime-v2.ts:6484-6485`、
`src/team/stage-router.ts:213-243`)。
各ロールには、主となる CLI がない場合の Claude の代替が付き、
外部のモデル ID は代替からは外される(`stage-router.ts:226-233`)。
ロールルーティングが呼び出し側の worker 種別を上書きするのは、
タスクがロールを指定している場合か、そのロールに設定がある場合だけで(`runtime-v2.ts:1055-1091`)、
ルーティング設定がなければ `omc team 1:codex ...` は codex のまま動く。
ロールのキーは `normalizeDelegationRole`(`stage-router.ts:81-98`)で別名(`reviewer` から `code-reviewer` など)を正規化してから、
`CANONICAL_TEAM_ROLES` にあるか検査される。
環境変数 `OMC_TEAM_ROLE_OVERRIDES`(JSON オブジェクト)は `loadEnvConfig()` でロールごとにファイルのロールへ重ねられ、
その後 `deepMerge` でフィールドごとに併合される(`loader.ts:465-476`)。
JSON として不正なら警告して無視されるが、JSON として正しく未知のロール、プロバイダー、エージェント、
推論強度を含む場合は `validateTeamConfig` が例外を投げる(`loader.ts:890`、`:568-633`)。
`team.roleRouting` はプロンプトの段階でも、
`skills/arena/SKILL.md:49-53` と `skills/interrogate/SKILL.md:46-51` が読み、
`skills/models/SKILL.md:17-24` が書く。

**`team.ops.maxAgents`** は worker 数の上限で、スキーマ上は 1 以上の整数である。
既定値は `ops: {}` の中になく、ない。
`src/` と `scripts/` に読み手が見つからない。
`skills/team/SKILL.md:839` が「Maximum teammates (default: 20)」として lead モデルに示すが、
同じ SKILL.md の `:848` が launcher はこの値を参照しないと書いている。
team の CLI は設定にかかわらず worker を 20 までに制限する(`MAX_WORKER_COUNT`、`src/cli/commands/team.ts:29`)。

**`team.ops.defaultAgentType`** は、
`N:type` の接頭辞を付けずに `omc team "task"` を実行したときの worker 種別である(`src/cli/commands/team.ts:1103`)。
受け付ける値は `claude`、`codex`、`gemini`、`grok`、`cursor`、`antigravity` で、
それ以外は例外になる(`loader.ts:539`)。
既定値はなく、実行時は `DEFAULT_TEAM_CLI_AGENT_TYPE` を使う(スキーマは既定値を `"claude"` と書く)。
セットアップの手順(`skills/omc-setup/phases/03-integrations.md:187`、
`:205-209`)はこの値を `$CONFIG_DIR/.omc-config.json` に書くが、
`loadConfig()` はそのファイルを読まないので、セットアップで選んだ値は `omc team` に届かない。

**`team.ops.monitorIntervalMs`** は、lead モデルがタスク一覧を見直す間隔である。
スキーマ上は 1 以上の整数で、既定値はない。
`src/` と `scripts/` に読み手が見つからず、
`skills/team/SKILL.md:841` が lead モデルにこの値を示す(既定は 30 秒と書かれている)だけである。

**`team.ops.shutdownTimeoutMs`** は、lead モデルが停止の応答を待つ時間である。
スキーマ上は 1 以上の整数で、既定値はない。
`src/` と `scripts/` に読み手が見つからず、
`skills/team/SKILL.md:842` が lead モデルに示す(既定は 15 秒と書かれている)だけである。

**`team.ops.costMode`** は `"normal"` か `"downgrade"` を取るキーで、
型のコメントに「Cost mode reserved for future downgrade behavior (no implementation yet).」とある(`src/shared/types.ts:533`)。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`team.ops.worktreeMode`** は、
worker ごとに git worktree を作るかどうかである(`src/team/runtime-v2.ts:6486-6488` から `src/team/git-worktree.ts:468-474`)。
受け付ける値は `disabled`、`off`、`detached`、`branch`、`named` で、
それ以外は例外になる(`loader.ts:547`)。
既定値はなく、実行時は `disabled` になる。
解釈は、`detached`(および `1`、`true`、`yes`、`on`、`enabled`)が detached worktree、
`named`(および `branch`、`named-branch`)が名前付きブランチの worktree、それ以外が無効である。
環境変数 `OMC_TEAM_WORKTREE_MODE` があればファイルより優先し(`runtime-v2.ts:6487`)、
`scripts/provider/provider-team.cjs:58` はこの環境変数が未設定のとき `named` を入れるので、
その経路ではファイルの値(たとえば `"disabled"`)は効かない。

**`team.ops.multiplexer`** は、worker を tmux のペインで動かすか(`"tmux"`)、
Herdr のタブで動かすか(`"herdr"`)である(`src/team/tmux-session.ts:939`)。
それ以外の値は例外になる(`loader.ts:555`)。
既定値はなく、実行時は `tmux` になる。
環境変数 `OMC_TEAM_MULTIPLEXER`(`tmux` か `herdr`)があればファイルより優先する(`tmux-session.ts:934-936`)。
`resolveTeamMultiplexer` は `loadConfig()` の例外を握りつぶして tmux に戻る(`tmux-session.ts:937-942`)ので、
`team.roleRouting` など他の設定が不正で `loadConfig()` が例外を投げると、
`herdr` も黙って無効になる。

**`team.roleRouting.<role>.provider`** は、そのロールのタスクを担う worker の CLI で、
`team.ops.defaultAgentType` と同じ 6 つの値を取る(それ以外は例外、`loader.ts:601`)。
既定値は `roleRouting: {}`。
読み手は `stage-router.ts:183-191`、`runtime-v2.ts:1059-1066`、`:6619` である。
`OMC_TEAM_ROLE_OVERRIDES` がロールごとにファイルより優先する。

**`team.roleRouting.<role>.model`** は、
そのロールの worker のモデルである(`stage-router.ts:192-194`、`:116-162`)。
`HIGH`、`MEDIUM`、`LOW` の tier 名は、Claude の worker なら `routing.tierModels`、
外部の worker ならそのプロバイダーの既定モデルに展開され、それ以外のモデル ID はそのまま渡される。
空でない文字列でなければ例外になる(`loader.ts:608`)。

**`team.roleRouting.<role>.agent`** は、
そのロールの worker に使うエージェントのプロンプトである(`stage-router.ts:195`)。
`KNOWN_AGENT_NAMES` にない名前は例外になる(`loader.ts:615`)。

**`team.roleRouting.<role>.reasoningEffort`** は、
worker の CLI に渡す推論強度である(`stage-router.ts:196`)。
claude には `--effort`(`src/team/model-contract.ts:223-224`)、
codex には `-c model_reasoning_effort=`(`:243-244`)として渡る。
許される値は、claude が `low`、`medium`、`high`、`xhigh`、`max`、
codex がそれに `ultra` を加えたもの、antigravity が `low`、`medium`、`high`、`max` で、
他のプロバイダーでは指定自体が拒否される(`loader.ts:520-524`、`:623`、`:630`)。
このキーはスキーマに含まれない。

**`team.roleRouting.orchestrator.model`** は orchestrator ロールのモデルで、
tier 名かモデル ID を書く(`stage-router.ts:188-193`)。
プロバイダーは `claude` に固定され、`orchestrator` に `model` 以外のキーを書くか、
`model` が文字列でないと例外になる(`loader.ts:584`、`:590`)。

---

### `autopilot`

このブロックで読み手を持つのは `execution`、`planning`、`verification`、`qa`、`team.agentTypes`、
`workflows` だけである。
`planning`、`verification`、`qa`、`team.agentTypes` は、
`execution === "team"` のときに `resolvePipelineConfig`(`src/hooks/autopilot/pipeline.ts:58-85`)が適用する(`src/hooks/bridge.ts:844-849`)。
これは bridge の autopilot 起動処理の中にあり、plugin のフックはそこに到達しない。
残りの 7 つ(`maxIterations` から `skipValidation` まで)は型が定義され、
`skills/autopilot/SKILL.md:180-194` が設定として紹介しているが、読むコードはない。
bridge は `max_iterations` をフックのモジュールの既定値から取る(`bridge.ts:802`、
`src/hooks/autopilot/types.ts:283`)。
この 7 つはスキーマにも `buildDefaultConfig()` にも含まれない。

**`autopilot.maxIterations`** は反復回数の上限を表すキーである。
既定値はない。
`src/` と `scripts/` に読み手が見つからない。

**`autopilot.maxQaCycles`** は QA サイクルの上限を表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.maxValidationRounds`** は検証ラウンドの上限を表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.pauseAfterExpansion`** は要件の展開のあとで止まるかどうかを表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.pauseAfterPlanning`** は計画のあとで止まるかどうかを表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.skipQa`** は QA を省くかどうかを表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.skipValidation`** は検証を省くかどうかを表すキーである。
既定値はなく、`src/` と `scripts/` に読み手が見つからない。

**`autopilot.planning`** は、team 実行のパイプラインの計画段階を `"ralplan"`、`"direct"`、
`false` のどれにするかである(`pipeline.ts:72-73`、アダプター `adapters/ralplan-adapter.ts:28`、`:35`)。
それ以外の値は例外になる(`loader.ts:786`)。
既定値はなく、パイプラインの既定は `"ralplan"`(`pipeline-types.ts:165`)である。
`execution === "team"` のときだけ使われる。

**`autopilot.execution`** は実行方式で、`"team"` か `"solo"` を取り、
それ以外は例外になる(`loader.ts:775`)。
既定値は `"solo"`。
`"team"` にすると、bridge が新しい autopilot の状態にパイプラインの追跡情報を付ける(`bridge.ts:843-849`)。
`skills/autopilot/SKILL.md:197-210` は、
この値が `team` のとき `omc team` を起動するようモデルに指示している。

**`autopilot.verification`** は、
`false` にすると ralph の検証段階を省く(`pipeline.ts:76-77`、`adapters/ralph-adapter.ts:23`)。
オブジェクトも書けるが、loader はその形を検査しない。
既定値はない。

**`autopilot.verification.engine`** は検証段階のエンジンで、
存在するのは `"ralph"` だけである(`pipeline.ts:76-77`)。
既定値はなく、パイプラインの既定は `"ralph"` である。

**`autopilot.verification.maxIterations`** は、
ralph 段階のプロンプトに書かれる反復回数の上限である(`adapters/ralph-adapter.ts:28-29`)。
スキーマ上は 1 以上の整数。
既定値はなく、パイプラインの既定は `100`(`pipeline-types.ts:169`)である。

**`autopilot.qa`** は、`false` にすると QA 段階を省く(`pipeline.ts:78`、`adapters/qa-adapter.ts:21`)。
既定値はなく、パイプラインの既定は `true` である。

**`autopilot.workflows.<name>.version`** は名前付きワークフロープロファイルの版で、
数値の `1` でなければならない。
プロファイルは `/autopilot --workflow <name> <task>` の形でだけ呼び出され(`scripts/lib/workflow-profile-runtime.mjs:32`)、
UserPromptSubmit フック `scripts/keyword-detector.mjs:2229` から `selectWorkflowProfile` が読む(`workflow-profile-runtime.mjs:31`、`:36`)。
この実行時処理はユーザー設定と、
カレントディレクトリから git のトップレベル(または `.omc-workspace` マーカー)まで遡って最も近い `.claude/omc.jsonc` を読み、
`loadConfig()` はカレントディレクトリ直下のファイルだけを読むので、検証は 2 回行われる。
1 回目はカレントディレクトリのファイル、2 回目は最も近い祖先のファイルが対象で、
リポジトリのルートで起動したセッションでは両者は同じファイルになる。
プロファイル名は `^[a-z][a-z0-9-]{0,62}$` に一致し、
予約名(`loader.ts:650-676`。`ultragoal` と `default` を含む)でないこと、
プロファイルのキーは `version` と `stages` だけであることが求められ、
違反は `[OMC] user|project|effective autopilot.workflows.<name>...` で始まる例外になる。
スキーマの `not.enum`(`loader.ts:1415-1421`)には `ultragoal` と `default` がないので、
エディターはローダーが拒否する名前を受け入れる。
環境変数ではプロファイルを定義できない。

**`autopilot.workflows.<name>.stages`** は、そのプロファイルが実行する段階の並びで、
`["ralplan", "execution"]`、`["ralplan", "execution", "ralph"]`、`["ralplan", "execution", "qa"]`、
`["ralplan", "execution", "ralph", "qa"]` の 4 通り(`AUTOPILOT_WORKFLOW_SEQUENCES`、
`src/config/loader.ts:677-682`)のどれかと完全に一致しなければならない(違反は例外)。
実行には Linux と `/usr/bin/flock` または `/bin/flock` が必要で(`workflow-profile-runtime.mjs:24-25`)、
満たさない場合フックは `[AUTOPILOT WORKFLOW ERROR] named autopilot workflow profiles require Linux with flock` を出す(`keyword-detector.mjs:2221-2239`)。

**`autopilot.team.agentTypes`** は、team 実行の実行段階のプロンプトに書かれる、
優先する CLI worker の種別の配列である(`pipeline.ts:79-81`、`adapters/execution-adapter.ts:80`)。
要素は `claude`、`codex`、`gemini`、`grok`、`cursor`、`antigravity` に限られ、
配列でないか範囲外の要素があると例外になる(`loader.ts:796`、`:804`)。
既定値はない。
`skills/autopilot/SKILL.md:197-210` もこの値をモデルに示す。

---

### `planOutput`

このブロックが効くのは、読み込んだ設定を渡す呼び出し元だけである。
bridge の autopilot フック(`src/hooks/bridge.ts:3087-3088` から `src/config/plan-output.ts`)と、
呼び出し元のない `getPlanPath()`(`src/hooks/autopilot/state.ts:511-516`)がそれに当たる。
それ以外の計画パスの呼び出し(`enforcement.ts:501`、`pipeline.ts:746-747`、アダプター)は設定を渡さず、
既定の `.omc/plans/<kind>.md` を使う。
このブロックはスキーマに含まれない。

**`planOutput.directory`** は、
autopilot の段階プロンプトに書かれる計画ファイルと未解決質問ファイルの置き場所である(`plan-output.ts:24`)。
既定値は `".omc/plans"`。
`validatePath()` を通る相対パスでなければ、何も言わずに既定値に戻る(`plan-output.ts:23-33`)。

**`planOutput.filenameTemplate`** は、それらの計画ファイルの名前の雛形で、
`{{name}}` と `{{kind}}` を使える(`plan-output.ts:36`)。
既定値は `"{{name}}.md"`。
`/`、`\`、`..` を含む雛形は、何も言わずに既定値に戻る(`:35-48`)。

---

### `qualityGates`

ゲートを実行するコードはない。
deep-interview、ralplan、review の各 skill が、
`omc quality-gates list --stage <stage> --json` を呼んでゲートごとに Task を 1 つ起動するよう、
モデルに指示する(`skills/deep-interview/SKILL.md:412` など)。
`omc quality-gates list`(`src/cli/commands/quality-gates.ts:39-41` から `src/config/quality-gates.ts:160-276`)は `loadConfig()` 経由で値を読み、
検証(旧い段階キー、廃止された skill 名、予約された制御用 skill、
要素の形)はこのコマンドの中でだけ行われる(`quality-gates.ts:183-276`)。
`loadConfig()` は何でも受け入れる。
段階の値は配列なので、プロジェクト設定に書いた段階はユーザー設定の同じ段階を丸ごと置き換える。
skill の探索順は `<cwd>/.claude/skills`、`<omcRoot>/skills`、`<cwd>/.agents/skills`、
`<CLAUDE_CONFIG_DIR>/skills`、`$CLAUDE_PLUGIN_ROOT|$OMC_PLUGIN_ROOT/skills`、同梱の skill、
`<cwd>/skills` である(`quality-gates.ts:279-298`)。

**`qualityGates.deep-interview`** は、
deep-interview の最終仕様に対して追加で実行する skill レビューの配列である(`skills/deep-interview/SKILL.md:412`)。
段階のキーとして使えるのは `deep-interview`、`ralplan`、`omc-review` だけで、
旧いキー `code-review`、`codeReview`、`interview`、
`plan` はエラーになる(`quality-gates.ts:59-64`、`:205-214`)。
既定値はない。

**`qualityGates.ralplan`** は、
ralplan のレビューの各反復で追加で実行するゲートの配列である(`skills/ralplan/SKILL.md:71`)。
既定値はない。

**`qualityGates.omc-review`** は、
review で追加で実行するゲートの配列である(`skills/review/SKILL.md:55`)。
既定値はない。

**`qualityGates.<stage>[].skill`** は、
ゲートの Task が読み込む skill の名前である(`quality-gates.ts:239-257`、パスの探索 `:279-314`)。
要素を文字列だけで書いた場合も、その文字列が skill 名になる。
kebab-case で、先頭に `$` を付けてもよい。
廃止された skill 名(`:68-90`、`:99-126`)と、
`deep-interview`、`ralplan`、`omc-review` という制御用の名前(`:93-97`、`:128-140`)は拒否される。

**`qualityGates.<stage>[].mode`** は、`"blocking"` なら BLOCK 判定で引き継ぎを止め、
`"advisory"` なら情報として扱うだけにする(`quality-gates.ts:245-250`)。
省略時は `"advisory"`(`:142-156`)。

**`qualityGates.<stage>[].model`** は、ゲートの Task に使うモデルの上書きで、
空でない文字列である(`quality-gates.ts:251-255`)。

---

### `startupCodebaseMap`

このブロックを読むのは bridge の session-start ケース(`src/hooks/bridge.ts:2048` から `src/hooks/agents-overlay.ts`)だけで、
plugin のフックはそこに到達しない。
登録済みの `scripts/session-start.mjs` にはコードベース地図の処理がない。
スキーマにも含まれない。

**`startupCodebaseMap.enabled`** は、
`false` にするとセッション開始時のコードベース地図の挿入を省く(`agents-overlay.ts:32-37`)。
既定値は `true`。

**`startupCodebaseMap.maxFiles`** は、地図に載せるファイル数の上限である(`agents-overlay.ts:40`)。
既定値は `200`。

**`startupCodebaseMap.maxDepth`** は、
地図に載せるディレクトリの深さの上限である(`agents-overlay.ts:41`)。
既定値は `4`。

---

### `guards`

`guards` は `buildDefaultConfig()` にもスキーマにもない。
`src/hooks/factcheck/config.ts:120-130` が `loadConfig()` の結果からこのブロックを取り出し、
自前の既定値(`:17-45`)にセクション単位の浅い併合で重ね、
`${HOME}`、`${WORKSPACE}`、`${CLAUDE_CONFIG_DIR}` を展開する。
`loadConfig()` が例外を投げた場合は既定値に戻る(`:126-129`)。
全項目一覧の既定値の列の括弧内は、このファイルの既定値である。
効くのは sentinel の側だけで、
`guards.sentinel.enabled: true` のとき team ランタイムが成功を報告する前に `<cwd>/sentinel_stop.jsonl` を読み、
準備状況の判定に引っかかれば実行を失敗にする(`src/team/runtime-cli.ts:1278-1295`、
`src/team/sentinel-gate.ts:76-129`)。
factcheck の側は、`checkSentinelReadiness` が `claims` を受け取ったときにだけ実行される(`src/team/sentinel-gate.ts:106`)が、
ランタイム(`src/team/runtime-cli.ts:1284`)は `logPath` しか渡さない。
このため factcheck の読み手は出荷されたコードが通らない経路の奥にあり、
状態を `呼び出し元なし` とした。

**`guards.factcheck.enabled`** は factcheck の有効化を表すキーで、
factcheck 側の既定は `false` である。
`src/` と `scripts/` に読み手が見つからない(`factcheck.enabled`、`policy.enabled` で検索)。

**`guards.factcheck.mode`** は検査モード(`strict`、`declared`、`manual`、`quick`)で、
既定は `'quick'` である。
読み手は `src/hooks/factcheck/index.ts:172`(`runFactcheck`)で、上記の到達しない経路にある。

**`guards.factcheck.strict_project_patterns`** は、
strict モードにするプロジェクトの glob パターン(`*` と `?`)の配列で、既定は `[]` である。
読み手の `shouldUseStrictMode`(`config.ts:136-153`)にはテスト以外の呼び出し元がない。

**`guards.factcheck.forbidden_path_prefixes`** は、主張が触れてはならないパスの接頭辞の配列で、
既定は `['${CLAUDE_CONFIG_DIR}/plugins/cache/omc/']` である。
読み手は `src/hooks/factcheck/checks.ts:99`、`:139` で、`mode` と同じく到達しない経路にある。

**`guards.factcheck.forbidden_path_substrings`** は、同じく部分文字列で指定する禁止パスで、
既定は `['/.omc/', '.omc-config.json']` である。
読み手は `checks.ts:108`(到達しない経路)。

**`guards.factcheck.readonly_command_prefixes`** は、
禁止パスの検査から外す読み取り専用コマンドの接頭辞で、
既定は `['ls ', 'cat ', 'find ', 'grep ', 'head ', 'tail ', 'stat ', 'echo ', 'wc ']` である。
読み手は `checks.ts:145`(到達しない経路)。

**`guards.factcheck.warn_on_cwd_mismatch`** は、
主張された作業ディレクトリが異なるときに警告するかどうかで、既定は `true` である。
読み手は `checks.ts:169`(到達しない経路)。

**`guards.factcheck.enforce_cwd_parity_in_quick`** は、
`quick` モードでも作業ディレクトリを検査するかどうかで、既定は `false` である。
読み手は `checks.ts:170`(到達しない経路)。

**`guards.factcheck.warn_on_unverified_gates`** は、
未検証のゲートを警告するかどうかで、既定は `true` である。
読み手は `src/hooks/factcheck/index.ts:107`(到達しない経路)。

**`guards.factcheck.warn_on_unverified_gates_when_no_source_files`** は、
ソースファイルの変更がない場合にも未検証のゲートを警告するかどうかで、既定は `false` である。
読み手は `src/hooks/factcheck/index.ts:109`(到達しない経路)。

**`guards.sentinel.enabled`** は、
`true` にすると team ランタイムが成功を報告する前に `sentinel_stop.jsonl` を検査する(`src/team/sentinel-gate.ts:82`、
`src/team/runtime-cli.ts:1284` から呼ばれる)。
検査できるものが何もなかった場合は失敗側に倒す(`sentinel-gate.ts:115-121`)。
sentinel 側の既定は `false` である。

**`guards.sentinel.readiness.min_pass_rate`** は合格率の下限で、
これを下回ると実行を止める判定になる(`src/hooks/factcheck/sentinel.ts:148`)。
既定は `0.60`。

**`guards.sentinel.readiness.max_timeout_rate`** はタイムアウト率の上限で、
これを上回ると止める判定になる(`sentinel.ts:155`)。
既定は `0.10`。

**`guards.sentinel.readiness.max_warn_plus_fail_rate`** は警告と失敗を合わせた率の上限で、
これを上回ると止める判定になる(`sentinel.ts:162`)。
既定は `0.40`。

**`guards.sentinel.readiness.min_reason_coverage_rate`** は理由が記載された割合の下限で、
これを下回ると止める判定になる(`sentinel.ts:169`)。
既定は `0.95`。

---

### `teleport`

**`teleport.symlinkNodeModules`** は、`omc teleport` が新しい worktree を作るとき、
`package.json` が一致すれば親リポジトリの `node_modules` をシンボリックリンクで共有するかどうかである(`src/cli/commands/teleport.ts:455`)。
既定値は `true`。

---

### `taskSizeDetection`

UserPromptSubmit フック `scripts/keyword-detector.mjs` は、
このブロックを `loadConfig()` を通さず、ユーザー設定、
プロジェクト設定の順に読んでフィールドごとにプロジェクトの値で上書きする(`scripts/keyword-detector.mjs:1897-1929`)。
環境変数による上書きはない。
bridge(`src/hooks/bridge.ts:1587-1591`)も読むが、plugin のフックはそのケースに到達しない。
フックが重いモード(`ralph`、`autopilot`、`team`、`ralplan`)を外すのは、
アクティブモードで Jev のタスク規模判定の答えがあり、それが信頼度 0.9 以上で `small` と言う場合か、
`OMC_JEV_TASK_SIZE_PREFIX_WINS=1` で `quick:` のような規模の接頭辞が付いている場合だけである(`scripts/keyword-detector.mjs:2536-2544`)。
プロンプトの先頭にあるスラッシュコマンドは外さない(`scripts/keyword-detector.mjs:2462-2466`)。
`scripts/keyword-detector.mjs:2587-2596` の 2 つ目の分岐は、
残したモードを通知用に記録するだけである。
このブロックはスキーマに含まれない。

**`taskSizeDetection.enabled`** は、
小さなプロンプトで重いモードを抑止する処理全体のスイッチである(読み込み `keyword-detector.mjs:1912-1914`、
使用 `:2538`、`:2589`)。
既定値は `true` で、`false` 以外は真として扱う。

**`taskSizeDetection.smallWordLimit`** は、
ヒューリスティックがプロンプトを小さいと判定する語数(この値以下)である(読み込み `keyword-detector.mjs:1921-1924`)。
既定値は `50` で、有限の数値でなければ無視される。
フックでこの値が使われるのは、
`OMC_JEV_TASK_SIZE_NOTICE=1` のときに Jev の判定とヒューリスティックの一致を確かめる処理(`:2476-2482`、`:2480`)だけで、
抑止の判断そのものには使われない。

**`taskSizeDetection.largeWordLimit`** は、プロンプトを大きいと判定する語数(この値を超える)である。
既定値は `200`。
フックでの使われ方は `smallWordLimit` と同じで、
`OMC_JEV_TASK_SIZE_NOTICE=1` のときの一致確認(`keyword-detector.mjs:2481`)にだけ使われる。

**`taskSizeDetection.suppressHeavyModesForSmallTasks`** は、
`false` にすると小さなプロンプトでも ralph、autopilot、team、
ralplan を残す(読み込み `keyword-detector.mjs:1915-1918`、使用 `:2539`、`:2590`)。
既定値は `true` で、`false` 以外は真として扱う。

---

### `promptPrerequisites`

このブロックを読むのは bridge(keyword-detector ケースの `src/hooks/bridge.ts:1579`、
`:1645-1646` と pre-tool-use ケースの `:2364` から `src/hooks/prompt-prerequisites/index.ts`)だけで、
plugin のフックはこれらのケースに到達しない。
スキーマにも含まれない。
`sectionNames.*` は組み込みの別名と和を取る(`index.ts:104-112`)ので既定の別名は消せない。
`blockingTools` と `executionKeywords` は空でなければ既定値を置き換える(`:113-116`)。

**`promptPrerequisites.enabled`** は、
前提セクションの関門を有効にするかどうかである(`prompt-prerequisites/index.ts:103`)。
既定値は `true` で、`false` 以外は真として扱う。

**`promptPrerequisites.sectionNames.memory`** は、
memory セクションの見出しとして認める別名である(`index.ts:105`)。
既定値は `["MÉMOIRE", "MEMOIRE", "MEMORY"]` で、書いた値は組み込みの別名に追加される。

**`promptPrerequisites.sectionNames.skills`** は、
skills セクションの見出しとして認める別名である(`index.ts:106`)。
既定値は `["SKILLS"]`。

**`promptPrerequisites.sectionNames.verifyFirst`** は、
verify-first セクションの見出しとして認める別名である(`index.ts:107-110`)。
既定値は `["VERIFY-FIRST", "VERIFY FIRST", "VERIFY_FIRST"]`。

**`promptPrerequisites.sectionNames.context`** は、
context セクションの見出しとして認める別名である(`index.ts:111`)。
既定値は `["CONTEXT"]`。

**`promptPrerequisites.blockingTools`** は、
前提が満たされるまで拒否するツールの配列である(`index.ts:113`、`:284`)。
既定値は `["Edit", "MultiEdit", "Write", "Agent", "Task"]` で、空の配列は既定値を意味する。

**`promptPrerequisites.executionKeywords`** は、
関門を有効にするキーワードの配列である(`index.ts:114-116`、`bridge.ts:1645-1646`)。
既定値は `["ralph", "autopilot"]` で、空の配列は既定値を意味する。

---

### `security`

`security` は `PluginConfig` の型にも、`buildDefaultConfig()` にも、スキーマにもないブロックで、
`src/lib/security-config.ts:83-103` がファイルから直接読む。
プロジェクト設定、ユーザー設定の順に見て、
`security` オブジェクトを持つ最初のファイルがすべてのフィールドを決める。
フィールド単位の併合はしないので、
プロジェクト設定に `security: {}` と書くとユーザー設定の security の設定はすべて隠れる(`:89-96`)。
型の誤ったフィールドは個別に捨てられ(`:63-77`)、結果はプロセスごとにキャッシュされる(`:60`、`:110`)。
既定値は `:39-47`、環境変数 `OMC_SECURITY=strict` のときの既定値は `:49-57` で、
strict のもとではファイルは制限を強める方向にしか効かない(`:116-126`)。
`:14` のコメントは「config file > OMC_SECURITY」と書くが、strict のもとではこの順にならない。

**`security.restrictToolPaths`** は、
ast_grep_search と ast_grep_replace のパスをプロジェクトのルート内に限るかどうかである(`src/tools/ast-tools.ts:69`)。
既定は `false`、strict では `true`。

**`security.pythonSandbox`** は、
python_repl を `OMC_PYTHON_SANDBOX=1` 付きで起動するかどうかである(`src/tools/python-repl/bridge-manager.ts:403`)。
既定は `false`、strict では `true`。

**`security.disableProjectSkills`** はプロジェクトの skill を無効にするためのキーで、
既定は `false`、strict では `true`。
`src/` と `scripts/` に読み手が見つからない(`disableProjectSkills`、`isProjectSkillsDisabled(` で検索)。

**`security.disableAutoUpdate`** は、
何も表示せずに行う自動更新を止めるかどうかである(`src/features/auto-update.ts:683`)。
既定は `false`、strict では `true`。

**`security.hardMaxIterations`** は、
各モードの `max_iterations` にかかわらず ralph と autopilot の反復を打ち切る絶対上限である。
既定は `500` で、`0` は無制限を意味する。
strict では既定が `200` になり、ファイルの値はそれより小さい場合だけ採用され、
`0`(無制限)は無視される。
読み手は Stop フックの `scripts/persistent-mode.mjs:355-363`(使用 `:2085`)、
`src/hooks/persistent-mode/index.ts:1624`、`src/hooks/autopilot/enforcement.ts:383` である。
Stop フックは `security-config.ts` を使わず、
`readSecurityConfigValue`(`persistent-mode.mjs:365-384`)でプロジェクト設定(`process.cwd()` 基準)、
ユーザー設定の順に、`security` オブジェクトを持つ最初のファイルを読む。

**`security.disableRemoteMcp`** はリモートの MCP を無効にするためのキーで、
既定は `false`、strict では `true`。
`src/` と `scripts/` に読み手が見つからない(`disableRemoteMcp`、`isRemoteMcpDisabled(` で検索)。

**`security.disableExternalLLM`** は、
`omc ask`(`src/cli/ask.ts:215`)と `/team`(`src/team/model-contract.ts:353`)で Claude 以外のプロバイダーを拒否するかどうかである。
既定は `false`、strict では `true`。

---

### この設定面での文書とコードの食い違い

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `OMC_PARALLEL_EXECUTION` | `docs/REFERENCE.md:136`: 並列でのエージェント実行を有効・無効にする | 変数は `features.parallelExecution` を設定するだけで(`src/config/loader.ts:296-301`)、その読み手は `omc info` の表示(`src/cli/index.ts:710`)だけである |
| `OMC_CODEX_DEFAULT_MODEL`、`OMC_GEMINI_DEFAULT_MODEL`、`OMC_ANTIGRAVITY_DEFAULT_MODEL` の既定値 | `docs/REFERENCE.md:137-139`: 既定値は「_(provider default)_」 | `buildDefaultConfig()` が `externalModels.defaults.codexModel`、`geminiModel`、`antigravityModel` に `gpt-5.3-codex`、`gemini-3.1-pro-preview`、`Gemini 3.1 Pro (High)` を入れ(`src/config/loader.ts:148-153`、`src/config/models.ts:80-84`)、runtime-v2 がそれを worker のモデルに使う(`src/team/runtime-v2.ts:6517-6520`、`:6626-6628`、`src/team/model-contract.ts:648-655`)。grok(`docs/REFERENCE.md:140`)は組み込みの既定値がなく、記述と一致している |
| `keywordDetector.disabled` の空配列 | `docs/settings-schema.md:66`: 「Omitted or empty array: no change」 | 空配列も配列なので、プロジェクト設定の `[]` が採用され、ユーザー設定のリストを隠す(`scripts/keyword-detector.mjs:1882-1887`) |
| delegation enforcer の実行場所 | `docs/DELEGATION-ENFORCER.md:21-23`、`:200-209`: enforcer は pre-tool-use フックとして動き、エージェント定義の既定モデルを注入する | `enforceModel()` と `processPreToolUse()`(`src/features/delegation-enforcer.ts:258`、`:385`)にはテスト以外の呼び出し元がなく、`src/hooks/bridge.ts` も import しない。登録済みの PreToolUse フック(`scripts/pre-tool-enforcer.mjs:3479-3489`)が注入するのは設定ファイルの `agents.<name>.model` だけで、定義の既定モデルは注入しない |
| delegation enforcer の公開 API | `docs/DELEGATION-ENFORCER.md:77`、`:96`、`:109`: `import { enforceModel \| getModelForAgent \| isAgentCall } from 'oh-my-claudecode'` | 3 つとも `src/index.ts` からも、それが再公開する `index.ts` 群からも公開されていない(`index.ts` で公開されているのは `processHook` だけ、`src/hooks/index.ts:127`) |
| 明示したモデルの扱い | `docs/DELEGATION-ENFORCER.md:57-68`(「Explicit model is never overridden」)、`:235`(「Explicit models always preserved」) | `routing.forceInherit` が真なら明示したモデルは取り除かれ(`src/features/delegation-enforcer.ts:279-288`)、そうでなければ `normalizeToCcAlias` で書き換えられる(`:291-299`) |
| bridge の pre-tool-use の戻り値 | `docs/DELEGATION-ENFORCER.md:118-131`: `processHook('pre-tool-use', ...)` が `modifiedInput.model === 'sonnet'` を返す | bridge の `processPreToolUse`(`src/hooks/bridge.ts:2361-2813`)はモデルを設定しない。`modifiedToolInput` は `:2422` で宣言されたまま代入されず、`:2488` と `:2503` のコメントは `modifiedInput` がフックのプロトコルで未対応だと書いている |
| `autopilot.maxIterations` など 7 キー | `skills/autopilot/SKILL.md:180-194`: `maxIterations`、`maxQaCycles`、`maxValidationRounds`、`pauseAfterExpansion`、`pauseAfterPlanning`、`skipQa`、`skipValidation` を設定として示す | 7 キーとも `src/` と `scripts/` に読み手が見つからない。bridge は `max_iterations` をフックのモジュールの既定値から取る(`src/hooks/bridge.ts:802`) |
| `OMC_TEAM_ROLE_OVERRIDES` の失敗時 | `skills/team/SKILL.md:909`: 環境変数による上書きは best-effort で、実行を中断しない | JSON として正しく、未知のロール、プロバイダー、エージェント、推論強度を含む値は、`validateTeamConfig` が `loadConfig()` から例外を投げる(`src/config/loader.ts:465-476`、`:890`、`:568-633`) |
| セットアップが書く `team.ops.*` | `skills/omc-setup/phases/03-integrations.md:187`、`:205-209`: `team.ops.{maxAgents, defaultAgentType, monitorIntervalMs, shutdownTimeoutMs}` を `.omc-config.json` に書く | `loadConfig()` は `team.ops` を `config.jsonc` と `omc.jsonc` からしか読まない(`src/config/loader.ts:211-218`)ので、書いた値は team ランタイムにも `omc team`(`src/cli/commands/team.ts:1103`)にも届かない |
| 自動 `forceInherit` のコメント | コードコメント `src/config/loader.ts:869-871`: 設定ファイルか環境変数で明示すれば自動有効化しない | 判定は `config.routing?.forceInherit !== true`(`:876`)なので、ファイルの `false` では止まらない。止めるのは `OMC_ROUTING_FORCE_INHERIT` の設定だけである |
| tier モデルの環境変数の優先度のコメント | コードコメント `src/config/models.ts:92`: 「Environment variables (highest precedence)」 | `OMC_MODEL_*` などは `buildDefaultConfig()` の既定値を決めるだけで、ファイルの `routing.tierModels.*` と `agents.<name>.model` がそれより優先する(`src/config/models.ts:118-127`、`:186-208`) |
| security の優先順位のコメント | コードコメント `src/lib/security-config.ts:14`: 「config file > OMC_SECURITY」 | `OMC_SECURITY=strict` のもとでは、ファイルは制限を強める方向にしか効かない(`:116-126`) |
| (記載の曖昧さ)`provider-team.cjs` と worktree モード | `docs/PROVIDER-WORKERS.md:297`: `provider-team.cjs` は「ユーザーが値を設定していなければ」`OMC_TEAM_WORKTREE_MODE=named` を設定する | 「ユーザーの値」として数えるのは環境変数だけである(`scripts/provider/provider-team.cjs:58`、`\|\|=`)。設定ファイルの `team.ops.worktreeMode`(たとえば `"disabled"`)は、環境変数が優先するため上書きされる(`src/team/runtime-v2.ts:6487`)。文書はこれを書いていない |
| (記載漏れ)設定ファイルの優先順位 | `docs/REFERENCE.md:119-125` の「Configuration Precedence」は `./.claude/CLAUDE.md` と `~/.claude/CLAUDE.md` の関係だけを扱い、設定ファイルについては `docs/REFERENCE.md:386-389`(companyContext)でしか触れない | 環境変数 > プロジェクト > ユーザー の順、`deepMerge` の配列置き換え、`XDG_CONFIG_HOME` と `APPDATA` によるパスの解決(`src/config/loader.ts:840-894`、`src/utils/paths.ts:60-65`)はどこにも書かれていない |
| (記載漏れ)エージェントのモデル設定 | `docs/REFERENCE.md:406-422` の「Agent Customization」は `~/.claude/agents/*.md` の編集だけを説明する | 設定ファイルの `agents.<name>.model` に触れていない。これは PreToolUse フックが Claude Code 本体の呼び出しに適用するもので、`~/.claude/agents` の写しが効かない plugin インストールでも効く(`scripts/pre-tool-enforcer.mjs:3479-3489`) |
| (記載漏れ)multiplexer の設定場所 | `docs/TEAM-MULTIPLEXER.md:13-14` は `~/.config/claude-omc/config.jsonc` だけを挙げる | プロジェクト設定と `XDG_CONFIG_HOME` も効き、`OMC_TEAM_MULTIPLEXER` がファイルより優先する(`src/team/tmux-session.ts:929-943`) |
| (記載漏れ)worktree モードの設定 | `docs/TEAM-WORKTREE-MODE.md` は `team.ops.worktreeMode`、その値、`OMC_TEAM_WORKTREE_MODE` のいずれも挙げない | 設定は `team.ops.worktreeMode` と `OMC_TEAM_WORKTREE_MODE`(環境変数が優先)で決まる(`src/team/runtime-v2.ts:6486-6488`、`src/team/git-worktree.ts:468-474`) |
| (記載漏れ)ワークフロープロファイルの予約名と読むファイル | `docs/settings-schema.md:94-97` は予約名の一部だけを挙げ(`ultragoal`、`default` などが抜けている)、`:111-115` は読むファイルの違いに触れない | 予約名の一覧は `src/config/loader.ts:650-676`。実行時処理は最も近い祖先の `.claude/omc.jsonc` を読み(`scripts/lib/workflow-profile-runtime.mjs:34`)、loader は `<cwd>/.claude/omc.jsonc` だけを読む(`src/config/loader.ts:216`) |
| (記載漏れ)多くのキーが未記載 | 調べた `docs/` 配下の文書(`docs/REFERENCE.md`、`docs/settings-schema.md`、`docs/DELEGATION-ENFORCER.md`、`docs/PROVIDER-WORKERS.md`、`docs/TEAM-MULTIPLEXER.md`、`docs/TEAM-WORKTREE-MODE.md` など)のどれも、`forceInherit` 以外の `routing.*`、`externalModels`、`team.roleRouting`、`guards`、`planOutput`、`startupCodebaseMap`、`taskSizeDetection`、`promptPrerequisites` を説明しない。`security.*` は `SECURITY.md` だけが扱う。`OMC_MODEL_HIGH`、`OMC_ROUTING_FORCE_INHERIT`、`OMC_MAX_BACKGROUND_TASKS`、`OMC_LSP_TOOLS`、`EXA_API_KEY`、`OMC_TEAM_ROLE_OVERRIDES`、`OMC_SECURITY` も見つからない | これらのキーと環境変数はすべて `src/config/loader.ts` と各読み手が扱っている(この節の全項目一覧を参照) |

## 実行時設定ファイル(`.omc-config.json` と関連ファイル)

この節は、`config.jsonc` とは別に、
OMC のフック、CLI、installer が直接読み書きする JSON ファイルを扱う。
中心は `<CLAUDE_CONFIG_DIR または ~/.claude>/.omc-config.json` で、
その読み手が併せて参照する `<project>/.omc/config.json`、`.omc/.omc-config.json`(wiki 用)、
`omc_config.hook.json` も含める。

**場所。** `.omc-config.json` のディレクトリは `getClaudeConfigDir()`(`src/utils/config-dir.ts:36-53`)が決める。
`CLAUDE_CONFIG_DIR` の前後の空白を除いた値を使い、未設定または空なら `join(homedir(), '.claude')`、
ちょうど `~` なら `homedir()`、`~/` または `~\` で始まる値はホームディレクトリに連結し、
それ以外の値はそのまま使う。
どの場合も `normalize()` を通し、
ファイルシステムのルートでない限り末尾の区切り文字を 1 つ取り除く(`src/utils/config-dir.ts:22-27`)。
相対パスを cwd に対して解決することはしない。
同じ処理が `scripts/lib/config-dir.mjs`、`scripts/lib/config-dir.cjs`、
POSIX シェル版の `scripts/lib/config-dir.sh`(`resolve_claude_config_dir`。
`normalize` はしない)にもある。
`omc-setup` skill だけは、
空白の除去も末尾の区切り文字の除去もしない独自の解決手順を使う(`skills/omc-setup/phases/03-integrations.md:180-187`)。
ファイル名は定数 `OMC_CONFIG_FILE_REL = ".omc-config.json"`(`src/lib/paths.ts:13`)である。
`src/features/auto-update.ts:543-545`、`src/notifications/config.ts:27`、
`src/installer/index.ts:42` はモジュールの読み込み時にパスを 1 度だけ求め、
フックスクリプトはプロセスごとに求める(`scripts/session-start.mjs:28`、`scripts/post-tool-verifier.mjs:221`)。

`omc` で Claude Code を起動し、`<config dir>/CLAUDE-omc.md` に OMC のマーカーがある場合、
`prepareOmcLaunchConfigDir()` が `<config dir>/.omc-launch` を作り、
`.omc-config.json` をそこへミラーする(`src/cli/launch.ts:529-533`、`:584`)。
ミラーはファイルの symlink で、
symlink の作成が例外を投げたときは `copyFileSync` によるコピーになる(`src/cli/launch.ts:79-113`)。
続いて `CLAUDE_CONFIG_DIR` を起動用ディレクトリに向ける(既定のパスの場合を除く、
`src/cli/launch.ts:1639-1644`)ので、フックは `.omc-launch/.omc-config.json` を読む。
コピーになった場合、セッション中の書き込みは元のファイルではなくコピーに入ると考えられる(コピーの分岐から推定したもので、
実際の動作は確かめていない)。

関連する 3 つのファイルの場所は次のとおりである。

- `<project>/.omc/config.json`: 読み手によって基準が違う。
  `scripts/pre-tool-enforcer.mjs:2640` は `join(process.cwd(), '.omc', 'config.json')`、
  `scripts/session-start.mjs:967` は `join(directory, '.omc', 'config.json')`、
  `templates/hooks/session-start.mjs:803-806` は状態ルート(`OMC_STATE_DIR` と `.omc-workspace` を考慮する)の `config.json`、
  `src/hooks/omc-orchestrator/index.ts:69` は `join(getOmcRoot(directory), 'config.json')` を読む。
  このファイルから読まれるキーは `routing.forceInherit`、`routing.forceDelegation.*`、
  `context.readBudget.*`、`delegationEnforcementLevel` / `enforcementLevel` だけで、
  書き手は `src/`、`scripts/`、`skills/` に見つからない。
- `.omc/.omc-config.json`(正確には OMC 状態ルートの `.omc-config.json`): 読み手は `loadWikiConfig()`(`src/hooks/wiki/session-hooks.ts:86-104`)だけで、
  `wiki` キーにだけ使われる。
  書き手は見つからない。
- `<config dir>/omc_config.hook.json`: 通知の文面テンプレートとイベントの有無を `notifications` に重ねるファイル。
  パスは `join(getClaudeConfigDir(), "omc_config.hook.json")`(`src/notifications/hook-config.ts:18`)で、
  環境変数 `OMC_HOOK_CONFIG` で別のパスを指定できる(`src/notifications/hook-config.ts:34`)。
  書き手は `configure-notifications` skill(`skills/configure-notifications/SKILL.md:882`)。
  キーは後述の「`omc_config.hook.json` の全項目一覧」にまとめた。

**形式と書き手。** どのファイルも素の JSON で、どの読み手も `JSON.parse` で読む。
JSONC のコメントは書けず、
BOM も取り除かれない(`scripts/omc-doctor.mjs:713-735` は BOM 付きのファイルを "has a byte order mark" と報告する)。
`.omc-config.json` の書き手は次のとおりである。

- `omc config-stop-callback <type>`(`src/cli/index.ts:281`): 従来の形式では `stopHookCallbacks.<file|telegram|discord|slack>` を書き(`src/cli/index.ts:456-588`)、
  `--profile <name>` を付けると `notificationProfiles.<name>.<discord|discord-bot|telegram|slack|webhook>` を書く(`src/cli/index.ts:324-452`)。
  書く前に `loadConfigForUpdate()` でファイル全体を読むので、
  知らないキーも残る(`src/cli/index.ts:109-124`)。
- `omc config-notify-profile [name] --delete`: プロファイルを削除し、
  `notificationProfiles` が空になればそのキーも消す(`src/cli/index.ts:601-668`)。
- installer(`omc setup` / `omc update`): `nodeBinary`(`src/installer/index.ts:2831-2840`)と `setupVersion`(`syncPersistedSetupVersion()`、
  `src/installer/index.ts:2385-2419`、呼び出しは `:2903`)を書く。
  plugin のセットアップスクリプトも `nodeBinary` を書く(`scripts/plugin-setup.mjs:80-90`)。
- `scripts/setup-progress.sh complete <version>`: `setupCompleted`(`date -Iseconds` の時刻)と `setupVersion` を書く(`scripts/setup-progress.sh:16`、`:137-139`)。
- `omc-setup` skill: `taskTool` と `taskToolConfig` を書き(`skills/omc-setup/phases/02-configure.md:258`)、
  `team.ops.*` を書く(`skills/omc-setup/phases/03-integrations.md:205-208`。
  `team` オブジェクト全体を置き換える)。
  `defaultExecutionMode` は削除する(`skills/omc-setup/phases/02-configure.md:107-125`)。
- `configure-notifications` skill: `jq` で `notifications.*` と `customIntegrations.*` を書く(`skills/configure-notifications/SKILL.md:168-186`、
  `:410-445`、`:663-682`、`:1065-1085` など)。
- `scripts/uninstall.sh:96` はファイルを削除する。

**解析エラー時の挙動。** 読み手ごとに異なる。

- `getOMCConfig()`: ファイルがない、または解析に失敗すると `{ silentAutoUpdate: false }` を返す。
  このため OMCConfig のキーはすべて既定値に戻る(`src/features/auto-update.ts:649-676`)。
  この関数は OMCConfig の 14 個のフィールドだけを写した値を返すので、
  結果を書き戻すと他のキーが消える。
  CLI の書き手が `loadConfigForUpdate()` を使うのはこのためである(`src/cli/index.ts:109-110`)。
- `loadConfigForUpdate()`(CLI の書き手): `Cannot read <path>: ...` と `Fix or remove the file, then run this command again.` を表示して終了コード 1 で終わる。
  最上位がオブジェクトでない場合も拒否する(`src/cli/index.ts:111-124`)。
- 通知の `readRawConfig()`: `null` を返し、
  `getNotificationConfig()` は環境変数だけの設定に進む(`src/notifications/config.ts:34-41`、`:543-545`)。
- installer の `isHudEnabledInConfig()` / `isClaudeMdEnabledInConfig()`: 解析エラーは「有効」として扱う(`src/installer/index.ts:309-322`、
  `src/installer/claude-md-transaction.ts:198-204`)。
- installer の `nodeBinary` の書き込み: 例外を捕まえて `Warning: Could not save node binary path (non-fatal)` を出し、
  ファイルには触れない(`src/installer/index.ts:2843`)。
  `syncPersistedSetupVersion()` は `JSON.parse` の例外をそのまま投げ、
  呼び出し側が `Could not refresh setupVersion metadata (non-fatal)` を記録する(`src/installer/index.ts:2391`、`:2912`)。
- フックスクリプト(`pre-tool-enforcer`、`post-tool-verifier`、`session-start`): `try/catch` で受け、
  空の設定(既定値)として扱う。
- `scripts/find-node.sh:36-51` は JSON を解析せず、
  最初の `"nodeBinary" : "..."` を grep で取り出す。
- doctor の `checkConfigIssues()` は解析エラーを無視する(`src/cli/commands/doctor-conflicts.ts:643`)。
- `loadWikiConfig()` は既定値に戻る(`src/hooks/wiki/session-hooks.ts:100-103`)。
  `omc_config.hook.json` は解析エラー、ファイルなし、
  `enabled: false` のいずれでも重ねる層がないものとして扱われ、
  結果はプロセスの間キャッシュされる(`src/notifications/hook-config.ts:31-53`)。

**グローバルとプロジェクトの優先順位。** これも読み手ごとに異なる。

- `scripts/pre-tool-enforcer.mjs` の `loadOmcConfig()`(`routing.forceInherit`、
  `routing.forceDelegation.*`、`context.readBudget.*` が使う): グローバルの `.omc-config.json`、
  `<cwd>/.omc/config.json` の順に見て、
  最初に存在したファイル 1 つだけを解析する(`scripts/pre-tool-enforcer.mjs:2637-2650`)。
  グローバルのファイルが存在すれば、そこに該当キーがなくてもプロジェクトのファイルは読まれない。
- `scripts/session-start.mjs`(`routing.forceInherit`): 両方のファイルを読み、
  どちらかが `true` なら有効にする(OR、`scripts/session-start.mjs:964-976`)。
- `src/hooks/omc-orchestrator/index.ts`(`delegationEnforcementLevel` / `enforcementLevel`): `<omc root>/config.json` を先に、
  次にグローバルのファイルを見て、
  正しいレベルを持つ最初のファイルで止まる(`src/hooks/omc-orchestrator/index.ts:69-84`)。
- `loadWikiConfig()`(`wiki.*`): `.omc/.omc-config.json` を先に、次にグローバルのファイルを見て、
  `wiki` キーを持つ最初のファイルを使う(`src/hooks/wiki/session-hooks.ts:88-98`)。

**設定ファイル `config.jsonc` と同じ名前のキー。** `~/.config/claude-omc/config.jsonc` と `.claude/omc.jsonc` を読む `loadConfig()`(`src/config/loader.ts:211-217`)は `.omc-config.json` を一切読まない。
このため、`config.jsonc` と同じ名前のキーをこのファイルに書いても、
同じ意味にはならないか、何も起きない。
`agents`、`features`、`mcpServers`、`permissions`、`magicKeywords`、`autopilot.*`、
`routing` のうち `forceInherit` と `forceDelegation` 以外、`team.*` は、
このファイルからは読まれない。
たとえば `team.ops.*` は `omc-setup` skill がこのファイルに書くが、
このファイルから読むコードはない(`team.ops.defaultAgentType` を使う `src/cli/commands/team.ts:1102-1103` は `loadConfig()` から読む)。
`agents.sharedMemory.enabled` は `config.jsonc` の `agents.<name>.model` などとは別の設定で、
判定する `isSharedMemoryEnabled()`(`src/lib/shared-memory.ts:63-73`)はこのファイルだけを読む。
逆に `routing.forceInherit` は、
Task/Agent のモデルを決めるフックではこのファイルとプロジェクトの `.omc/config.json` から読まれ、
`src/` 側では `config.jsonc` から読まれる。
silent auto-update を止める `security.disableAutoUpdate` も `config.jsonc` 側にある(`src/lib/security-config.ts:84-87`)。

次のファイルは名前が似ているが、この節の対象ではない。
`~/.omc/config.json`(`CLAUDE_CONFIG_DIR` ではなくホーム直下)は `notificationCooldown.sessionIdleSeconds`(`scripts/persistent-mode.cjs:75-85`)と `codeSimplifier`(`src/hooks/code-simplifier/index.ts:45-49`)を持つ。
`<config dir>/omc_config.openclaw.json` は旧 OpenClaw 形式で、
`detectLegacyOpenClawConfig()` / `migrateLegacyOpenClawConfig()`(`src/notifications/config.ts:941-1007`)は export されているが `src/` と `scripts/` に呼び出し元がない。
`src/hooks/setup/index.ts:58-60,92-108` はプロジェクトルートの `<cwd>/.omc-config.json` を読めるかどうかだけを確かめ、
中身は解析しない。

doctor の `checkConfigIssues()` は、
`.omc-config.json` の最上位キーを固定の一覧と照合して未知のキーを報告する(`src/cli/commands/doctor-conflicts.ts:600-637`)。
この一覧には実際に読まれる `context` と `wiki` が含まれず、
このファイルからは読まれない `agents`(`agents.sharedMemory` を除く)、`features`、`mcpServers`、
`permissions`、`magicKeywords`、`agentTiers`、`team` が含まれている。

### 全項目一覧

`notifications.*` の行は `notificationProfiles.<name>.*` にもそのまま当てはまる(`reply` を除く。
「`notifications` と `notificationProfiles.<name>`」の節を参照)。

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `silentAutoUpdate` | boolean | `silentAutoUpdate: config.silentAutoUpdate ?? false` | `OMC_SECURITY=strict` で強制オフ | bridge のみ | npm でのバックグラウンド自己更新 |
| `configuredAt` | string | — | — | 読み手なし | 設定日時の記録 |
| `configVersion` | number | — | — | 読み手なし | 設定の版の記録 |
| `taskTool` | string | `taskTool: config.taskTool ?? 'builtin'` | — | 有効 | 注入する beads 指示の種類 |
| `taskToolConfig.injectInstructions` | boolean | `config.taskToolConfig?.injectInstructions ?? true` | — | 有効 | beads 指示を注入するか |
| `taskToolConfig.useMcp` | boolean | `config.taskToolConfig?.useMcp ?? false` | — | 読み手なし | beads の MCP 利用の指定 |
| `setupCompleted` | string(ISO 時刻) | — | — | 有効 | セットアップ完了の記録 |
| `setupVersion` | string | — | — | 有効 | セットアップした版 |
| `hudEnabled` | boolean | `return config.hudEnabled !== false;` | — | 有効 | HUD statusline を導入するか |
| `claudeMdEnabled` | boolean | `false` 以外は書き込む | — | 有効 | グローバル CLAUDE.md を書くか |
| `autoUpgradePrompt` | boolean | `omcConfig.autoUpgradePrompt !== false` | — | 有効 | 更新案内の文面 |
| `nodeBinary` | string(絶対パス) | — | — | 有効 | `find-node.sh` が使う node |
| `stopHookCallbacks.file.enabled` | boolean | CLI: `enabled ?? current?.enabled ?? false` | — | 有効 | セッション要約ファイルの出力 |
| `stopHookCallbacks.file.path` | string | CLI: `join(getClaudeConfigDir(), 'session-logs/{session_id}.md')` | — | 有効 | 要約ファイルのパス |
| `stopHookCallbacks.file.format` | string | `callbacks.file.format \|\| 'markdown'` | — | 有効 | 要約の形式 |
| `stopHookCallbacks.telegram.enabled` | boolean | CLI: `false` | — | 有効 | Telegram への要約送信 |
| `stopHookCallbacks.telegram.botToken` | string | — | — | 有効 | Telegram の bot token |
| `stopHookCallbacks.telegram.chatId` | string | — | — | 有効 | Telegram の送信先 chat |
| `stopHookCallbacks.telegram.tagList` | string[] | — | — | 有効 | 先頭に付けるタグ |
| `stopHookCallbacks.discord.enabled` | boolean | CLI: `false` | — | 有効 | Discord webhook への要約送信 |
| `stopHookCallbacks.discord.webhookUrl` | string | — | — | 有効 | Discord webhook URL |
| `stopHookCallbacks.discord.tagList` | string[] | — | — | 有効 | 先頭に付けるメンション |
| `stopHookCallbacks.slack.enabled` | boolean | CLI: `false` | — | 有効 | Slack webhook への要約送信 |
| `stopHookCallbacks.slack.webhookUrl` | string | — | — | 有効 | Slack webhook URL |
| `stopHookCallbacks.slack.tagList` | string[] | — | — | 有効 | 先頭に付けるメンション |
| `notifications.enabled` | boolean | — | `OMC_NOTIFY=0` で全通知を止める | 有効 | 通知全体のスイッチ |
| `notifications.verbosity` | string | `"session"` | `OMC_NOTIFY_VERBOSITY` | 有効 | 通知するイベントの範囲 |
| `notifications.tmuxTailLines` | number | `DEFAULT_TMUX_TAIL_LINES = 15` | `OMC_NOTIFY_TMUX_TAIL_LINES` | 有効 | 添付する tmux ペインの行数 |
| `notifications.discord.enabled` | boolean | — | `OMC_DISCORD_WEBHOOK_URL`、`OMC_DISCORD=1` | 有効 | Discord webhook 送信 |
| `notifications.discord.webhookUrl` | string | — | `OMC_DISCORD_WEBHOOK_URL` | 有効 | Discord webhook URL |
| `notifications.discord.username` | string | — | — | 有効 | webhook の表示名 |
| `notifications.discord.mention` | string | — | `OMC_DISCORD_MENTION` | 有効 | 先頭のメンション |
| `notifications.discord-bot.enabled` | boolean | — | `OMC_DISCORD_NOTIFIER_BOT_TOKEN` + `OMC_DISCORD_NOTIFIER_CHANNEL`、`OMC_DISCORD=1` | 有効 | Discord Bot API 送信 |
| `notifications.discord-bot.botToken` | string | — | `OMC_DISCORD_NOTIFIER_BOT_TOKEN` | 有効 | Discord bot token |
| `notifications.discord-bot.channelId` | string | — | `OMC_DISCORD_NOTIFIER_CHANNEL` | 有効 | Discord の送信先チャンネル |
| `notifications.discord-bot.mention` | string | — | `OMC_DISCORD_MENTION` | 有効 | 先頭のメンション |
| `notifications.telegram.enabled` | boolean | — | `OMC_TELEGRAM_BOT_TOKEN` \| `OMC_TELEGRAM_NOTIFIER_BOT_TOKEN` + `OMC_TELEGRAM_CHAT_ID` \| `OMC_TELEGRAM_NOTIFIER_CHAT_ID` \| `OMC_TELEGRAM_NOTIFIER_UID`、`OMC_TELEGRAM=1` | 有効 | Telegram 送信 |
| `notifications.telegram.botToken` | string | — | ファイルに telegram ブロックがない場合だけ環境変数 | 有効 | Telegram bot token |
| `notifications.telegram.chatId` | string | — | 同上 | 有効 | Telegram の送信先 chat |
| `notifications.telegram.parseMode` | string | `config.parseMode \|\| "Markdown"` | — | 有効 | Telegram の parse mode |
| `notifications.slack.enabled` | boolean | — | `OMC_SLACK_WEBHOOK_URL`、`OMC_SLACK=1` | 有効 | Slack webhook 送信 |
| `notifications.slack.webhookUrl` | string | — | `OMC_SLACK_WEBHOOK_URL` | 有効 | Slack webhook URL |
| `notifications.slack.channel` | string | — | — | 有効 | 送信先チャンネルの上書き |
| `notifications.slack.username` | string | — | — | 有効 | 表示名の上書き |
| `notifications.slack.mention` | string | — | `OMC_SLACK_MENTION` | 有効 | 先頭のメンション |
| `notifications.slack.signingSecret` | string | — | — | 読み手なし | Slack の signing secret |
| `notifications.slack-bot.enabled` | boolean | — | `OMC_SLACK_BOT_TOKEN` + `OMC_SLACK_BOT_CHANNEL`(+ `OMC_SLACK_APP_TOKEN`)、`OMC_SLACK=1` | 有効 | Slack Web API 送信と返信受信 |
| `notifications.slack-bot.appToken` | string | — | `OMC_SLACK_APP_TOKEN` | 有効 | Socket Mode の app token |
| `notifications.slack-bot.botToken` | string | — | `OMC_SLACK_BOT_TOKEN` | 有効 | Web API の bot token |
| `notifications.slack-bot.channelId` | string | — | `OMC_SLACK_BOT_CHANNEL` | 有効 | 投稿と受信のチャンネル |
| `notifications.slack-bot.mention` | string | — | `OMC_SLACK_MENTION` | 有効 | 先頭のメンション |
| `notifications.webhook.enabled` | boolean | — | `OMC_WEBHOOK=1` | 有効 | 汎用 webhook 送信 |
| `notifications.webhook.url` | string | — | — | 有効 | 送信先 URL |
| `notifications.webhook.headers.<name>` | string | — | — | 有効 | 追加の HTTP ヘッダー |
| `notifications.webhook.method` | string | `config.method \|\| "POST"` | — | 有効 | HTTP メソッド |
| `notifications.events.<event>.enabled` | boolean | — | — | 有効 | イベント単位の送信可否 |
| `notifications.events.<event>.<platform>.<field>` | object | 最上位の `<platform>` を継承 | — | 有効 | イベント単位のプラットフォーム設定 |
| `notifications.reply.enabled` | boolean | `process.env.OMC_REPLY_ENABLED === "true" \|\| replyRaw?.enabled === true` | `OMC_REPLY_ENABLED=true` | 有効 | 返信注入リスナーの起動 |
| `notifications.reply.pollIntervalMs` | number | `3000` | `OMC_REPLY_POLL_INTERVAL_MS` | 有効 | ポーリング間隔 |
| `notifications.reply.maxMessageLength` | number | `replyRaw?.maxMessageLength ?? 500` | — | 有効 | 返信文の最大長 |
| `notifications.reply.rateLimitPerMinute` | number | `10` | `OMC_REPLY_RATE_LIMIT` | 有効 | 1 分あたりの注入上限 |
| `notifications.reply.includePrefix` | boolean | `process.env.OMC_REPLY_INCLUDE_PREFIX !== "false" && (replyRaw?.includePrefix !== false)` | `OMC_REPLY_INCLUDE_PREFIX=false` | 有効 | `[reply:<platform>] ` の付与 |
| `notifications.reply.authorizedDiscordUserIds` | string[] | `[]` | `OMC_REPLY_DISCORD_USER_IDS` | 有効 | 返信を受け付ける Discord ユーザー |
| `notifications.reply.authorizedSlackUserIds` | string[] | `[]` | `OMC_REPLY_SLACK_USER_IDS` | 有効 | 返信を受け付ける Slack ユーザー |
| `customIntegrations.enabled` | boolean | `customIntegrations.enabled !== false` | — | 呼び出し元なし | カスタム連携全体のスイッチ |
| `customIntegrations.integrations[].id` | string | — | — | 呼び出し元なし | 連携の識別子 |
| `customIntegrations.integrations[].type` | string | — | — | 呼び出し元なし | `webhook` か `cli` |
| `customIntegrations.integrations[].preset` | string | — | — | 呼び出し元なし | プリセット名 |
| `customIntegrations.integrations[].enabled` | boolean | — | — | 呼び出し元なし | 連携ごとのスイッチ |
| `customIntegrations.integrations[].events` | string[] | — | — | 呼び出し元なし | 対象イベント |
| `customIntegrations.integrations[].config.url` | string | — | — | 呼び出し元なし | webhook の URL |
| `customIntegrations.integrations[].config.method` | string | —(必須) | — | 呼び出し元なし | webhook の HTTP メソッド |
| `customIntegrations.integrations[].config.headers.<name>` | string | — | — | 呼び出し元なし | webhook のヘッダー |
| `customIntegrations.integrations[].config.bodyTemplate` | string | — | — | 呼び出し元なし | webhook の本文テンプレート |
| `customIntegrations.integrations[].config.timeout` | number | `integration.type === 'webhook' ? 10000 : 5000` | — | 呼び出し元なし | タイムアウト(ミリ秒) |
| `customIntegrations.integrations[].config.command` | string | — | — | 呼び出し元なし | cli の実行ファイル |
| `customIntegrations.integrations[].config.args` | string[] | — | — | 呼び出し元なし | cli の引数 |
| `agents.sharedMemory.enabled` | boolean | `true`(ファイル、キーがない場合や解析エラーも) | — | 有効 | `shared_memory_*` MCP ツールの可否 |
| `agents.<other>` | object | — | — | 読み手なし | `config.jsonc` のエージェント上書き |
| `routing.forceInherit` | boolean | `false`(キーなし) | `OMC_ROUTING_FORCE_INHERIT` | 有効 | Task/Agent のモデルをセッションに任せる |
| `routing.forceDelegation.enforce` | boolean | オフ(`cfg.enforce !== true` で何もしない) | — | 有効 | 生のツール呼び出しの拒否を有効化 |
| `routing.forceDelegation.rules[].pattern` | string | — | — | 有効 | 数えるツール名の正規表現 |
| `routing.forceDelegation.rules[].threshold.count` | number | `0`(規則を飛ばす) | — | 有効 | 拒否に至る呼び出し回数 |
| `routing.forceDelegation.rules[].threshold.windowSeconds` | number | `DEFAULT_WINDOW_SECONDS = 120` | — | 有効 | 数える時間幅(秒) |
| `routing.forceDelegation.rules[].denyMessage` | string | 生成される `[OMC] Force-agent-delegation: …` | — | 有効 | 拒否理由の文面 |
| `routing.forceDelegation.rules[].bypassEnv` | string | — | 指定した名前の変数が `'1'` で規則を飛ばす | 有効 | 規則ごとの回避用変数名 |
| `routing.<other>` | — | — | — | 読み手なし | `config.jsonc` のルーティング設定 |
| `context.readBudget.enabled` | boolean | キーなしでオン(`cfg.enabled === false` だけがオフ) | `OMC_READ_BUDGET=off` | 有効 | 大きなファイルの読み取り制限 |
| `context.readBudget.maxLines` | number | `DEFAULT_MAX_LINES = 1500` | `OMC_READ_BUDGET_MAX_LINES` | 有効 | 行数の上限 |
| `context.readBudget.maxBytes` | number | `DEFAULT_MAX_BYTES = 45000` | `OMC_READ_BUDGET_MAX_BYTES` | 有効 | バイト数の上限 |
| `context.readBudget.mode` | string | `DEFAULT_MODE = 'warn-then-deny'` | — | 有効 | 制限の動作 |
| `context.readBudget.allowPaths` | string[] | `[]` | — | 有効 | 制限の対象外パス |
| `bashHistory` | boolean | `return true; // Default: enabled` | — | 有効 | Bash コマンドを `~/.bash_history` に追記 |
| `bashHistory.enabled` | boolean | 追記する(`false` 以外) | — | 有効 | 同上のオブジェクト形式 |
| `delegationEnforcementLevel` | string | `'warn'` | — | bridge のみ | orchestrator の書き込み検査の強さ |
| `enforcementLevel` | string | `'warn'` | — | bridge のみ | `delegationEnforcementLevel` の別名 |
| `autoInvoke.enabled` | boolean | `enabled: true` | — | 呼び出し元なし | learner の自動起動 |
| `autoInvoke.confidenceThreshold` | number | `confidenceThreshold: 80` | — | 呼び出し元なし | 自動起動の確信度しきい値 |
| `autoInvoke.maxAutoInvokes` | number | `maxAutoInvokes: 3` | — | 呼び出し元なし | 自動起動の回数上限 |
| `autoInvoke.cooldownMs` | number | `cooldownMs: 30000` | — | 呼び出し元なし | 自動起動の間隔 |
| `team.ops.maxAgents` | number | — | — | 読み手なし | team の worker 数上限 |
| `team.ops.defaultAgentType` | string | — | — | 読み手なし | team の既定エージェント種別 |
| `team.ops.monitorIntervalMs` | number | —(セットアップは `30000` を書く) | — | 読み手なし | team の監視間隔 |
| `team.ops.shutdownTimeoutMs` | number | —(セットアップは `15000` を書く) | — | 読み手なし | team の終了待ち時間 |
| `wiki.autoCapture` | boolean | `autoCapture: true` | — | 有効 | セッション終了時の wiki 取り込み |
| `wiki.staleDays` | number | `staleDays: 30` | — | 読み手なし | 古いページとみなす日数 |
| `wiki.maxPageSize` | number | `maxPageSize: 10_240` | — | 読み手なし | ページの最大サイズ |
| `autopilot.*` | object | — | — | 読み手なし | `config.jsonc` の autopilot 設定 |
| `features` | object | — | — | 読み手なし | `config.jsonc` の機能スイッチ |
| `mcpServers` | object | — | — | 読み手なし | `config.jsonc` の MCP サーバー設定 |
| `permissions` | object | — | — | 読み手なし | `config.jsonc` の権限設定 |
| `magicKeywords` | object | — | — | 読み手なし | `config.jsonc` のキーワード設定 |
| `agentTiers` | — | — | — | 読み手なし | エージェントの階層 |
| `defaultExecutionMode` | string | — | — | 読み手なし | 廃止された既定の実行モード |

### OMCConfig の項目

`getOMCConfig()`(`src/features/auto-update.ts:606-676`)が型として定める項目である。
読み手は自己更新、セットアップ、installer、beads 指示の注入に分かれる。

**`silentAutoUpdate`** は、
セッション開始時にバックグラウンドで npm による OMC の自己更新を行うかを決める。
既定は `false` で、ファイルがない場合も `{ silentAutoUpdate: false }` になる(`src/features/auto-update.ts:651`、`:658`)。
実際に更新が走るのは、値が `true` で、
かつセキュリティ設定の `disableAutoUpdate` が偽のときだけである(`src/features/auto-update.ts:682-685`、判定は `:1470`)。
`disableAutoUpdate` は `OMC_SECURITY=strict` で真になり、
strict でない場合は `config.jsonc` / `.claude/omc.jsonc` の `security.disableAutoUpdate` で決まる。
strict の場合、その設定は制限を強める方向にしか働かない(`src/lib/security-config.ts:109-135`、`:163-165`)。
`DISABLE_OMC_AUTO_UPDATE` のような専用の環境変数はない。
更新を始めるのは `src/hooks/bridge.ts:2003` の `processSessionStart` で、
登録済みの plugin フック(`scripts/session-start.mjs`)はこの関数を呼ばない。
plugin として動いている場合(`CLAUDE_PLUGIN_ROOT` が設定されている場合)、
`scripts/session-start.mjs:1714-1721` はこのキーが `true` だと「plugin モードでは効果がない」という案内を出すだけである。
書き手は見つからない。

**`configuredAt`** は、`getOMCConfig()` が値を写すだけで(`src/features/auto-update.ts:659`)、
`src/` と `scripts/` に読み手が見つからない(`skills/` にもない)。
書き手も見つからない。

**`configVersion`** も同様で、`getOMCConfig()` が写すだけで(`src/features/auto-update.ts:660`)、
`src/` と `scripts/` に読み手が見つからない。
書き手も見つからない。

**`taskTool`** は、セッションに注入する beads の使い方の指示の種類を選ぶ。
既定は `'builtin'`(`src/hooks/beads-context/index.ts:34`)で、
指定できる値は `'builtin' | 'beads' | 'beads-rust'`(`src/hooks/beads-context/types.ts:1`)である。
それ以外の値では何も注入しない(`src/hooks/beads-context/index.ts:52-55`)。
読み手は `registerBeadsContext()` で、
SessionStart フックの `init` matcher に登録された `scripts/setup-init.mjs` から `processSetupInit()`(`src/hooks/setup/index.ts:292`)を経て呼ばれる。
`omc-setup` skill が書く(`skills/omc-setup/phases/02-configure.md:258`)。

**`taskToolConfig.injectInstructions`** を `false` にすると、
`taskTool` の指定にかかわらず beads の指示を注入しない。
既定は `true`(`src/hooks/beads-context/index.ts:35`)。
読み手は `taskTool` と同じ `registerBeadsContext()`(`src/hooks/beads-context/index.ts:47`)で、
`omc-setup` skill が `true` を書く。

**`taskToolConfig.useMcp`** は、
`registerBeadsContext()` が `config.taskToolConfig?.useMcp ?? false` として読み込む(`src/hooks/beads-context/index.ts:36`)が、
その値について `src/` と `scripts/` に読み手が見つからない(`rg "\.useMcp" src scripts`)。
`omc-setup` skill が `false` を書く。

**`setupCompleted`** は、セットアップが終わった時刻(ISO 形式の文字列)である。
`scripts/setup-progress.sh complete <version>` が `date -Iseconds` の値を書く(`scripts/setup-progress.sh:137-139`)。
installer は、このキーか `setupVersion` に文字列があればセットアップ済みとみなし、
その場合に `setupVersion` を最新に保つ(`src/installer/index.ts:2396`)。
`omc-setup` skill も完了の判定にこのキーを読むよう指示している(`skills/omc-setup/SKILL.md:115`)。

**`setupVersion`** は、セットアップを行った OMC の版である。
`scripts/setup-progress.sh:138` と installer の `syncPersistedSetupVersion()`(`src/installer/index.ts:2419`)が書き、
installer は `v` を前置した版を書く(`src/installer/index.ts:2411`)。
`omc update` などで版が変わると書き直される(`src/installer/index.ts:2396`、`:2414`)。
`omc-setup` skill もこの値を読む(`skills/omc-setup/SKILL.md:116`)。

**`hudEnabled`** を `false` にすると、`omc setup` / `omc update` が HUD の statusline を導入しない。
ファイルやキーがない場合や解析エラーの場合は導入する(`return config.hudEnabled !== false;`、
`src/installer/index.ts:309-322`、使用箇所 `:2767`)。
値を変えるのは `false` だけである。
書き手は見つからない。

**`claudeMdEnabled`** を `false` にすると、グローバルの CLAUDE.md への書き込みをすべて止め、
CLAUDE.md の版のずれの報告も出さない。
プロジェクトの CLAUDE.md を書くローカルモードには影響しない。
明示的な `false` だけが働く(`src/installer/claude-md-transaction.ts:198-204`)。
読み手は installer(`src/installer/index.ts:2740`)、`src/cli/claude-md-coordinator.ts:62`、
`scripts/setup-claude-md.sh:242-251`、`scripts/session-start.mjs:1232`、
`scripts/omc-doctor.mjs:717-721`、`src/cli/commands/doctor-conflicts.ts:751` である。
書き手は見つからない。

**`autoUpgradePrompt`** を `false` にすると、
セッション開始時の更新案内が `/update` を促す文面から `To update later, run: omc update` に変わる。
判定は `omcConfig.autoUpgradePrompt !== false`(`scripts/session-start.mjs:1423-1424`、文面は `:1030-1032`)で、
`templates/hooks/session-start.mjs:1145-1148` も同じ判定をする。
`src/features/auto-update.ts:691-693` の `isAutoUpgradePromptEnabled()` には呼び出し元がない。
書き手は見つからない。

**`nodeBinary`** は、node 実行ファイルの絶対パスである。
`scripts/find-node.sh:36-51` が JSON を解析せずに最初の `"nodeBinary"` の値を grep で取り出し、
実行可能であれば最初に使う。
`find-node.sh` の探索では、volta、asdf、nodenv の shim は最後に回される。
`find-node.sh` は HUD の statusline コマンド(`src/installer/index.ts:242`)などから呼ばれ、
nvm や fnm で node が PATH にない環境でも動くようにする。
installer(`src/installer/index.ts:2838`)と `scripts/plugin-setup.mjs:87` が書くが、
検出結果が裸の `node` だった場合は書かない(`src/installer/index.ts:2837`、`scripts/plugin-setup.mjs:86`)。

---

### `stopHookCallbacks`

旧来のセッション終了時コールバックである(型は `src/features/auto-update.ts:548-604`)。
セッション終了時に `runLegacyCallbacks()`(`src/hooks/session-end/callbacks.ts:151-162`)がセッションの要約をファイルまたはメッセージとして送る。
送信は 5 秒で中断されるか(`src/hooks/session-end/callbacks.ts:171-180`)、
遅延実行の期限に従う(`:200-215`)。
`notifications` も、環境変数による通知設定もない場合、
telegram と discord の設定は `session-end` だけを送る通知設定に移し替えられる(`src/notifications/config.ts:47-84`、`:547-550`)。
slack と file は移し替えられない。
二重送信を避けるため、`runSessionEndCallbacks` は明示的な通知設定(プロファイル、
真偽値の `enabled` を持つ `notifications`、
環境変数によるプラットフォーム設定のいずれか)が扱うプラットフォームをこの経路から外す(`src/hooks/session-end/index.ts:90-124`、`:939-943`)。
移し替えだけで得た設定は明示的とみなさないので、その場合はこの経路が送り、
`runSessionEndNotifications` は何もせずに戻る(`src/hooks/session-end/index.ts:947-949`)。
書き手は `omc config-stop-callback <file|telegram|discord|slack>` である。

**`stopHookCallbacks.file.enabled`** を `true` にすると、セッション終了時に要約をファイルに書く。
CLI は既定で `false` を書く(`enabled ?? current?.enabled ?? false`、`src/cli/index.ts:528`)。
読み手は `src/hooks/session-end/callbacks.ts:157`。

**`stopHookCallbacks.file.path`** は、要約ファイルのパスである。
CLI の既定は `join(getClaudeConfigDir(), 'session-logs/{session_id}.md')`(`src/cli/index.ts:529`)で、
`--path` で変えられる。
`{session_id}`、`{idempotency_key}`、`{date}`、
`{time}` と先頭の `~` が展開される(`src/hooks/session-end/callbacks.ts:98-105`)。
ファイルはモード `0o600` で書かれる(`src/hooks/session-end/callbacks.ts:113-116`)。

**`stopHookCallbacks.file.format`** は、要約の形式で、`'markdown'` か `'json'` を指定する。
既定は `callbacks.file.format || 'markdown'`(`src/hooks/session-end/callbacks.ts:157`)。
CLI の `--format` で書く。

**`stopHookCallbacks.telegram.enabled`** を `true` にすると、要約を Telegram Bot API で送る。
CLI は既定で `false` を書く(`src/cli/index.ts:547`)。
読み手は `src/hooks/session-end/callbacks.ts:158` と、移し替えの `src/notifications/config.ts:64`。

**`stopHookCallbacks.telegram.botToken`** は、Telegram の bot token である。
`/^[0-9]+:[A-Za-z0-9_-]+$/` に合わない値では送信を黙って飛ばす(`src/hooks/session-end/callbacks.ts:126`)。
CLI の `--token` で書く。
移し替えでも使われる(`src/notifications/config.ts:67`)。

**`stopHookCallbacks.telegram.chatId`** は、
Telegram の送信先 chat である(`src/hooks/session-end/callbacks.ts:126-127`、
移し替えは `src/notifications/config.ts:68`)。
CLI の `--chat` で書く。

**`stopHookCallbacks.telegram.tagList`** は、メッセージの先頭に付けるタグの配列で、
`@` がなければ前置する(`src/hooks/session-end/callbacks.ts:84-86`)。
CLI の `--tag-list`、`--add-tag`、`--remove-tag`、`--clear-tags` で書く。

**`stopHookCallbacks.discord.enabled`** を `true` にすると、要約を Discord の webhook で送る。
CLI は既定で `false` を書く(`src/cli/index.ts:563`)。
読み手は `src/hooks/session-end/callbacks.ts:159` と、移し替えの `src/notifications/config.ts:75`。

**`stopHookCallbacks.discord.webhookUrl`** は、Discord の webhook URL である。
`https:` で、ホストが `discord.com` か `discordapp.com`(またはそのサブドメイン)でなければ、
送信を黙って飛ばす(`src/hooks/session-end/callbacks.ts:133-136`)。
CLI の `--webhook` で書く。
移し替えでも使われる(`src/notifications/config.ts:78`)。

**`stopHookCallbacks.discord.tagList`** は、先頭に付けるメンションの配列である。
`@here`、`@everyone` はそのまま、数字の ID は `<@id>`、
`role:<id>` は `<@&id>` に変換される(`src/hooks/session-end/callbacks.ts:75-82`)。
CLI のタグ用オプションで書く。

**`stopHookCallbacks.slack.enabled`** を `true` にすると、要約を Slack の webhook で送る。
CLI は既定で `false` を書く(`src/cli/index.ts:578`)。
読み手は `src/hooks/session-end/callbacks.ts:160` で、`notifications` には移し替えられない。

**`stopHookCallbacks.slack.webhookUrl`** は、Slack の webhook URL である。
`https:` で、ホストが `hooks.slack.com`(またはそのサブドメイン)でなければ、
送信を黙って飛ばす(`src/hooks/session-end/callbacks.ts:143-147`)。
CLI の `--webhook` で書く。

**`stopHookCallbacks.slack.tagList`** は、先頭に付けるメンションの配列で、
Slack の記法のまま送られる(`src/hooks/session-end/callbacks.ts:88-91`、`:160`)。
CLI のタグ用オプションで書く(`src/cli/index.ts:580`)。
CLI のヘルプはタグを telegram と discord 専用と説明しているが、
slack にも適用される(末尾の食い違いの表を参照)。

---

### `notifications` と `notificationProfiles.<name>`

セッションの開始、停止、終了、アイドル、ユーザーへの質問、エージェントの呼び出し、
承認要求を外部に通知する設定である(型は `NotificationConfig`、`src/notifications/types.ts:141-169`)。
`<event>` は `session-start`、`session-stop`、`session-end`、`session-idle`、`ask-user-question`、
`agent-call`、`approval-request` のいずれか(`src/notifications/types.ts:13-20`)、
`<platform>` は `discord`、`discord-bot`、`telegram`、`slack`、`slack-bot`、
`webhook` のいずれか(`src/notifications/types.ts:23-29`)である。

`notificationProfiles.<name>` は `notifications` と同じ形をしており、
以下の `notifications.X` の説明はすべて `notificationProfiles.<name>.X` にも当てはまる。
例外は `reply` で、プロファイルの `reply` は読まれない(「`notifications.reply`」の節を参照)。
どの設定を使うかは `getNotificationConfig()`(`src/notifications/config.ts:512-553`)が次の順に決める。

1. プロファイル名は関数の引数、
   なければ環境変数 `OMC_NOTIFY_PROFILE` で決まる(`src/notifications/config.ts:514`)。
   `notificationProfiles.<name>` があればそれを使い、
   その `enabled` が真偽値でなければ `null`(通知なし)を返す(`:519-525`)。
   プロファイルがなければ `[notifications] Profile "<name>" not found, using default` を記録して次へ進む(`:527-529`)。
2. `notifications` を使う。
   `enabled` の扱いは 1 と同じ(`:533-541`)。
3. `OMC_*` 環境変数だけから作る設定を使う(`:544-545`、組み立ては `:176-252`)。
4. `stopHookCallbacks` の telegram と discord を `session-end` だけの設定に移し替えて使う(`:548-550`)。

1 と 2 の場合、まず `omc_config.hook.json` がイベントの `enabled` を上書きし、次に環境変数が、
ファイルにないプラットフォームのブロックと空の認証情報を埋める。
ファイルの値は環境変数より優先される(`src/notifications/config.ts:259-353`、`:360-404`)。
プロファイルは `omc config-stop-callback <type> --profile <name>` で作れ(`{ enabled: true }` から始まる、
`src/cli/index.ts:336`)、`omc config-notify-profile [name] --delete` で消せる。

プラットフォームを設定するだけでは通知は送られない。
イベントが送信対象になるのは、
少なくとも 1 つのプラットフォームが `omc` の起動フラグにより `OMC_TELEGRAM`、
`OMC_DISCORD`、`OMC_SLACK`、
`OMC_WEBHOOK` のいずれかを `1` にされている場合だけである(`src/notifications/config.ts:563-571`、
設定は `src/cli/launch.ts:1593-1617`)。
一方、送信処理 `dispatchNotifications` はこの起動フラグを確かめず、
実効設定で `enabled` のプラットフォームすべてに送る(`src/notifications/dispatcher.ts:753-830`)。
このため、1 つのプラットフォームが起動フラグを持てば、
`enabled` の全プラットフォームが通知を受け取る。
プラットフォームの認証情報は `getEffectivePlatformConfig()`(`src/notifications/dispatcher.ts:720-745`)が決め、
イベント単位のブロックが `enabled` を持つ場合は最上位のブロックに浅くマージする。

セッション終了時の遅延実行には環境変数の許可リストがある(`src/hooks/session-end/action-runner.ts:36`)。
それを起動する worker の許可リスト(`src/hooks/session-end/worker.ts:23`)には `OMC_DISCORD_WEBHOOK_URL`、
`OMC_DISCORD_NOTIFIER_CHANNEL`、`OMC_TELEGRAM_NOTIFIER_CHAT_ID` がなく、
どちらのリストにも `OMC_NOTIFY_VERBOSITY`、`OMC_NOTIFY_TMUX_TAIL_LINES`、`OMC_REPLY_*` がない。
環境変数だけの設定がセッション終了時の送信まで届くかどうかは、
端から端まで追跡していない(遅延実行は manifest の写しを環境変数に戻す処理も持つ、
`src/hooks/session-end/action-runner.ts:28`)。

**`notifications.enabled`** は、通知全体のスイッチである。
既定値はなく、真偽値以外の値を書くとこのツリー全体が `null`(通知なし)になる(`src/notifications/config.ts:521-523`、`:536-538`)。
`OMC_NOTIFY=0` はファイルの値にかかわらずすべての `notify()` 呼び出しを止める(`src/notifications/index.ts:135-137`)。
環境変数だけから作る設定は `enabled: true` になる(`src/notifications/config.ts:250`)。
読み手は `src/notifications/config.ts:580`、
`:629` と `src/hooks/session-end/index.ts:93-102` である。
`configure-notifications` skill と CLI のプロファイル書き込みが書く。

**`notifications.verbosity`** は、通知するイベントの範囲を決める。
値は `verbose`、`agent`、`session`、`minimal` で(`src/notifications/config.ts:407-412`)、
既定は `"session"`(`:439`)。
`minimal` と `session` はセッションのイベントと `approval-request`、
`agent` はそれに `agent-call` を加え、`verbose` はすべてを送る。
`minimal` は tmux ペインの末尾も添付しない(`src/notifications/config.ts:471-495`)。
`OMC_NOTIFY_VERBOSITY` が正しい値ならファイルより優先される(`:432-435`)。
明示的に有効にした `ask-user-question` イベントはこの絞り込みを受けない(`src/notifications/index.ts:149-151`)。
書き手は見つからない。

**`notifications.tmuxTailLines`** は、
`session-idle`、`session-end`、`session-stop` のメッセージに添付する tmux ペインの行数である。
既定は `DEFAULT_TMUX_TAIL_LINES = 15`(`src/notifications/config.ts:28`)で、1 以上の整数を指定する。
`OMC_NOTIFY_TMUX_TAIL_LINES`(正の整数)がファイルより優先される(`src/notifications/config.ts:448-460`、
使用箇所 `src/notifications/index.ts:204`)。
書き手は見つからない。

**`notifications.discord.enabled`** は、Discord の webhook での送信を有効にする。
ファイルに discord ブロックがない場合、
`OMC_DISCORD_WEBHOOK_URL` があれば有効なブロックが作られる(`src/notifications/config.ts:196-204`、`:288-289`)。
送信対象になるには `OMC_DISCORD=1` が必要である(`:565-566`)。
読み手は `src/notifications/config.ts:590`、`:613` と `src/notifications/dispatcher.ts:773`。

**`notifications.discord.webhookUrl`** は、Discord の webhook URL で、
`validateDiscordUrl` で検査される(`src/notifications/dispatcher.ts:316-338`)。
ファイルの値が空なら `OMC_DISCORD_WEBHOOK_URL` で埋める(`src/notifications/config.ts:293`)。

**`notifications.discord.username`** は、
webhook の bot 名を上書きする(`src/notifications/dispatcher.ts:334-335`)。
環境変数による上書きはない。

**`notifications.discord.mention`** は、メッセージ先頭のメンションで、
`allowed_mentions` にも反映される(`src/notifications/dispatcher.ts:329-331`)。
形式は 17〜20 桁の ID による `<@id>`、`<@!id>`、`<@&id>` で、
それ以外は捨てられる(`src/notifications/config.ts:98-106`)。
ファイルに値がなければ `OMC_DISCORD_MENTION` を使う(`:382-390`)。

**`notifications.discord-bot.enabled`** は、Discord Bot API での送信を有効にする。
返信リスナーの受信元にもなる(`src/notifications/config.ts:875-878`)。
`OMC_DISCORD_NOTIFIER_BOT_TOKEN` と `OMC_DISCORD_NOTIFIER_CHANNEL` があればブロックが作られ(`:183-193`)、
送信対象になるには `OMC_DISCORD=1` が必要である。
読み手は `src/notifications/config.ts:591` と `src/notifications/dispatcher.ts:814`。

**`notifications.discord-bot.botToken`** は、
Discord の bot token である(`src/notifications/dispatcher.ts:375`、
返信では `src/notifications/config.ts:758-759`)。
空なら環境変数で埋める(`src/notifications/config.ts:272`)。
CLI の `--token` で書く。

**`notifications.discord-bot.channelId`** は、
送信先のチャンネルである(`src/notifications/dispatcher.ts:376`、返信では `src/notifications/config.ts:760-761`)。
空なら環境変数で埋める(`src/notifications/config.ts:273`)。
CLI の `--channel-id` で書く。

**`notifications.discord-bot.mention`** は、先頭のメンションで、
形式は `notifications.discord.mention` と同じである(`src/notifications/dispatcher.ts:387-389`)。
値がなければ `OMC_DISCORD_MENTION` を使う(`src/notifications/config.ts:384-385`)。

**`notifications.telegram.enabled`** は、Telegram での送信を有効にする。
返信リスナーの受信元にもなる(`src/notifications/config.ts:879-882`)。
ファイルに telegram ブロックがない場合に限り、
`OMC_TELEGRAM_BOT_TOKEN` または `OMC_TELEGRAM_NOTIFIER_BOT_TOKEN` と、
`OMC_TELEGRAM_CHAT_ID`、`OMC_TELEGRAM_NOTIFIER_CHAT_ID`、
`OMC_TELEGRAM_NOTIFIER_UID` のいずれかからブロックが作られる(`src/notifications/config.ts:207-221`、`:308-310`)。
送信対象になるには `OMC_TELEGRAM=1` が必要である。
読み手は `src/notifications/config.ts:592` と `src/notifications/dispatcher.ts:783`。

**`notifications.telegram.botToken`** は、Telegram の bot token で、
`validateTelegramToken` で検査される(`src/notifications/dispatcher.ts:437-458`)。
環境変数が使われるのは、ファイルに telegram ブロックが一切ない場合だけである。
CLI の `--token` で書く。

**`notifications.telegram.chatId`** は、
送信先の chat である(`src/notifications/dispatcher.ts:451`)。
環境変数の扱いは `botToken` と同じ。
CLI の `--chat` で書く。

**`notifications.telegram.parseMode`** は、Telegram の parse mode で、
`"Markdown"` か `"HTML"` を指定する。
既定は `config.parseMode || "Markdown"`(`src/notifications/dispatcher.ts:453`)。

**`notifications.slack.enabled`** は、Slack の webhook での送信を有効にする。
`OMC_SLACK_WEBHOOK_URL` があればブロックが作られ(`src/notifications/config.ts:224-232`)、
送信対象になるには `OMC_SLACK=1` が必要である(`:567-568`)。
読み手は `src/notifications/config.ts:593` と `src/notifications/dispatcher.ts:793`。

**`notifications.slack.webhookUrl`** は、Slack の webhook URL で、
`validateSlackUrl` で検査される(`src/notifications/dispatcher.ts:539-562`)。
空なら環境変数で埋める(`src/notifications/config.ts:318`)。

**`notifications.slack.channel`** は、
送信先チャンネルの上書きである(`src/notifications/dispatcher.ts:553-555`)。
`C` / `G` で始まる ID か `#?[a-z0-9][a-z0-9_-]{0,79}` の形式でなければならない(`src/notifications/config.ts:116-124`)。

**`notifications.slack.username`** は、
表示名の上書きである(`src/notifications/dispatcher.ts:557-559`)。
80 文字以内で `/^[a-zA-Z0-9][a-zA-Z0-9 _.'"-]{0,79}$/` に合う必要がある(`src/notifications/config.ts:132-139`)。
書き手は見つからない。

**`notifications.slack.mention`** は、
先頭のメンションである(`src/notifications/dispatcher.ts:548`)。
形式は `<@U…>`、`<@W…>`、`<!channel>`、`<!here>`、`<!everyone>`、
`<!subteam^S…>`(`src/notifications/config.ts:146-156`)。
値がなければ `OMC_SLACK_MENTION` を使う(`:393-397`)。

**`notifications.slack.signingSecret`** は、
型には宣言されている(`src/notifications/types.ts:76`)が、ファイルの値は使われない。
返信リスナーは `config.slackSigningSecret` を読む(`src/notifications/reply-listener.ts:1840`)が、
`src/` にそれへ代入するコードはなく、
`SlackSocketClient` もこの値なしで作られ(`src/notifications/reply-listener.ts:1374-1379`)、
`processSlackSocketMessage` には呼び出し元がない。
書き手は見つからない。

**`notifications.slack-bot.enabled`** は、Slack Web API での送信と、
Socket Mode での返信受信を有効にする(`src/notifications/config.ts:594`、
`src/notifications/dispatcher.ts:825`、返信は `src/notifications/config.ts:883-886`)。
`OMC_SLACK_BOT_TOKEN` と `OMC_SLACK_BOT_CHANNEL`(と `OMC_SLACK_APP_TOKEN`)があればブロックが作られ(`:235-246`)、
送信対象になるには `OMC_SLACK=1` が必要である。
書き手は見つからない。

**`notifications.slack-bot.appToken`** は、Socket Mode の app token(`xapp-…`)で、
返信の受信にだけ使う(`src/notifications/config.ts:764-765`、`src/notifications/reply-listener.ts:1362`)。
空なら環境変数で埋める(`src/notifications/config.ts:337`)。

**`notifications.slack-bot.botToken`** は、
Web API の token(`xoxb-…`)である(`src/notifications/dispatcher.ts:599`、
返信では `src/notifications/config.ts:766-767`)。
空なら環境変数で埋める(`:338`)。

**`notifications.slack-bot.channelId`** は、
投稿と受信のチャンネルである(`src/notifications/dispatcher.ts:600`、
返信では `src/notifications/config.ts:768-769`)。
空なら環境変数で埋める(`:339`)。

**`notifications.slack-bot.mention`** は、先頭のメンションで、
形式は `notifications.slack.mention` と同じである(`src/notifications/dispatcher.ts:611`)。
値がなければ `OMC_SLACK_MENTION` を使う(`src/notifications/config.ts:398-400`)。

**`notifications.webhook.enabled`** は、
汎用 webhook での送信を有効にする(`src/notifications/config.ts:595`、`src/notifications/dispatcher.ts:803`)。
環境変数からブロックを作る仕組みはなく、
送信対象になるには `OMC_WEBHOOK=1` が必要である(`src/notifications/config.ts:569`)。
CLI の `--profile` で書ける。

**`notifications.webhook.url`** は、送信先の URL で、
`validateWebhookUrl` で検査される(`src/notifications/dispatcher.ts:656-674`)。
本文は `event`、`session_id`、`message` などを持つ固定の JSON である。
CLI の `--webhook` で書く。

**`notifications.webhook.headers.<name>`** は、
`Content-Type: application/json` の上に重ねる追加のヘッダーである(`src/notifications/dispatcher.ts:671`)。
書き手は見つからない。

**`notifications.webhook.method`** は、HTTP メソッドで、
型の上では `"POST"` か `"PUT"` だが値の検査はない。
既定は `config.method || "POST"`(`src/notifications/dispatcher.ts:675`)。
書き手は見つからない。

**`notifications.events.<event>.enabled`** を `false` にすると、そのイベントを送らない。
イベントの項目がなければプラットフォーム単位の判定だけが行われる(`src/notifications/config.ts:582-597`、`:632-635`)。
`ask-user-question` に `true` を指定すると `verbosity` の絞り込みを受けない(`src/notifications/index.ts:149-151`)。
`omc_config.hook.json` の `events.<event>.enabled` が優先される(`src/notifications/hook-config.ts:105-113`)。
`configure-notifications` skill が書く(例: `session-start` に `{enabled:false}`)。

**`notifications.events.<event>.<platform>.<field>`** は、
イベント単位のプラットフォーム設定で、最上位の `<platform>` と同じフィールドを持ち、
欠けたフィールドは最上位から引き継ぐ(`src/notifications/config.ts:599-610`、`:640-651`、
マージは `src/notifications/dispatcher.ts:732-741`)。
イベント単位のブロックが `enabled` を持つと、
そのプラットフォームの送信可否はイベント単位の値で決まる。
環境変数による補完は最上位にだけ働く。
返信リスナーの認証情報もイベント単位のブロックを見る(`src/notifications/config.ts:703-716`)。
書き手は見つからない。

---

### `notifications.reply`

Discord bot、Telegram、Slack bot での返信をセッションへの入力として注入するリスナーの設定である。
読み手は `getReplyConfig()`(`src/notifications/config.ts:869-929`)で、
プロファイルを選んでいる場合でも最上位の `notifications.reply` を読む(`:890-891`)。
通知が有効で、`discord-bot`、`telegram`、`slack-bot` のいずれかが有効でなければ `null` を返し、
リスナーは起動しない(`:871-887`)。
リスナーは、登録済みの SessionStart フック `scripts/session-start.mjs:1993-1999` が、
`CLAUDE_PLUGIN_ROOT` が設定されている場合に `buildDaemonConfig()`(`src/notifications/reply-listener.ts:296-305`)を通じて起動する。
`src/hooks/bridge.ts:2031-2037` にも起動処理がある。
`getReplyConfig` の文書コメントは環境変数を 5 つしか挙げていないが、
実際には `OMC_REPLY_SLACK_USER_IDS` も読む(末尾の食い違いの表を参照)。
どのキーも書き手は見つからない。

**`notifications.reply.enabled`** を `true` にすると、返信注入リスナーを起動する。
判定は `process.env.OMC_REPLY_ENABLED === "true" || replyRaw?.enabled === true`(`src/notifications/config.ts:893-894`)で、
環境変数とファイルのどちらかが真なら起動する。

**`notifications.reply.pollIntervalMs`** は、ポーリング間隔(ミリ秒)である。
既定は `3000`(`src/notifications/config.ts:919`)で、正の安全な整数を指定する。
`OMC_REPLY_POLL_INTERVAL_MS` がファイルより優先される(`:917`)。
使用箇所は `src/notifications/reply-listener.ts:1538`、`:1550`。

**`notifications.reply.maxMessageLength`** は、注入する返信文の最大長で、
これを超える部分は切り捨てられる。
既定は `replyRaw?.maxMessageLength ?? 500`(`src/notifications/config.ts:920`)で、値の検査はない。
使用箇所は `src/notifications/reply-listener.ts:672`。

**`notifications.reply.rateLimitPerMinute`** は、1 分あたりに注入する返信の上限である。
既定は `10`(`src/notifications/config.ts:924`)で、正の安全な整数を指定する。
`OMC_REPLY_RATE_LIMIT` がファイルより優先される(`:922`)。
使用箇所は `src/notifications/reply-listener.ts:1357`。

**`notifications.reply.includePrefix`** を `false` にすると、
注入する文の先頭に `[reply:<platform>] ` を付けない。
判定は `process.env.OMC_REPLY_INCLUDE_PREFIX !== "false" && (replyRaw?.includePrefix !== false)`(`src/notifications/config.ts:925`)で、
環境変数とファイルのどちらかが `false` なら付けない。
使用箇所は `src/notifications/reply-listener.ts:549`。

**`notifications.reply.authorizedDiscordUserIds`** は、
Discord からの返信を受け付けるユーザー ID(17〜20 桁)の配列である。
既定は `[]`(`src/notifications/config.ts:825`)。
`OMC_REPLY_DISCORD_USER_IDS`(カンマ区切り)が正しい ID を 1 つ以上含めば優先される(`:810-816`)。
空の場合は警告を出して Discord の返信受信を止める(`src/notifications/config.ts:896-907`、
`src/notifications/reply-listener.ts:897`、`:959`)。

**`notifications.reply.authorizedSlackUserIds`** は、
Slack からの返信を受け付けるユーザー ID(`/^[UW][A-Z0-9]{8,11}$/`)の配列である。
既定は `[]`(`src/notifications/config.ts:798`)。
`OMC_REPLY_SLACK_USER_IDS` が正しい ID を 1 つ以上含めば優先される(`:909-912`)。
空の場合はすべての返信を拒否する(`src/notifications/reply-listener.ts:1383-1391`)。

---

### `customIntegrations`

任意の webhook や CLI をイベント時に呼ぶための設定で、
ファイルの最上位に置く(型は `src/notifications/types.ts:279-327`)。
`getCustomIntegrationsConfig()`(`src/notifications/config.ts:1012-1053`)が読み込み、
`src/notifications/validation.ts` が検査し、
`sendCustomWebhook`(`src/notifications/dispatcher.ts:904`)と `sendCustomCli`(`src/notifications/dispatcher.ts:966`)が送る。
しかし、`getCustomIntegrationsForEvent` を呼ぶ唯一の関数 `dispatchCustomIntegrations`(`src/notifications/dispatcher.ts:998`)には、
テストと定義を除くと `src/` と `scripts/` に呼び出し元がない。
`notify()` は組み込みのプラットフォームにしか送らない(`src/notifications/index.ts:268`、
`src/notifications/dispatcher.ts:753-830`)。
このため、以下のキーはどれも読み込みと検査はされるが、イベントで連携が呼ばれることはない。
`configure-notifications` skill はイベントで動くものとしてこれらを書く(`skills/configure-notifications/SKILL.md:1065-1085`)。

**`customIntegrations.enabled`** は、カスタム連携全体のスイッチで、
`false` 以外なら有効とされる(`customIntegrations.enabled !== false`、
`src/notifications/config.ts:1050`、`:1062`)。
読み込む関数に呼び出し元がないため、実行時の効果はない。

**`customIntegrations.integrations[].id`** は、連携の識別子で、
`/^[a-zA-Z0-9_-]+$/` に合う必要がある(`src/notifications/validation.ts:17`、`:29-33`)。
重複すると警告が出る(`src/notifications/config.ts:1042-1047`)。
実行時の効果はない。

**`customIntegrations.integrations[].type`** は、
`'webhook'` か `'cli'` である(`src/notifications/validation.ts:37`)。
実行時の効果はない。

**`customIntegrations.integrations[].preset`** は、`openclaw` などのプリセット名で、
検査後のオブジェクトに残るだけである(`src/notifications/types.ts:312`)。
`rg "\.preset\b" src` が一致するのは HUD の設定(`src/hud/index.ts:305`)だけで、
連携の preset を使うコードはない。

**`customIntegrations.integrations[].enabled`** は、
連携ごとのスイッチである(`src/notifications/config.ts:1065`)。
実行時の効果はない。

**`customIntegrations.integrations[].events`** は、連携を呼ぶイベント名の配列で、
空でない文字列の配列でなければならない(`src/notifications/validation.ts:41-43`、
使用箇所 `src/notifications/config.ts:1065`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.url`** は、webhook の URL で、
`localhost` 以外は `https:` でなければならない(`src/notifications/validation.ts:68-86`、
使用箇所 `src/notifications/dispatcher.ts:912`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.method`** は、webhook の HTTP メソッドで、必須である。
値は `GET`、`POST`、`PUT`、`PATCH`、`DELETE`(`src/notifications/validation.ts:14`、`:91-94`、
使用箇所 `src/notifications/dispatcher.ts:932`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.headers.<name>`** は、webhook のヘッダーで、
値は CR、LF、NUL を含まない文字列でなければならない(`src/notifications/validation.ts:106-124`、
使用箇所 `src/notifications/dispatcher.ts:916`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.bodyTemplate`** は、
`{{var}}` を含められる webhook の本文テンプレートである(`src/notifications/validation.ts:130`、
使用箇所 `src/notifications/dispatcher.ts:923-924`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.timeout`** は、タイムアウト(ミリ秒)で、
1000〜60000 の範囲で指定する(`src/notifications/validation.ts:98-101`、`:186-189`)。
省略すると `integration.type === 'webhook' ? 10000 : 5000`(`src/notifications/config.ts:1028-1029`)。
使用箇所は `src/notifications/dispatcher.ts:928`、`:978`。
実行時の効果はない。

**`customIntegrations.integrations[].config.command`** は、cli 連携で実行する 1 つの実行ファイルで、
空白やシェルのメタ文字を含めない(`src/notifications/validation.ts:147-157`、
使用箇所 `src/notifications/dispatcher.ts:977`)。
実行時の効果はない。

**`customIntegrations.integrations[].config.args`** は、cli 連携の引数の配列で、
メタ文字や NUL を含めない(`src/notifications/validation.ts:163-180`、
使用箇所 `src/notifications/dispatcher.ts:974`)。
実行時の効果はない。

---

### `agents`

**`agents.sharedMemory.enabled`** を `false` にすると、
OMC の MCP サーバーが提供する `shared_memory_*` ツールが、
機能が止められていることを伝えるメッセージ(`src/tools/shared-memory-tools.ts:33`)を返すだけになる。
ファイルやキーがない場合や解析エラーの場合は `true` である(`src/lib/shared-memory.ts:63-73`、
判定は `src/tools/shared-memory-tools.ts:70,105,157,224,266`)。
このキーは `config.jsonc` の `agents.<name>.model` などとは別の設定で、
`isSharedMemoryEnabled()` はこのファイルだけを読み、`config.jsonc` は見ない。
書き手は見つからない。

**`agents.<other>`** は、`sharedMemory` 以外の `agents` の内容で、
このファイルについては `src/` と `scripts/` に読み手が見つからない。
エージェントのモデルの上書き(`agents.<key>.model`)は `config.jsonc` から読まれる(`scripts/lib/agent-model-config.mjs:128`、
`:140`、`:144`)ので、そちらに書く。

---

### `routing`

`src/` の `loadConfig()` は `routing` を `config.jsonc` から読むが、
フックスクリプトは `routing.forceInherit` と `routing.forceDelegation` をこのファイルとプロジェクトの `.omc/config.json` から読む。
`scripts/pre-tool-enforcer.mjs` の `loadOmcConfig()` は最初に存在したファイル 1 つだけを読むので、
グローバルの `.omc-config.json` があれば、
プロジェクトの `.omc/config.json` は参照されない(`scripts/pre-tool-enforcer.mjs:2637-2650`)。
どのキーも書き手は見つからない。

**`routing.forceInherit`** を `true` にすると、
フックは Task/Agent 呼び出しのモデルを指定せずセッションのモデルに任せ、
セッション開始時にモデルルーティングの上書きを通知する。
既定は `false`(キーなし)で、`true` だけが働く。
読み手は `scripts/pre-tool-enforcer.mjs:2637-2656`(`isForceInheritEnabled`、使用箇所 `:1311`、
`:1409-1410`、`:3389`、`:3499`。ほかに `:91-94`)、`scripts/session-start.mjs:964-976`、
`templates/hooks/session-start.mjs:802-815` で、いずれもプロジェクトの `.omc/config.json` も読む。
`pre-tool-enforcer` は最初に存在したファイルだけを読み、
`session-start` は両方のファイルの OR を取る。
`OMC_ROUTING_FORCE_INHERIT=true` は両方のフックで有効にするが、
`=false` で止められるのは `session-start` だけである(`scripts/session-start.mjs:979-980`、
`scripts/pre-tool-enforcer.mjs:2654`)。
`session-start` は、Bedrock、Vertex、Claude 以外のモデル、
Anthropic 以外の base URL を検出した場合にも自動で上書きを有効にする(`scripts/session-start.mjs:983-991`)。
`src/` 側(`src/config/loader.ts:100`、`:328-331`、
`src/features/delegation-enforcer.ts:279`)は `config.jsonc` の `routing.forceInherit` だけを読む。

**`routing.forceDelegation.enforce`** を `true` にすると、
生のツール呼び出しが一定時間内に一定回数を超えたときに拒否する仕組みが働く。
既定はオフで、`cfg.enforce !== true` なら何もしない(`scripts/lib/force-agent-delegation-preflight.mjs:95-98`、`:128`)。
呼び出しは `scripts/pre-tool-enforcer.mjs:3548-3552`。
コードのコメントは `.omc/config.json` で有効にすると書いているが、
グローバルのファイルが優先される(末尾の食い違いの表を参照)。

**`routing.forceDelegation.rules[].pattern`** は、規則が数えるツール名の正規表現で、
`^(?:pattern)$` として全体一致で使われる(`scripts/lib/force-agent-delegation-preflight.mjs:75-82`、`:136-138`)。

**`routing.forceDelegation.rules[].threshold.count`** は、時間幅の中で拒否に至る呼び出し回数で、
有限の正の数を指定する。
`0` や `threshold` のない規則は飛ばされ、
拒否をしない(`scripts/lib/force-agent-delegation-preflight.mjs:142-149`)。

**`routing.forceDelegation.rules[].threshold.windowSeconds`** は、回数を数える時間幅(秒)である。
既定は `DEFAULT_WINDOW_SECONDS = 120`(`scripts/lib/force-agent-delegation-preflight.mjs:37`)。
記録は 3600 秒保持される(`:36`)。
使用箇所は `:146-148`。

**`routing.forceDelegation.rules[].denyMessage`** は、拒否理由の文面である。
省略すると `[OMC] Force-agent-delegation: …` で始まる文面が生成される(`scripts/lib/force-agent-delegation-preflight.mjs:155-160`)。

**`routing.forceDelegation.rules[].bypassEnv`** は、規則ごとの回避用の環境変数名で、
その変数が `'1'` なら規則を飛ばす(`scripts/lib/force-agent-delegation-preflight.mjs:140`)。
既定値はなく、生成される拒否文は `ALLOW_RAW_READ` に言及する。

**`routing.<other>`** は、
`forceInherit` と `forceDelegation` 以外の `routing` のキー(`enabled`、`defaultTier` など)で、
このファイルについては `src/` と `scripts/` に読み手が見つからない。
これらは `config.jsonc` の `loadConfig()` だけが読む。

---

### `context.readBudget`

大きなファイルの全体を `Read` で読むことや、`cat` だけで出力することに対し、
警告してから拒否する仕組みの設定である。
読み手は `scripts/lib/read-budget-preflight.mjs`(`:83-90`)で、
`scripts/pre-tool-enforcer.mjs:3572-3578` から呼ばれる。
`routing.forceDelegation` と同じ `loadOmcConfig()` を使うので、
最初に存在したファイル(グローバルが先)だけが読まれる。
doctor はこのキーを未知のキーとして報告する。
どのキーも書き手は見つからない。

**`context.readBudget.enabled`** は、この仕組み全体のスイッチである。
キーがなければオンで、
`cfg.enabled === false` の場合だけオフになる(`scripts/lib/read-budget-preflight.mjs:365-366`)。
`OMC_READ_BUDGET=off` でもオフにできる(`:363`)。

**`context.readBudget.maxLines`** は、行数の上限で、
既定は `DEFAULT_MAX_LINES = 1500`(`scripts/lib/read-budget-preflight.mjs:55`)。
有限の正の数を指定する。
`OMC_READ_BUDGET_MAX_LINES`(`/^[1-9]\d*$/`)がファイルより優先される(`:98-103`)。

**`context.readBudget.maxBytes`** は、バイト数の上限で、
既定は `DEFAULT_MAX_BYTES = 45000`(`scripts/lib/read-budget-preflight.mjs:60`)。
行数より先に判定される。
`OMC_READ_BUDGET_MAX_BYTES` がファイルより優先される(`:105-110`)。

**`context.readBudget.mode`** は、動作の種類で、
既定は `DEFAULT_MODE = 'warn-then-deny'`(`scripts/lib/read-budget-preflight.mjs:61`)。
ほかに `deny` と `warn` を指定でき、それ以外の値は既定値になる(`:112-115`)。

**`context.readBudget.allowPaths`** は、制限の対象外とするパスの glob の配列で、
既定は `[]`(`scripts/lib/read-budget-preflight.mjs:144`)。
`*`、`**`、`?` を使え、cwd からの相対パスと絶対パスの両方と照合される。

---

### `bashHistory`

**`bashHistory`** を `false` にすると、
Bash ツールで実行したコマンドを `~/.bash_history` に追記しなくなる。
既定は追記する(`return true; // Default: enabled`、`scripts/post-tool-verifier.mjs:294-304`、使用箇所 `:1227`)。
win32 では追記しない。
値を変えるのは `false` だけである。
書き手は見つからない。

**`bashHistory.enabled`** は、同じ設定のオブジェクト形式で、
`false` にすると追記しなくなる(`scripts/post-tool-verifier.mjs:300`)。

---

### `delegationEnforcementLevel` と `enforcementLevel`

orchestrator が、ファイルを書き換えるツール呼び出しを検査する強さを決める。
読み手は `src/hooks/omc-orchestrator/index.ts:59-93` で、`<omc root>/config.json` を先に、
次にグローバルのファイルを見て、正しいレベルを持つ最初のファイルで止まる。
結果はディレクトリごとに 30 秒キャッシュされる(`:45`、`:62-67`)。
この関数を呼ぶのは `src/hooks/bridge.ts:2403` の `processPreToolUse` で、
登録済みの plugin フック(`scripts/pre-tool-enforcer.mjs`)はこの関数も orchestrator のモジュールも呼ばない。
どちらのキーも書き手は見つからない。

**`delegationEnforcementLevel`** は、`off`、`warn`、`strict` のいずれかで、
既定は `'warn'`(`src/hooks/omc-orchestrator/index.ts:72`、`:80`)。
`off` は書き込みの検査を省き、`warn` は警告し、`strict` は呼び出しを止める(使用箇所 `:467-517`)。

**`enforcementLevel`** は、`delegationEnforcementLevel` の別名で、
同じファイルに `delegationEnforcementLevel` がない場合だけ使われる(`config.delegationEnforcementLevel ?? config.enforcementLevel`、
`src/hooks/omc-orchestrator/index.ts:79`)。
値と既定値は同じである。

---

### `autoInvoke`

learner の skill 自動起動の設定である。
読み込む関数(`src/hooks/learner/auto-invoke.ts:41-61`)はあるが、
`rg "initAutoInvoke|loadInvocationConfig|shouldAutoInvoke" src scripts` で見つかるのは再 export(`src/hooks/learner/index.ts:27`)だけで、
呼び出し元がない。
どのキーも書き手は見つからない。

**`autoInvoke.enabled`** は、自動起動のスイッチで、
既定は `enabled: true`(`src/hooks/learner/auto-invoke.ts:32`)。
実行時の効果はない。

**`autoInvoke.confidenceThreshold`** は、自動起動に必要な確信度で、
既定は `confidenceThreshold: 80`(`src/hooks/learner/auto-invoke.ts:33`、`:55`)。
実行時の効果はない。

**`autoInvoke.maxAutoInvokes`** は、自動起動の回数上限で、
既定は `maxAutoInvokes: 3`(`src/hooks/learner/auto-invoke.ts:34`、`:56`)。
実行時の効果はない。

**`autoInvoke.cooldownMs`** は、自動起動の間隔(ミリ秒)で、
既定は `cooldownMs: 30000`(`src/hooks/learner/auto-invoke.ts:35`、`:57`)。
実行時の効果はない。

---

### `team.ops`

`omc-setup` skill が、
`team` オブジェクト全体を置き換える形でこのファイルに書く(`skills/omc-setup/phases/03-integrations.md:205-208`)。
しかし、このファイルの `team` を読むコードは `src/` と `scripts/` に見つからない。
`team.ops.defaultAgentType` は `config.jsonc` から読まれる(`src/cli/commands/team.ts:1102-1103`)が、
残りの 3 つは `config.jsonc` 側にもスキーマと型があるだけで、読み手は見つからない。

**`team.ops.maxAgents`** は、`src/` と `scripts/` に読み手が見つからない。
`rg maxAgents src scripts` で見つかるのは `config.jsonc` のスキーマ(`src/config/loader.ts:1465`)と型(`src/shared/types.ts:538`)だけである。

**`team.ops.defaultAgentType`** は、
このファイルについては `src/` と `scripts/` に読み手が見つからない。
`src/cli/commands/team.ts:1102-1103` が使う値は `loadConfig()`、つまり `config.jsonc` から読まれる。

**`team.ops.monitorIntervalMs`** は、
`src/` と `scripts/` に読み手が見つからない(`config.jsonc` のスキーマ `src/config/loader.ts:1471`、
型 `src/shared/types.ts:540` だけ)。
セットアップは `30000` を書く。

**`team.ops.shutdownTimeoutMs`** は、
`src/` と `scripts/` に読み手が見つからない(`config.jsonc` のスキーマ `src/config/loader.ts:1472`、
型 `src/shared/types.ts:541` だけ)。
セットアップは `15000` を書く。

---

### `wiki`

読み手は `loadWikiConfig()`(`src/hooks/wiki/session-hooks.ts:86-104`)で、
プロジェクトの `.omc/.omc-config.json` を先に、次にグローバルのファイルを見て、
`wiki` キーを持つ最初のファイルの値を既定値にマージする。
登録済みの SessionEnd フック `scripts/wiki-session-end.mjs` がこのモジュールを読み込む。
doctor はこのキーを未知のキーとして報告する。
どのキーも書き手は見つからない。

**`wiki.autoCapture`** を `false` にすると、セッション終了時の wiki への取り込みを行わない。
既定は `autoCapture: true`(`src/hooks/wiki/types.ts:181`、使用箇所 `src/hooks/wiki/session-hooks.ts:115`)。

**`wiki.staleDays`** は、ページを古いとみなす日数で、
既定は `staleDays: 30`(`src/hooks/wiki/types.ts:182`)。
`loadWikiConfig()` はこの値をマージする(`src/hooks/wiki/session-hooks.ts:96`)が、
値を使う唯一の関数 `lintWiki`(`src/hooks/wiki/lint.ts:36`、
`:51`)は既定値の設定で呼ばれる(`src/tools/wiki-tools.ts:228`)ため、ファイルの値は届かない。

**`wiki.maxPageSize`** は、ページの最大サイズで、
既定は `maxPageSize: 10_240`(`src/hooks/wiki/types.ts:183`)。
`wiki.staleDays` と同じ理由で、ファイルの値は `lintWiki`(`src/hooks/wiki/lint.ts:100`)に届かない。

---

### `autopilot`

**`autopilot.*`** は、このファイルについては `src/` と `scripts/` に読み手が見つからない。
autopilot の設定は `src/hooks/bridge.ts:795`、`:843` が `loadConfig().autopilot`、
つまり `config.jsonc` から読む。
`src/hooks/autopilot/pipeline-types.ts:135-136` のコメントは `.omc-config.json` に置くと書いている(末尾の食い違いの表を参照)。

---

### 読み手のないその他のトップレベルキー

次のキーは `config.jsonc` に属するか、すでに廃止されたもので、
このファイルから読むコードは `src/` と `scripts/` に見つからない。

**`features`** は、このファイルについては `src/` と `scripts/` に読み手が見つからない。
`loadConfig()` のファイルだけが読み、
doctor は既知のキーとして扱う(`src/cli/commands/doctor-conflicts.ts:605`)。

**`mcpServers`** は、このファイルについては `src/` と `scripts/` に読み手が見つからない。

**`permissions`** は、このファイルについては `src/` と `scripts/` に読み手が見つからない。

**`magicKeywords`** は、このファイルについては `src/` と `scripts/` に読み手が見つからない。
文書は `config.jsonc` に置くと説明している(`docs/GETTING-STARTED.md:359`)。

**`agentTiers`** は、`src/` と `scripts/` に読み手が見つからない。
`rg agentTiers src scripts` で見つかるのは、
ローカル変数(`src/features/model-routing/router.ts:260`)と doctor の既知キーの一覧(`src/cli/commands/doctor-conflicts.ts:620`)だけである。

**`defaultExecutionMode`** は、廃止されたキーで、
`src/` と `scripts/` に読み手が見つからない(`rg defaultExecutionMode src scripts` はコメント `src/cli/commands/doctor-conflicts.ts:616` だけに一致する)。
`omc-setup` skill はこのキーを削除し(`skills/omc-setup/phases/02-configure.md:125`)、
doctor は未知のキーとして報告する。

---

### `omc_config.hook.json` の全項目一覧

`<config dir>/omc_config.hook.json`(または `OMC_HOOK_CONFIG` が指すファイル)のキーである(型は `src/notifications/hook-config-types.ts:50-67`)。
このファイルは `notifications` または選ばれた `notificationProfiles.<name>` の上に重ねる層で、
ファイルがない、解析に失敗した、`enabled: false` のいずれの場合も層はないものとして扱われる。
読み込み結果はプロセスの間キャッシュされる(`src/notifications/hook-config.ts:31-53`)。
どのキーも `configure-notifications` skill が書く(`skills/configure-notifications/SKILL.md:882`)。

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `version` | number | — | — | 読み手なし | ファイル形式の版 |
| `enabled` | boolean | —(ファイルなしなら層なし) | `OMC_HOOK_CONFIG`(ファイルのパス) | 有効 | テンプレート層全体のスイッチ |
| `events.<event>.enabled` | boolean | — | — | 有効 | イベントの送信可否の上書き |
| `events.<event>.template` | string | — | — | 有効 | イベントの文面テンプレート |
| `events.<event>.platforms.<platform>.template` | string | — | — | 有効 | プラットフォーム別の文面テンプレート |
| `events.<event>.platforms.<platform>.enabled` | boolean | — | — | 読み手なし | プラットフォーム別の送信可否 |
| `defaultTemplate` | string | — | — | 有効 | 全イベント共通の既定テンプレート |

**`version`** は、ファイル形式の版で、型の上では `1` である。
`src/` と `scripts/` に読み手が見つからない(`rg "\.version" src/notifications` はフック設定の利用箇所に一致しない)。

**`enabled`** は、このファイル全体のスイッチで、
`false` にするとイベントの絞り込みとテンプレートの層を使わない(`src/notifications/hook-config.ts:43-46`)。
読み手は `src/notifications/hook-config.ts:43`、`src/notifications/config.ts:364`、
`src/notifications/index.ts:247`。
環境変数 `OMC_HOOK_CONFIG` はこのキーの値ではなく、
ファイルのパスを変える(`src/notifications/hook-config.ts:34`)。

**`events.<event>.enabled`** は、
`notifications.events.<event>.enabled` を上書きする(`src/notifications/hook-config.ts:105-113`)。
上書きは環境変数による補完より前に行われる(`src/notifications/config.ts:360-404`)。

**`events.<event>.template`** は、
そのイベントのメッセージを作る `{{var}}` 形式のテンプレートである(`src/notifications/hook-config.ts:82`、
使用箇所 `src/notifications/index.ts:253-255`)。

**`events.<event>.platforms.<platform>.template`** は、
そのイベントの特定プラットフォーム向けのテンプレートで、
イベントのテンプレートより優先される(`src/notifications/hook-config.ts:78-79`)。

**`events.<event>.platforms.<platform>.enabled`** は、
型には宣言されている(`src/notifications/hook-config-types.ts:36`)が、
`src/` と `scripts/` に読み手が見つからない。
`resolveEventTemplate` は `.template` だけを読み(`src/notifications/hook-config.ts:78-79`)、
設定のマージはイベント単位の `enabled` だけを写す(`:111`)。
`notifications` 側のイベント単位のプラットフォーム設定は「`notifications.events.<event>.<platform>.<field>`」の項を参照。

**`defaultTemplate`** は、
イベントにもプラットフォームにもテンプレートがない場合に使う共通のテンプレートである(`src/notifications/hook-config.ts:86`)。

---

### この設定面での文書とコードの食い違い

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| フックテンプレートによるプラットフォーム別の制御 | `skills/configure-notifications/SKILL.md:798-800` は、フックテンプレートで「どのイベントをどのプラットフォームに送るか制御できる」と説明する | `platforms.<platform>.enabled` は型に宣言されている(`src/notifications/hook-config-types.ts:35-36`)だけで読まれない。`resolveEventTemplate` は `.template` だけを使い(`src/notifications/hook-config.ts:78-79`)、マージはイベント単位の `enabled` だけを写す(`:111`) |
| `customIntegrations` | `skills/configure-notifications/SKILL.md:1060-1085` は `events: ["session-start", "session-end"]` を持つ連携を書き、イベントで動くものとして扱う | `dispatchCustomIntegrations`(`src/notifications/dispatcher.ts:998`)に呼び出し元がなく、`notify()` は組み込みのプラットフォームにだけ送る(`src/notifications/index.ts:268`) |
| `.omc-config.json` の `team` | `skills/omc-setup/phases/03-integrations.md:159,178` は「Configure Team Defaults in omc-config」として、team の設定を `.omc-config.json` に保存させる。doctor のコメント(`src/cli/commands/doctor-conflicts.ts:599-600`)もこれを omc-setup の team 設定の読み手として扱う | `team.ops.defaultAgentType` は `loadConfig()` からだけ読まれ(`src/cli/commands/team.ts:1102-1103`、`src/config/loader.ts:211-217` は `config.jsonc` と `omc.jsonc` だけを読む)、`maxAgents`、`monitorIntervalMs`、`shutdownTimeoutMs` には読み手がない |
| autopilot の設定の置き場所 | `src/hooks/autopilot/pipeline-types.ts:135-136` のコメントは、パイプラインの設定を `.omc-config.json` の `autopilot` キーに置くと書く | `src/hooks/bridge.ts:795,843` は `loadConfig().autopilot`(`config.jsonc` / `omc.jsonc`)を読む |
| `defaultExecutionMode` | `docs/MIGRATION.md:964-973` は、`~/.claude/.omc-config.json` に `"defaultExecutionMode": "ultrawork"` を書いて既定の実行モードを設定するよう説明する | 読み手はない(`src/cli/commands/doctor-conflicts.ts:616-618` のコメント)。`omc-setup` skill はこのキーを削除する(`skills/omc-setup/phases/02-configure.md:107-125`) |
| `routing.forceInherit` の置き場所 | `docs/GETTING-STARTED.md:247-258,380-390,409` は `routing` を `~/.config/claude-omc/config.jsonc` / `.claude/omc.jsonc` に書くと説明する | Task/Agent のモデルを決めるフックは `routing.forceInherit` を `.omc-config.json` と `.omc/config.json` からだけ読む(`scripts/pre-tool-enforcer.mjs:2637-2656`、`scripts/session-start.mjs:964-976`)。`config.jsonc` の値を読むのは `src/` 側だけ(`src/features/delegation-enforcer.ts:279`、`src/config/loader.ts:328-331`)で、文書の置き場所はフックの判定に届かない(`OMC_ROUTING_FORCE_INHERIT` を除く) |
| `routing.forceDelegation` の置き場所 | `scripts/lib/force-agent-delegation-preflight.mjs:8` と `scripts/pre-tool-enforcer.mjs:3547` のコメントは、`.omc/config.json` で有効にすると書く | `loadOmcConfig()` はグローバルの `.omc-config.json` を先に見て、存在すればそこで止まる(`scripts/pre-tool-enforcer.mjs:2638-2649`) |
| doctor の既知キーの一覧 | `src/cli/commands/doctor-conflicts.ts:597-600` は、一覧が「.omc-config.json を直接読むもの」を網羅すると書く | 実際に読まれる `context`(`scripts/lib/read-budget-preflight.mjs:86`)と `wiki`(`src/hooks/wiki/session-hooks.ts:95`)が一覧になく、正しい `context.readBudget` や `wiki` のブロックが未知のキーとして報告される |
| `config-stop-callback` のタグと `--webhook` | `src/cli/index.ts:291-294` はタグのオプションを「telegram/discord only」と説明し、`docs/REFERENCE.md:458` もタグを「Telegram/Discord stop callbacks」に限る。`--webhook` のヘルプは「Discord webhook URL」とだけ書く(`src/cli/index.ts:289`) | slack の分岐もタグのオプションを適用し(`src/cli/index.ts:580`)、実行時も Slack にタグを送る(`src/hooks/session-end/callbacks.ts:160`)。`--webhook` は slack と webhook の種類でも使われる(`src/cli/index.ts:408-432`、`:570-583`) |
| 返信設定の環境変数 | `getReplyConfig` の文書コメント(`src/notifications/config.ts:860-865`)は環境変数を 5 つ挙げる | この関数は `OMC_REPLY_SLACK_USER_IDS` も読む(`src/notifications/config.ts:910`) |

次の 2 点は食い違いではない。
`docs/REFERENCE.md:1233-1237` は `codeSimplifier` を `~/.omc/config.json` または XDG のパスに置くと説明しており、
コードと一致する(`.omc-config.json` ではない)。
また、`docs/HOOKS.md` と `docs/DELEGATION-ENFORCER.md` には、
この節のキーをどのファイルに置くかの記述がない(`docs/HOOKS.md` は `forceInherit` の動作と `agents.<name>.model` に触れるだけである)。
`docs/REFERENCE.md` がこの節の対象に触れるのは `claudeMdEnabled`(`:96-99`、
コードと一致)と `config-stop-callback` のタグ(`:456-478`)だけで、
`docs/GETTING-STARTED.md` が触れるのは `routing` だけである。

## HUD の設定(`settings.json` の `omcHud`)

OMC の HUD(Claude Code の statusLine に出る状態表示)は、
`<CLAUDE_CONFIG_DIR または ~/.claude>/settings.json` の `omcHud` オブジェクトと、
非推奨の旧形式ファイル `<同じディレクトリ>/.omc/hud-config.json` から設定を読む。
ディレクトリは `getClaudeConfigDir()` が決め、
`$CLAUDE_CONFIG_DIR`(前後の空白を除き、`~` を展開する)があればそれ、
なければ `~/.claude` である(`src/utils/config-dir.ts:36-44`)。
読むのはユーザー単位の `settings.json` だけで、
プロジェクトの `.claude/settings.json` や `settings.local.json` は参照しない(`src/hud/state.ts:73-75` が組み立てるパスは `join(getClaudeConfigDir(), "settings.json")` の 1 つだけである)。
設定は描画のたびに読み直され(`src/hud/index.ts:350`)、
使用量 API のポーリングごとにもう一度読まれる(`src/hud/usage-api.ts:494`)。
ファイルがない場合や JSON として不正な場合は `null` として扱う(`src/hud/state.ts:84-94`)。
`settings.json` の読み込み中に例外が出た場合は `[HUD] Failed to read settings.json:` をログに出し、
旧形式ファイルだけを使う(`src/hud/state.ts:382-387`)。
設定を書き込む関数として `writeHudConfig`(`src/hud/state.ts:458-499`。
合成済みの全項目を `settings.omcHud` に書く)と、
プリセットの要素を重ねてそれを呼ぶ `applyPreset`(`:504-519`)があるが、
どちらも `src/` と `scripts/` に呼び出し元がなく、`/hud` skill もこれらを呼ばない。
`omcHud` は手で編集する。

値は `readHudConfig`(`src/hud/state.ts:345-395`)と `mergeWithDefaults`(`:400-453`)によって、
次の順に決まる。

1. `settings.json` に真値の `omcHud` がある場合は旧形式ファイルと合成する(`:353`)。
   `elements`、`thresholds`、`contextLimitWarning`、`missionBoard` はキー単位で、
   旧形式の値の上に `settings.json` の値を重ねる(`:357-372`、補助関数は `:100-138`)。
   `labels` は両方を検査したうえで同じ順に重ねる(`:376-379`)。
   `locale` は `settings.json` の値が `en` か `zh-CN` ならそれを、
   そうでなければ旧形式の値を使う(`:373-375`)。
   残りの最上位キー(`preset`、`layout`、`rateLimitsProvider`、
   `elementOrder`、`maxWidth`、`wrapMode`、`staleTaskThresholdMinutes`、
   `usageApiPollIntervalMs`)は浅い展開 `{...legacyConfig, ...settings.omcHud}` で決まり、
   `settings.json` に書いたキーが旧形式のキーを丸ごと置き換える(`:354-356`)。
   `layout` や `rateLimitsProvider` の中身は合成されない。
2. `omcHud` がない場合(または例外が出た場合)は旧形式ファイルだけを使う(`:390-392`)。
   どちらもなければ `mergeWithDefaults({})` になる(`:394`)。
3. `mergeWithDefaults` が既定値と合成する。
   `preset` は未指定なら `'focused'` になる(`:401`)。
   `elements` は `DEFAULT_HUD_CONFIG.elements` < プリセットの要素 < 旧形式の `elements` < `settings.json` の `elements` の順に後のものが勝つ(`:423-427`)。
   このため、旧形式ファイルに書いた要素は `settings.json` で選んだプリセットより優先される。
   `PRESET_CONFIGS` にない名前のプリセットでは要素の上書きが `{}` になり(`:402`)、
   `focused` も重ならないまま `DEFAULT_HUD_CONFIG.elements` がそのまま使われる。
   このとき `preset` の値は未知の名前のまま残る。
   `thresholds` と `contextLimitWarning` は既定値の上にユーザーの値を重ね(`:428-438`)、
   `missionBoard` は `DEFAULT_MISSION_BOARD_CONFIG` と `DEFAULT_HUD_CONFIG.missionBoard` の上に重ねる(`:403-413`)。
   `locale` は有効な値でなければ `'en'` になり、
   `labels` は `resolveHudLabels` が決める(`:415-417`)。
   `staleTaskThresholdMinutes`、`usageApiPollIntervalMs`、`wrapMode` は `??` で既定値を補う。
   `elementOrder`、`rateLimitsProvider`(真値の場合だけ)、`maxWidth`(`!= null` の場合だけ)、
   `layout`(真値の場合だけ)は既定値を持たず、そのまま渡す(`:432-451`)。
4. 合成の後、`src/hud/index.ts:354-364` が、`maxWidth` が未設定なら端末の幅を入れ、
   その値が 0 より大きく `wrapMode` が `"truncate"` なら `"wrap"` に変える(`maxWidth` の節を参照)。

statusLine のコマンドはインストーラーが書く。
`src/installer/index.ts:2764-2776` は、
プロジェクトスコープの plugin の場合、`skipHud` オプションが指定された場合、
`.omc-config.json` の `hudEnabled` が `false` の場合に HUD の導入を省く。
`isHudEnabledInConfig()`(`:309-321`)は、
`.omc-config.json` がない場合や解析できない場合に有効とみなす。
導入する場合は `configureInstallerSettings`(`:804-866`)が `find-node.sh`、
`hud/omc-hud-cache.sh`、`hud/lib/config-dir.{sh,mjs}` をコピーし、
`buildStatusLineCommand`(`:220-245`)でコマンドを組み立てる。
Unix で既定の設定ディレクトリなら `sh ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hud/omc-hud-cache.sh ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hud/omc-hud.mjs`、
独自の設定ディレクトリなら `sh '<cacheWrapper>' '<omc-hud.mjs>'`、
コピーに失敗した場合は `find-node.sh` 経由または `node ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hud/omc-hud.mjs`、
Windows では `"<node>" "<omc-hud.mjs>"` である。
これを `statusLine = {type:'command', command}` として書くのは、
既存の statusLine がない場合か旧形式の OMC の文字列である場合だけで、
`--force` を付けても OMC が書いた statusLine しか上書きしない(`isOmcStatusLine`、`:334-345`、`:846-866`)。
一方、plugin のインストール後処理 `scripts/plugin-setup.mjs:61-77` は、
`hudEnabled` も `isOmcStatusLine` も確かめずに `settings.statusLine` を無条件で上書きする(Unix では `sh "<hud>/omc-hud-cache.sh" "<hud>/omc-hud.mjs"`、
Windows では `"<node>" "<hud>/omc-hud.mjs"`)。

Unix で導入されるコマンドは、
HUD 本体をキャッシュ用のラッパー `omc-hud-cache.sh`(ソースは `scripts/lib/hud-cache-wrapper.sh`)経由で起動する。
ラッパーはセッションごとのキャッシュ `statusline.<session>.txt` が `OMC_HUD_MIN_REFRESH_SECONDS`(既定 15 秒)より新しければ再計算せずにそれを返し、
更新はバックグラウンドのサブシェルで行う(`scripts/lib/hud-cache-wrapper.sh:13-40,340-361`)。
このため表示は最大で 15 秒古いことがある。

`omcHud` のキーを上書きする環境変数はない。
例外は、`maxWidth` が未設定のときの幅の候補になる `COLUMNS` だけである。
HUD に関係する環境変数は次のとおりである。

| 環境変数 | 既定値 | 読み手 | 効果 |
|---|---|---|---|
| `CLAUDE_CONFIG_DIR` | `~/.claude` | `src/utils/config-dir.ts:36-44`、`src/hud/index.ts:584-586` | `settings.json` と `.omc/hud-config.json` を読むディレクトリを決める。先頭の `.` を除いたベース名が `profile:` 要素の文字列になる |
| `COLUMNS` | なし | `src/hud/index.ts:355-359` | `maxWidth` が未設定で、stderr と stdout のどちらも TTY でないときの幅 |
| `OMC_DEBUG` | 未設定 | `src/hud/index.ts:236,256,457,486,593,627`、`src/hud/custom-rate-provider.ts:225,235`、`src/hud/usage-api.ts` | HUD の診断情報を stderr に出す |
| `OMC_HUD_UNBUILT_VERSION` | 未設定(ラッパーが継承した値を消す) | `scripts/lib/hud-wrapper-template.txt:104,188`、`src/hud/index.ts:498` | インストール済みの最新 OMC にビルド済みの HUD がない場合にだけラッパーが設定し、古い HUD が適切な更新案内を出す |
| `OMC_HUD_DISABLE_NPM_FALLBACK` | 未設定 | `scripts/lib/hud-wrapper-template.txt:236` | `"1"` でグローバルな npm インストールから HUD を読み込むのをやめる |
| `OMC_PLUGIN_ROOT` | 未設定 | `scripts/lib/hud-wrapper-template.txt:111-113` | `dist/hud/index.js` を探す最優先の場所 |
| `OMC_HUD_MIN_REFRESH_SECONDS` | `15` | `scripts/lib/hud-cache-wrapper.sh:13,346` | キャッシュがこの秒数より新しければ再計算せずに返す。`0` でこの近道を無効にする |
| `OMC_HUD_CACHE_DIR` | `$CONFIG_DIR/hud/cache` | `scripts/lib/hud-cache-wrapper.sh:28,48` | セッションごとのキャッシュ `statusline.<session>.txt` の置き場所 |
| `OMC_HUD_LOCK_STALE_SECONDS` | `10` | `scripts/lib/hud-cache-wrapper.sh:51` | 更新用のロックを古いとみなすまでの秒数 |
| `OMC_HUD_CACHE_TTL_SECONDS` | `604800` | `scripts/lib/hud-cache-wrapper.sh:52` | キャッシュファイルを掃除するまでの秒数 |
| `OMC_HUD_SWEEP_INTERVAL_SECONDS` | `300` | `scripts/lib/hud-cache-wrapper.sh:55` | キャッシュ全体の掃除の間隔 |
| `OMC_HUD_SYNC_REFRESH` | `0` | `scripts/lib/hud-cache-wrapper.sh:355` | `1` で更新をバックグラウンドのサブシェルではなく前面で行う |
| `CLAUDE_CODE_OAUTH_TOKEN`、`ANTHROPIC_BASE_URL`、`ANTHROPIC_AUTH_TOKEN`、`ANTHROPIC_API_KEY`、`MINIMAX_API_KEY`、`KIMI_API_KEY`、`CLAUDE_CODE_OAUTH_CLIENT_ID` | 未設定 | `src/hud/usage-api.ts:1005-1028,1107,2378-2384` | 組み込みの使用量プロバイダーと資格情報を選ぶ。組み込みプロバイダーを選ぶ `omcHud` のキーはない |

### 全項目一覧

既定値の列は `DEFAULT_HUD_CONFIG` の値である。
`elements.gitBranch`、`elements.gitStatus`、`elements.useBars`、`elements.agentsMaxLines` の 4 つは、
設定がないときに `focused` プリセットが重なるため実効値が異なり、括弧内にその値を示した。

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `preset` | `HudPreset` | `'focused'` | — | 有効 | 要素の表示の組み合わせ(プリセット) |
| `locale` | `HudLocale` | `'en'` | — | 有効 | ラベルの言語 |
| `staleTaskThresholdMinutes` | number | `10` | — | 有効 | 実行中のまま残ったエージェントを完了扱いにする分数 |
| `usageApiPollIntervalMs` | number | `90 * 1000` | — | 有効 | 使用量 API のポーリング間隔とキャッシュ期間 |
| `elementOrder` | `string[]` | 未設定 | — | 有効 | 主行の要素の順 |
| `maxWidth` | number | 未設定(実行時に端末幅を検出) | `COLUMNS`(未設定時の代替) | 有効 | 各行の最大桁数 |
| `wrapMode` | `'truncate' \| 'wrap'` | `'truncate'` | — | 有効 | 幅を超えた行を切り詰めるか折り返すか |
| `labels.context` | string | `'ctx'` | — | 有効 | コンテキスト要素の接頭辞 |
| `labels.tokens` | string | `'tok'` | — | 有効 | トークン使用量要素の接頭辞 |
| `labels.tool` | string | `'T'` | — | 有効 | ASCII 形式の呼び出し回数のツールのラベル |
| `labels.agent` | string | `'A'` | — | 有効 | ASCII 形式の呼び出し回数のエージェントのラベル |
| `labels.skill` | string | `'S'` | — | 有効 | ASCII 形式の呼び出し回数の skill のラベル |
| `labels.ralph` | string | `'ralph'` | — | 有効 | ralph 要素の接頭辞 |
| `labels.background` | string | `'bg'` | — | 有効 | バックグラウンドタスク要素の接頭辞 |
| `labels.thinking` | string | `'thinking'` | — | 有効 | `text` 形式の思考中表示の文字列 |
| `labels.model` | string | `'Model'` | — | 有効 | モデル要素のラベル |
| `labels.staged` | string | `'+'` | — | 有効 | git のステージ済みの印 |
| `labels.modified` | string | `'!'` | — | 有効 | git の変更ありの印 |
| `labels.untracked` | string | `'?'` | — | 有効 | git の未追跡の印 |
| `labels.ahead` | string | `'⇡'` | — | 有効 | git の上流より進んでいる印 |
| `labels.behind` | string | `'⇣'` | — | 有効 | git の上流より遅れている印 |
| `elements.cwd` | boolean | `false` | — | 有効 | 作業ディレクトリの表示 |
| `elements.cwdFormat` | `CwdFormat` | `'relative'` | — | 有効 | 作業ディレクトリの表示形式 |
| `elements.useHyperlinks` | boolean? | `false` | — | 有効 | 作業ディレクトリを OSC 8 リンクにする |
| `elements.gitRepo` | boolean | `false` | — | 有効 | `repo:<name>` の表示 |
| `elements.gitBranch` | boolean | `false`(`focused`: `true`) | — | 有効 | `branch:<name>` の表示 |
| `elements.gitStatus` | boolean | `false`(`focused`: `true`) | — | 有効 | 作業ツリーの状態の印の表示 |
| `elements.gitInfoPosition` | `'above' \| 'below'` | `'above'` | — | 有効 | git/情報行を主行の上下どちらに置くか |
| `elements.model` | boolean | `true` | — | 有効 | モデル名の表示 |
| `elements.modelFormat` | `ModelFormat` | `'versioned'` | — | 有効 | モデル名の表示形式 |
| `elements.effort` | boolean | `true` | — | 有効 | effort レベルの表示 |
| `elements.omcLabel` | boolean | `true` | — | 有効 | `[OMC#<version>]` の表示 |
| `elements.updateNotification` | boolean? | `true` | — | 有効 | 更新案内の表示 |
| `elements.rateLimits` | boolean | `true` | — | 有効 | 組み込みの 5h/週の使用量の表示と取得 |
| `elements.ralph` | boolean | `true` | — | 有効 | ralph の反復回数の表示 |
| `elements.autopilot` | boolean | `true` | — | 有効 | autopilot の段階の表示 |
| `elements.prdStory` | boolean | `true` | — | 有効 | 現在の PRD ストーリーの表示 |
| `elements.activeSkills` | boolean | `true` | — | 有効 | 実行中の skill の表示 |
| `elements.lastSkill` | boolean | `true` | — | 有効 | 最後に使った skill の表示 |
| `elements.contextBar` | boolean | `true` | — | 有効 | コンテキスト使用率の表示 |
| `elements.agents` | boolean | `true` | — | 有効 | 実行中のサブエージェントの表示 |
| `elements.agentsFormat` | `AgentsFormat` | `'multiline'` | — | 有効 | エージェントの表示形式 |
| `elements.agentsMaxLines` | number | `5`(`focused`: `3`) | — | 有効 | エージェント詳細行の上限 |
| `elements.backgroundTasks` | boolean | `true` | — | 有効 | バックグラウンドタスク数の表示 |
| `elements.todos` | boolean | `true` | — | 有効 | todo の進捗行の表示 |
| `elements.permissionStatus` | boolean | `false` | — | 有効 | 許可待ちの推定表示 |
| `elements.thinking` | boolean | `true` | — | 有効 | 拡張思考の表示 |
| `elements.thinkingFormat` | `ThinkingFormat` | `'text'` | — | 有効 | 思考中表示の形式 |
| `elements.apiKeySource` | boolean | `false` | — | 有効 | API キーの出所の表示 |
| `elements.account` | boolean | `false` | — | 有効 | アカウントのメールアドレスの表示 |
| `elements.hostname` | boolean | `false` | — | 有効 | ホスト名の表示 |
| `elements.profile` | boolean | `true` | — | 有効 | `profile:<name>` の表示 |
| `elements.missionBoard` | boolean? | `false` | — | 有効 | ミッションボードの有効化(旧名) |
| `elements.promptTime` | boolean | `true` | — | 有効 | 最後のプロンプト送信時刻の表示 |
| `elements.sessionHealth` | boolean | `true` | — | 有効 | セッション経過時間要素の表示条件 |
| `elements.showSessionDuration` | boolean? | `true` | — | 有効 | `session:<N>m` の表示 |
| `elements.showHealthIndicator` | boolean? | `true` | — | 読み手なし | 健全性の印(描画されない) |
| `elements.showTokens` | boolean? | `false` | — | 有効 | トークン使用量の表示 |
| `elements.enterpriseMode` | boolean? | 未設定(`undefined` は自動判定) | — | 有効 | エンタープライズモードの強制 |
| `elements.showEnterpriseCost` | boolean? | 未設定(`true` として扱う) | — | 有効 | エンタープライズの請求額の表示 |
| `elements.useBars` | boolean | `false`(`focused`: `true`) | — | 有効 | 進捗バーで描く |
| `elements.showCallCounts` | boolean? | `true` | — | 有効 | 呼び出し回数の表示 |
| `elements.callCountsFormat` | `CallCountsFormat` | `'auto'` | — | 有効 | 呼び出し回数の表示形式 |
| `elements.showLastTool` | boolean? | `false` | — | 有効 | 最後に使ったツール名の表示 |
| `elements.sessionSummary` | boolean | `false` | — | 有効 | AI によるセッション要約の生成と表示 |
| `elements.maxOutputLines` | number | `4` | — | 有効 | 出力全体の行数の上限 |
| `elements.safeMode` | boolean | `true` | — | 有効 | ANSI を除いた安全な出力 |
| `thresholds.contextWarning` | number | `70` | — | 有効 | コンテキスト要素が黄になる使用率 |
| `thresholds.contextCompactSuggestion` | number | `80` | — | 有効 | ` COMPRESS?` を付ける使用率 |
| `thresholds.contextCritical` | number | `85` | — | 有効 | 赤の ` CRITICAL` にする使用率 |
| `thresholds.ralphWarning` | number | `7` | — | 有効 | ralph 要素が黄になる反復回数 |
| `contextLimitWarning.threshold` | number | `80` | — | 有効 | `/compact` を促す警告行を出す使用率 |
| `contextLimitWarning.autoCompact` | boolean | `false` | — | 有効 | 警告文の変更と `compact-requested.json` の書き込み |
| `missionBoard.enabled` | boolean | `false` | — | 有効 | ミッションボードの有効化 |
| `missionBoard.maxMissions` | number | `2` | — | 有効 | 表示するミッション数 |
| `missionBoard.maxAgentsPerMission` | number | `3` | — | 有効 | ミッションごとのエージェント数 |
| `missionBoard.maxTimelineEvents` | number | `3` | — | 有効 | ミッションごとのタイムライン件数 |
| `missionBoard.persistCompletedForMinutes` | number | `20` | — | 有効 | 完了したミッションを残す分数 |
| `rateLimitsProvider.type` | `'custom'` | 未設定 | — | 有効 | カスタム使用量プロバイダーの有効化 |
| `rateLimitsProvider.command` | `string \| string[]` | —(必須) | — | 有効 | バケットを出力するコマンド |
| `rateLimitsProvider.timeoutMs` | number? | `800` | — | 有効 | コマンドの打ち切り時間 |
| `rateLimitsProvider.periods` | `string[]?` | 未設定(全バケット) | — | 有効 | 表示するバケットの `id` |
| `rateLimitsProvider.resetsAtDisplayThresholdPercent` | number? | `85` | — | 有効 | `resetsAt` を表示する使用率 |
| `layout.line1` | `string[]?` | `['hostname','cwd','gitRepo','gitBranch','gitStatus','apiKeySource','account','profile']` | — | 有効 | git/情報行の要素と順 |
| `layout.main` | `string[]?` | `DEFAULT_ELEMENT_ORDER.main`(`elementOrder` があればそれ) | — | 有効 | 主行の要素と順 |
| `layout.detail` | `string[]?` | `['missionBoard','agents','contextWarning','payloadWarning','updateHint','todos']` | — | 有効 | 詳細行の要素と順 |

### プリセットごとの要素の既定値

`PRESET_CONFIGS`(`src/hud/types.ts:828-1054`)の値を、`elements.*` の 46 キーについて並べた。
「—」はそのプリセットがキーを設定しないことを示し、
`DEFAULT_HUD_CONFIG` の値(またはレンダラーの `undefined` の扱い)が使われる。
`preset` を書かない場合は `focused` が適用されるので、
設定ファイルがないときの実効値は `DEFAULT_HUD_CONFIG` の列ではなく `focused` の列である。
両者が異なるのは `gitBranch`、`gitStatus`、`useBars`、
`agentsMaxLines` の 4 つである(`src/hud/types.ts:771-772,787,804` と `:879-880,896,912`)。

| 要素 | DEFAULT_HUD_CONFIG | minimal | focused | full | opencode | dense |
|---|---|---|---|---|---|---|
| `cwd` | `false` | `false` | `false` | `false` | `false` | `false` |
| `cwdFormat` | `'relative'` | `'folder'` | `'relative'` | `'relative'` | `'relative'` | `'relative'` |
| `useHyperlinks` | `false` | `false` | `false` | `false` | `false` | `false` |
| `gitRepo` | `false` | `false` | `false` | `true` | `false` | `true` |
| `gitBranch` | `false` | `false` | `true` | `true` | `true` | `true` |
| `gitStatus` | `false` | `false` | `true` | `true` | `false` | `true` |
| `gitInfoPosition` | `'above'` | `'above'` | `'above'` | `'above'` | `'above'` | `'above'` |
| `model` | `true` | `true` | `true` | `true` | `true` | `true` |
| `modelFormat` | `'versioned'` | `'versioned'` | `'versioned'` | `'versioned'` | `'versioned'` | `'versioned'` |
| `effort` | `true` | `true` | `true` | `true` | `true` | `true` |
| `omcLabel` | `true` | `true` | `true` | `true` | `true` | `true` |
| `updateNotification` | `true` | `true` | `true` | `true` | `true` | `true` |
| `rateLimits` | `true` | `true` | `true` | `true` | `false` | `true` |
| `ralph` | `true` | `true` | `true` | `true` | `true` | `true` |
| `autopilot` | `true` | `true` | `true` | `true` | `true` | `true` |
| `prdStory` | `true` | `false` | `true` | `true` | `false` | `true` |
| `activeSkills` | `true` | `true` | `true` | `true` | `true` | `true` |
| `lastSkill` | `true` | `true` | `true` | `true` | `true` | `true` |
| `contextBar` | `true` | `false` | `true` | `true` | `true` | `true` |
| `agents` | `true` | `true` | `true` | `true` | `true` | `true` |
| `agentsFormat` | `'multiline'` | `'count'` | `'multiline'` | `'multiline'` | `'codes'` | `'multiline'` |
| `agentsMaxLines` | `5` | `0` | `3` | `10` | `0` | `5` |
| `backgroundTasks` | `true` | `false` | `true` | `true` | `false` | `true` |
| `todos` | `true` | `true` | `true` | `true` | `true` | `true` |
| `permissionStatus` | `false` | `false` | `false` | `false` | `false` | `false` |
| `thinking` | `true` | `false` | `true` | `true` | `true` | `true` |
| `thinkingFormat` | `'text'` | `'text'` | `'text'` | `'text'` | `'text'` | `'text'` |
| `apiKeySource` | `false` | `false` | `false` | `true` | `false` | `true` |
| `account` | `false` | `false` | `false` | `false` | `false` | `false` |
| `hostname` | `false` | `false` | `false` | `false` | `false` | `false` |
| `profile` | `true` | `true` | `true` | `true` | `true` | `true` |
| `missionBoard` | `false` | `false` | `false` | `false` | `false` | `false` |
| `promptTime` | `true` | `false` | `true` | `true` | `true` | `true` |
| `sessionHealth` | `true` | `false` | `true` | `true` | `true` | `true` |
| `showSessionDuration` | `true` | `true` | `true` | `true` | `true` | `true` |
| `showHealthIndicator` | `true` | `true` | `true` | `true` | `true` | `true` |
| `showTokens` | `false` | `false` | `false` | `false` | `false` | `false` |
| `enterpriseMode` | (なし) | — | — | — | — | — |
| `showEnterpriseCost` | (なし) | — | — | — | — | — |
| `useBars` | `false` | `false` | `true` | `true` | `false` | `true` |
| `showCallCounts` | `true` | `false` | `true` | `true` | `true` | `true` |
| `callCountsFormat` | `'auto'` | — | — | — | — | — |
| `showLastTool` | `false` | `false` | `false` | `false` | `false` | `false` |
| `sessionSummary` | `false` | `false` | `false` | `false` | `false` | `false` |
| `maxOutputLines` | `4` | `2` | `4` | `12` | `4` | `6` |
| `safeMode` | `true` | `true` | `true` | `true` | `true` | `true` |

`focused` と比べた各プリセットの違いは次のとおりである。

- `minimal` は git の表示、`prdStory`、`contextBar`、`backgroundTasks`、
  `thinking`、`promptTime`、`sessionHealth`、`showCallCounts` を外し、
  `agentsFormat: 'count'`、`cwdFormat: 'folder'`、出力 2 行にする。
- `full` は `gitRepo` と `apiKeySource` を加え、`agentsMaxLines: 10`、出力 12 行にする。
- `opencode` は `rateLimits`、`gitStatus`、`prdStory`、`backgroundTasks`、`useBars` を外し、
  `agentsFormat: 'codes'` にする。
- `dense` は `gitRepo` と `apiKeySource` を加え、`agentsMaxLines: 5`、出力 6 行にする。

`cwd`、`hostname`、`account`、`permissionStatus`、`missionBoard`、`showTokens`、`showLastTool`、
`sessionSummary` を有効にするプリセットはない。

---

### `preset`

**`preset`** は、
`DEFAULT_HUD_CONFIG.elements` と明示した `elements` の間に重なる要素の組み合わせ(プリセット)を選ぶ。
既定値は `'focused'`(`src/hud/types.ts:763`)で、
未指定でも `mergeWithDefaults` が `'focused'` を補う(`src/hud/state.ts:401`)。
型 `HudPreset` が定める値は `'minimal'`、`'focused'`、`'full'`、`'opencode'`、
`'dense'` の 5 つである(`src/hud/types.ts:500`)。
それ以外の文字列も拒否されずに受け入れられ、要素の上書きは `{}` になる(`src/hud/state.ts:402`)。
その場合は `focused` も重ならないので、`gitBranch` と `gitStatus` が非表示、
`useBars` が `false`、`agentsMaxLines` が `5` という `DEFAULT_HUD_CONFIG` そのままの表示になり、
`preset` の値は未知の名前のまま残る。
旧形式ファイルの `elements` はプリセットより後に重なるため、
`settings.json` でプリセットを変えても旧形式ファイルに書いた要素の値が勝つ。
読み手は `src/hud/state.ts:401-402` で、ほかに `src/hud/index.ts:305` が、
TTY から標準入力なしで `omc hud` を実行したときの診断表示 `[OMC] HUD v<ver> | preset: <preset>` にこの値を出す。

---

### `locale`

**`locale`** は HUD のラベルの言語を切り替える。
既定値は `'en'`(`src/hud/types.ts:764`)で、
受け付ける値は `'en'` と `'zh-CN'` だけである(`src/hud/types.ts:541,601-603`)。
それ以外の値は無視され、`settings.json` の値が不正なら旧形式ファイルの値を、
それも不正なら `'en'` を使う(`src/hud/state.ts:373-375,415-417`)。
`zh-CN` では、たとえば `ctx` が `上下文` になる。
最終的なラベルは `resolveHudLabels` が `DEFAULT_HUD_LABELS`、言語ごとの表、
ユーザーの `labels` の順に重ねて決める(`src/hud/types.ts:620-629`)。

---

### `staleTaskThresholdMinutes`

**`staleTaskThresholdMinutes`** は、transcript 上で実行中のまま残っているエージェントを、
この分数が過ぎたら完了扱いにしてエージェントの表示から外す。
既定値は `10`(`src/hud/types.ts:818`)で、値の検証はない。
読み手は `src/hud/index.ts:378` から呼ばれる `src/hud/transcript.ts:331-340` である。
transcript の解析側には独自の代替値 30 があるが、
それはオプションが渡されない場合だけに適用され(`src/hud/transcript.ts:331`)、
`src/hud/index.ts:378` は常に値を渡すので適用されることはない。
`src/hud/types.ts:742` のコメント `// Default 30` と `skills/hud/SKILL.md:206` の例の `30` は、
実際の既定値と食い違っている。

---

### `usageApiPollIntervalMs`

**`usageApiPollIntervalMs`** は、`5h:`/`wk:` の使用量表示に使う組み込みの使用量 API について、
ポーリング間隔と成功時のキャッシュ期間をミリ秒で決める。
失敗時のバックオフの基準にも使われる。
既定値は `90 * 1000`(`DEFAULT_HUD_USAGE_POLL_INTERVAL_MS`、`src/hud/types.ts:760,824`)である。
有限の正の数だけを受け付け、`1000` 未満は `1000` に引き上げ、
不正な値は `90000` に置き換える(`src/hud/usage-api.ts:483-490`)。
読み手は `src/hud/usage-api.ts:492-498` である。
組み込みプロバイダーの選択と資格情報は `omcHud` のキーではなく、
`CLAUDE_CODE_OAUTH_TOKEN` や `ANTHROPIC_API_KEY` などの環境変数で決まる。

---

### `elementOrder`

**`elementOrder`** は主行の要素の順だけを変える。
既定値はなく、未設定なら `DEFAULT_ELEMENT_ORDER.main`(`src/hud/types.ts:725-730`)の順になる。
値は主行の要素名の配列で、未知の名前と重複は捨てられ、
配列に含まれない名前は既定の順で末尾に足される(`src/hud/render.ts:63-83`)。
読み手は `src/hud/render.ts:591` で、`layout.main` が設定されている場合は無視される。

---

### `maxWidth`

**`maxWidth`** は出力の各行の最大桁数を決め、超えた行を `...` 付きで切り詰めるか、
`wrapMode` に従って折り返す(`src/hud/render.ts:663-681`)。
0 より大きい値で幅を制限し、`0` 以下で制限を外す(`src/hud/render.ts:203,677`)。
既定値はなく、未設定の場合は描画の前に `process.stderr.columns || process.stdout.columns || parseInt($COLUMNS) || 0` が入る(`src/hud/index.ts:354-364`)。
つまり環境変数 `COLUMNS` は、stderr と stdout のどちらも TTY でないときの代替である。
こうして入った値が 0 より大きく `wrapMode` が `"truncate"` なら、`wrapMode` は `"wrap"` に変わる。
合成後の値は既定値と区別できないので、`"wrapMode": "truncate"` を明示していても折り返しになる。
切り詰めにしたい場合は `maxWidth` を明示する。
処理の順は、幅に合わせた折り返しまたは切り詰め、
`elements.maxOutputLines` による行数の制限、`maxWidth` での再度の切り詰めである。

---

### `wrapMode`

**`wrapMode`** は、`maxWidth` を超えた行を切り詰める(`'truncate'`)か、
要素の区切り ` | ` の位置で折り返す(`'wrap'`)かを選ぶ。
既定値は `'truncate'`(`src/hud/types.ts:825`)で、それ以外の値は切り詰めとして扱われる。
読み手は `src/hud/render.ts:205` である。
`maxWidth` が未設定で端末の幅が取れた場合は、
明示した値にかかわらず `src/hud/index.ts:362` で `'wrap'` に変わる。

---

### `labels`

`labels` は HUD に出る短い文字列を差し替える。
残るのは `HUD_LABEL_KEYS` の 14 キーのうち空でない文字列の値だけで、
未知のキーや文字列以外の値は黙って捨てられる(`src/hud/types.ts:597-618`)。
長さの上限も制御文字の除去もなく、値はエスケープされずにそのまま描画される。
重なる順は `DEFAULT_HUD_LABELS` < `locale` の表 < ユーザーの値で、
旧形式ファイルと `settings.json` の両方にあれば `settings.json` が勝つ。
環境変数による上書きはない。
以下の既定値は `en` のもので、`zh-CN` の値は `src/hud/types.ts:579-594` にある。

**`labels.context`** はコンテキスト使用率の要素の接頭辞(`ctx:67%` の `ctx`)を変える。
既定値は `'ctx'`、`zh-CN` では `'上下文'` で、
読み手は `src/hud/elements/context.ts:137,158` である。
コンテキスト上限の警告行は `ctx` を直接書いており、
この値を使わない(`src/hud/elements/context-warning.ts:41`)。

**`labels.tokens`** はトークン使用量の要素の接頭辞(`tok:i1.2k/o340` の `tok`)を変える。
既定値は `'tok'`、`zh-CN` では `'令牌'` で、読み手は `src/hud/elements/token-usage.ts:22` である。

**`labels.tool`** は、呼び出し回数を ASCII 形式で表示するときのツール数のラベルである。
既定値は `'T'`、`zh-CN` では `'工具'` で、読み手は `src/hud/elements/call-counts.ts:30` である。

**`labels.agent`** は、呼び出し回数を ASCII 形式で表示するときのエージェント数のラベルである。
既定値は `'A'`、`zh-CN` では `'智能体'` で、読み手は `src/hud/elements/call-counts.ts:31` である。

**`labels.skill`** は、呼び出し回数を ASCII 形式で表示するときの skill 数のラベルである。
既定値は `'S'`、`zh-CN` では `'技能'` で、読み手は `src/hud/elements/call-counts.ts:32` である。

**`labels.ralph`** は ralph の反復回数の要素の接頭辞(`ralph:3/10`)を変える。
既定値は `'ralph'`、`zh-CN` では `'循环'` で、読み手は `src/hud/elements/ralph.ts:44` である。

**`labels.background`** はバックグラウンドタスクの要素の接頭辞(`bg:3/5`)を変える。
既定値は `'bg'`、`zh-CN` では `'后台'` で、読み手は `src/hud/elements/background.ts:45,85` である。

**`labels.thinking`** は、
`elements.thinkingFormat` が `text` のときに思考中の表示として出す文字列である。
既定値は `'thinking'`、`zh-CN` では `'思考'` で、読み手は `src/hud/elements/thinking.ts:35` である。

**`labels.model`** はモデルの要素が使うラベルである。
既定値は `'Model'`、`zh-CN` では `'模型'` で、読み手は `src/hud/elements/model.ts:86` である。

**`labels.staged`** は git の状態表示でステージ済みの変更を示す印である。
既定値は `'+'`、`zh-CN` では `'已暂存'` で、読み手は `src/hud/elements/git.ts:268` である。

**`labels.modified`** は git の状態表示で未ステージの変更を示す印である。
既定値は `'!'`、`zh-CN` では `'已修改'` で、読み手は `src/hud/elements/git.ts:269` である。

**`labels.untracked`** は git の状態表示で未追跡のファイルを示す印である。
既定値は `'?'`、`zh-CN` では `'未跟踪'` で、読み手は `src/hud/elements/git.ts:270` である。

**`labels.ahead`** はブランチが上流より進んでいることを示す印である。
既定値は `'⇡'`、`zh-CN` では `'领先'` で、読み手は `src/hud/elements/git.ts:271` である。

**`labels.behind`** はブランチが上流より遅れていることを示す印である。
既定値は `'⇣'`、`zh-CN` では `'落后'` で、読み手は `src/hud/elements/git.ts:272` である。

---

### `elements`

`elements` は個々の表示要素の有無と書式を決める(型は `HudElementConfig`、
`src/hud/types.ts:631-679`、既定値は `:766-811`)。
値は `DEFAULT_HUD_CONFIG.elements`、プリセット、旧形式ファイル、`settings.json` の順に重なる。
設定がない場合でも `focused` プリセットが重なるため、
`gitBranch`、`gitStatus`、`useBars` は `true`、`agentsMaxLines` は `3` になる。
以下の段落の既定値は `DEFAULT_HUD_CONFIG` の値で、プリセットごとの値は前掲の表にある。
`layout` と `elementOrder` で使う要素名は一部のキー名と異なる(`permission` と `permissionStatus`、
`session` と `sessionHealth`、`tokens` と `showTokens`、`prd` と `prdStory`、`skills` と `activeSkills`、
`background` と `backgroundTasks`、`callCounts` と `showCallCounts`、`lastTool` と `showLastTool`)。
環境変数で上書きできる要素はない。

**`elements.cwd`** は作業ディレクトリを git/情報行に表示する(layout 名 `cwd`)。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/render.ts:255` である。

**`elements.cwdFormat`** は作業ディレクトリの表示形式を選ぶ。
`'relative'`(ホームからの相対)、`'absolute'`(絶対パス)、
`'folder'`(フォルダ名だけ)を受け付ける(`src/hud/types.ts:529`)。
既定値は `'relative'` で、`minimal` だけが `'folder'` にする。
読み手は `src/hud/render.ts:258` と `src/hud/elements/cwd.ts:62-82` である。

**`elements.useHyperlinks`** は作業ディレクトリの表示を OSC 8 の `file://` ハイパーリンクで包む。
既定値は `false` で、読み手は `src/hud/render.ts:259` と `src/hud/elements/cwd.ts:102` である。

**`elements.gitRepo`** は `repo:<name>` を表示する。
複数のリポジトリを含む親ディレクトリでは、git の各表示の代わりに複数リポジトリの要約を出す。
既定値は `false` で、`full` と `dense` が有効にする。
読み手は `src/hud/render.ts:267-276` である。

**`elements.gitBranch`** は `branch:<name>` を表示する。
`DEFAULT_HUD_CONFIG` の値は `false` だが、
`focused`、`full`、`opencode`、`dense` が `true` にするので、
設定がない場合の実効値は `true` である。
読み手は `src/hud/render.ts:279` である。

**`elements.gitStatus`** は作業ツリーの状態の印(`labels` の `+ ! ? ⇡ ⇣`)を表示する。
`DEFAULT_HUD_CONFIG` の値は `false` だが、`focused`、`full`、`dense` が `true` にするので、
設定がない場合の実効値は `true` である。
`minimal` と `opencode` では `false` である。
読み手は `src/hud/render.ts:284` である。

**`elements.gitInfoPosition`** は git/情報行を主行の上(`'above'`)と下(`'below'`)のどちらに置くかを選ぶ。
既定値は `'above'` で、読み手は `src/hud/render.ts:645-661` である。

**`elements.model`** は、標準入力でモデル名が渡された場合にそれを表示する。
既定値は `true` で、読み手は `src/hud/render.ts:293` である。

**`elements.modelFormat`** はモデル名の形式を `'short'`(`Opus`)、`'versioned'`(`Opus 4.8`)、
`'full'`(`stdin.model.id` の生の ID)から選ぶ(`src/hud/types.ts:537`)。
既定値は `'versioned'` で、
読み手は `src/hud/render.ts:290-297` と `src/hud/elements/model.ts:52,68` である。

**`elements.effort`** は標準入力から得た effort レベルを表示する。
既定値は `true` で、読み手は `src/hud/render.ts:302` である。

**`elements.omcLabel`** は `[OMC#<version>]` を表示する(ローカルのランタイムでは末尾に `L` が付く)。
既定値は `true` で、読み手は `src/hud/render.ts:338` である。

**`elements.updateNotification`** は、更新がある場合に OMC のラベルへ `-> <ver> omc update` を付け、
`[Claude#…] -> … claude update` の要素と更新案内の詳細行を加える。
既定値は `true` で、明示的な `false` だけが無効にする。
読み手は `src/hud/render.ts:307,343,567` である。

**`elements.rateLimits`** は組み込みの 5 時間と週の使用量を表示する。
`false` にすると使用量 API の呼び出しを省き、
標準入力の `rate_limits` も捨てる(`src/hud/index.ts:430-437`)。
`rateLimitsProvider` のカスタムバケットは `rateLimitsProvider.type === 'custom'` だけで決まるので、
`false` でも実行され表示される(`src/hud/index.ts:440-443`、`src/hud/render.ts:396`)。
同じ期間について標準入力と API の両方に値がある場合(リセット時刻の差が 60 秒以内)、
高い方の割合を表示する(`src/hud/index.ts:98-151`)。
既定値は `true` で、`opencode` だけが `false` にする。
読み手は `src/hud/index.ts:431-437` と `src/hud/render.ts:370` である。

**`elements.ralph`** は ralph の実行中に `ralph:<iter>/<max>` を表示する。
既定値は `true` で、読み手は `src/hud/render.ts:456` である。

**`elements.autopilot`** は autopilot の実行中にその段階を表示する。
既定値は `true` で、読み手は `src/hud/render.ts:461` である。

**`elements.prdStory`** は現在の PRD ストーリーを表示する(layout 名 `prd`)。
既定値は `true` で、`minimal` と `opencode` は `false` にする。
読み手は `src/hud/render.ts:466` である。

**`elements.activeSkills`** は実行中の ralph や ultrawork の skill の要素を表示する(layout 名 `skills`)。
`lastSkill` が有効なら、最後に使った skill もこの要素に含める。
既定値は `true` で、読み手は `src/hud/render.ts:471-478` である。

**`elements.lastSkill`** は `skill:<name>` を表示する。
独立した要素として出るのは `activeSkills` が無効の場合だけである。
既定値は `true` で、`undefined` も `true` として扱う。
読み手は `src/hud/render.ts:475,480` である。

**`elements.contextBar`** はコンテキストウィンドウの使用率を、
`thresholds` に従って色を付けて表示する。
既定値は `true` で、`minimal` は `false` にする。
読み手は `src/hud/render.ts:485` である。

**`elements.agents`** は実行中のサブエージェントを表示する(主行の見出しと、`multiline` 形式では詳細行)。
既定値は `true` で、読み手は `src/hud/render.ts:504` である。

**`elements.agentsFormat`** はエージェントの表示形式を `'count'`、`'codes'`、`'codes-duration'`、
`'detailed'`、`'descriptions'`、`'tasks'`、`'multiline'` から選ぶ(`src/hud/types.ts:512`)。
空の値は `'codes'` になる。
既定値は `'multiline'` で、`minimal` は `'count'`、`opencode` は `'codes'` にする。
読み手は `src/hud/render.ts:505-516` である。

**`elements.agentsMaxLines`** は `multiline` 形式のエージェント詳細行の上限である。
`DEFAULT_HUD_CONFIG` の値は `5` だが、`focused` が `3` にするので、
設定がない場合の実効値は `3` である。
`full` は `10`、`dense` は `5` にする。
`agentsMaxLines || 5`(`src/hud/render.ts:508`)なので、`0` などの偽値は `5` になる。
`minimal` と `opencode` の `0` が問題にならないのは、
この 2 つが `multiline` 形式を使わないためである。

**`elements.backgroundTasks`** は `bg:<running>/5` を表示する。
既定値は `true` で、`minimal` と `opencode` は `false` にする。
読み手は `src/hud/render.ts:520` である。

**`elements.todos`** は todo の進捗を詳細行として加える。
既定値は `true` で、読み手は `src/hud/render.ts:578` である。

**`elements.permissionStatus`** は許可待ちの状態を推定して表示する(layout 名 `permission`)。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/render.ts:403` である。

**`elements.thinking`** は拡張思考の表示を出す。
既定値は `true` で、`minimal` は `false` にする。
読み手は `src/hud/render.ts:408` である。

**`elements.thinkingFormat`** は思考中の表示形式を `'bubble'`、
`'brain'`、`'face'`(それぞれ絵文字 1 文字)、
`'text'`(`labels.thinking` の文字列)から選ぶ(`src/hud/types.ts:521`)。
既定値は `'text'` で、読み手は `src/hud/render.ts:411` と `src/hud/elements/thinking.ts:28-35` である。

**`elements.apiKeySource`** は API キーの出所(project、global、env)を表示する。
既定値は `false` で、`full` と `dense` が有効にする。
読み手は `src/hud/render.ts:322` と `src/hud/index.ts:578-580` である。

**`elements.account`** はログイン中の Claude アカウントのメールアドレスを表示する。
画面共有を考えて明示的な有効化を必要とし、既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/render.ts:327` である。

**`elements.hostname`** はマシンのホスト名を git/情報行に表示する。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/render.ts:250` である。

**`elements.profile`** は、`CLAUDE_CONFIG_DIR` が設定されている場合に `profile:<name>` を表示する。
名前は設定ディレクトリのベース名から先頭の `.` を除いたものである(`src/hud/index.ts:584-586`)。
既定値は `true` で、読み手は `src/hud/render.ts:332` である。

**`elements.missionBoard`** はミッションボードの詳細行を有効にする旧名で、
`missionBoard.enabled` があればそちらが優先される。
`missionBoard.enabled` が未指定のときの判定は、プリセットと合成した後の値ではなく、
ユーザーが書いた `elements.missionBoard` を見る(`src/hud/state.ts:405`)。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/state.ts:405`、`src/hud/index.ts:525`、`src/hud/render.ts:551` である。

**`elements.promptTime`** は最後にプロンプトを送信した時刻を表示する。
既定値は `true` で、`minimal` は `false` にする。
読み手は `src/hud/render.ts:417` である。

**`elements.sessionHealth`** はセッション経過時間の要素(layout 名 `session`)を出すかどうかを決める外側の条件である。
既定値は `true` で、`minimal` は `false` にする。
読み手は `src/hud/render.ts:422` である。
色の境界(120 分超またはコンテキスト 85 超で赤、
60 分超または 70 超で黄)は `src/hud/index.ts:274-276` に直接書かれており、`thresholds` に従わない。

**`elements.showSessionDuration`** は `session:<N>m` を緑、黄、赤のいずれかの色で表示する。
既定値は `true` で、`undefined` も `true` として扱う。
読み手は `src/hud/render.ts:423` である。

**`elements.showHealthIndicator`** は既定値 `true` を持つが、
`src/` と `scripts/` に読み手が見つからない。
`renderSession`(`src/hud/elements/session.ts:15-23`)は色付きの健全性の印を描かず、
その印を説明しているのは `src/hud/types.ts:667` のコメントだけである。

**`elements.showTokens`** は transcript から求めたトークン使用量を表示する(layout 名 `tokens`)。
`=== true` の場合だけ有効になる。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/render.ts:438,447` である。

**`elements.enterpriseMode`** はエンタープライズモードを強制的にオンまたはオフにする。
既定値にもプリセットにも含まれず、未設定なら自動判定で、`subscriptionType === 'enterprise'` か、
レート階層が `/claude_zero/i` に一致する場合にオンになる。
読み手は `src/hud/render.ts:355-360` である。
エンタープライズモードで `enterpriseSpentUsd` がある場合は、
5h/wk の要素の代わりに `enterpriseCost` が出る(`src/hud/render.ts:367-370,430-437`)。

**`elements.showEnterpriseCost`** はエンタープライズモードで請求額を表示する(layout 名 `enterpriseCost`)。
この表示は 5h/wk の使用量を置き換える。
既定値にもプリセットにも含まれず、未設定は `true` として扱い、`false` だけが無効にする。
読み手は `src/hud/render.ts:430` である。

**`elements.useBars`** はコンテキストと使用量を、割合の数字だけでなく進捗バーで描く。
`DEFAULT_HUD_CONFIG` の値は `false` だが、`focused`、`full`、`dense` が `true` にするので、
設定がない場合の実効値は `true` である。
`minimal` と `opencode` では `false` である。
読み手は `src/hud/render.ts:373,486` である。

**`elements.showCallCounts`** はツール、エージェント、
skill の呼び出し回数を表示する(layout 名 `callCounts`)。
既定値は `true` で、`undefined` も `true` として扱う。
`minimal` は `false` にする。
読み手は `src/hud/render.ts:525` である。

**`elements.callCountsFormat`** は呼び出し回数の表示形式を `'auto'`、`'emoji'`(絵文字のアイコン)、
`'ascii'`(`labels.tool`、`labels.agent`、`labels.skill` のラベル)から選ぶ(`src/hud/types.ts:539`)。
`'auto'` は `win32` か WSL のときに ASCII を選ぶ。
既定値は `'auto'` で、設定するプリセットはない。
読み手は `src/hud/render.ts:531` と `src/hud/elements/call-counts.ts:18-21` である。

**`elements.showLastTool`** は最後に使ったツール名を表示する(layout 名 `lastTool`)。
`=== true` の場合だけ有効になる。
既定値は `false` で、読み手は `src/hud/render.ts:537` である。

**`elements.sessionSummary`** は AI が生成したセッションの要約を表示する。
有効にすると、HUD が `scripts/session-summary.mjs`(`claude -p` を使う)をバックグラウンドで起動する。
既定値は `false` で、有効にするプリセットはない。
読み手は `src/hud/index.ts:503-522` と `src/hud/render.ts:542` である。

**`elements.maxOutputLines`** は出力全体の行数の上限で、超えた分は `... (+N lines)` にまとめられる。
`1` 未満の値は `1` に引き上げる(`src/hud/render.ts:221-224`)。
既定値は `4` で、`minimal` は `2`、`full` は `12`、`dense` は `6` にする。
読み手は `src/hud/render.ts:670-673` である。

**`elements.safeMode`** が `true` のとき、`sanitizeOutput` が ANSI のエスケープを除き、
ブロック文字を ASCII に置き換える。
`false` では色を残し、空白を NBSP に置き換える。
既定値は `true` で、明示的な `false` だけが無効にする(Windows でも同じ)。
`win32` を見る分岐は値が `undefined` の場合にしか働かないが、
合成後の値が `undefined` になることはない(`src/hud/index.ts:647-659`)。

---

### `thresholds`

`thresholds` はコンテキストと ralph の要素の色の境界を決める(`src/hud/types.ts:681-691`、既定値は `:812-817`)。
比較はすべて `>=` である。
`renderAutopilot` は `thresholds` を受け取るが使わず(`src/hud/elements/autopilot.ts:65`)、
セッション経過時間の色も `thresholds` に従わない。
`src/hud/types.ts:690` のコメントはセッション費用の閾値(既定 2.0)を説明しているが、
対応するフィールドはない。
環境変数による上書きはない。

**`thresholds.contextWarning`** は、
コンテキストの使用率がこの値以上になるとコンテキストの要素を黄色にする。
既定値は `70` で、読み手は `src/hud/elements/context.ts:39` である。

**`thresholds.contextCompactSuggestion`** は、
使用率がこの値以上になるとコンテキストの要素を黄色にして末尾に ` COMPRESS?` を付ける。
既定値は `80` で、読み手は `src/hud/elements/context.ts:36` である。

**`thresholds.contextCritical`** は、
使用率がこの値以上になるとコンテキストの要素を赤にして末尾に ` CRITICAL` を付ける。
既定値は `85` で、読み手は `src/hud/elements/context.ts:33` である。

**`thresholds.ralphWarning`** は、ralph の反復回数がこの値以上になると ralph の要素を黄色にする。
既定値は `7` で、読み手は `src/hud/elements/ralph.ts:32-38` である。
赤になる境界は `floor(maxIterations*0.9)` に固定されており、設定できない。

---

### `contextLimitWarning`

`contextLimitWarning` はコンテキストの使用率が高いときに出す警告行を制御する(`src/hud/types.ts:693-698`、既定値は `:819-822`)。
環境変数による上書きはない。

**`contextLimitWarning.threshold`** は、
コンテキストの使用率がこの値以上になったときに詳細行 `[!] ctx N% >= T% threshold - run /compact` を加える。
使用率が 90 以上では赤の `[!!]` になる(90 は固定値)。
既定値は `80` で、読み手は `src/hud/render.ts:557-562`、`src/hud/index.ts:611`、
`src/hud/elements/context-warning.ts:30` である。

**`contextLimitWarning.autoCompact`** を `true` にすると、
警告行の文言が `(auto-compact queued)` に変わり、
HUD が `.omc/state/compact-requested.json` を書く(`src/hud/index.ts:609-634`、
`src/hud/elements/context-warning.ts:38`)。
既定値は `false` である。
このファイルの読み手は、`dist/` と `bridge/` を除くリポジトリ全体で見つからない。
`src/hud/index.ts:608` のコメントは「A companion hook can read this file」と書いているが、
そのフックは見つからず、`/compact` を実際に予約する経路は確認できない。

---

### `missionBoard`

`missionBoard` は、チームやセッションのミッションの状態を集めて詳細行に表示するミッションボードの設定である(`MissionBoardConfig`、
`src/hud/mission-board.ts:20-26`、既定値は `:146-152`)。
値は `DEFAULT_MISSION_BOARD_CONFIG` と `DEFAULT_HUD_CONFIG.missionBoard` の上にユーザーの値を重ねて決まる。
環境変数による上書きはない。

**`missionBoard.enabled`** はミッションボードを有効にする。
値は `missionBoard.enabled`、ユーザーが書いた `elements.missionBoard`、
`DEFAULT_HUD_CONFIG.missionBoard.enabled`、
`false` のうち最初に定義されたものになる(`src/hud/state.ts:403-413`)。
既定値は `false` で、読み手は `src/hud/index.ts:524-528` と `src/hud/render.ts:549-555` である。

**`missionBoard.maxMissions`** は表示するミッションの数である。
既定値は `2` で、読み手は `src/hud/mission-board.ts:567,670,683` である。

**`missionBoard.maxAgentsPerMission`** は 1 つのミッションに列挙するエージェントの数である。
既定値は `3` で、読み手は `src/hud/mission-board.ts:492,692` である。

**`missionBoard.maxTimelineEvents`** は 1 つのミッションに表示するタイムラインの件数である。
既定値は `3` で、読み手は `src/hud/mission-board.ts:545,706` である。

**`missionBoard.persistCompletedForMinutes`** は、完了したミッションをボードに残しておく分数である。
既定値は `20` で、読み手は `src/hud/mission-board.ts:553,651` である。

---

### `rateLimitsProvider`

`rateLimitsProvider` は、独自のコマンドから使用量のバケットを得て表示するための設定で、
既定では存在しない(`RateLimitsProviderConfig`、`src/hud/types.ts:310-320`)。
最上位キーなので、`settings.json` に書くと旧形式ファイルのものを丸ごと置き換える。
結果は `<configDir>/plugins/oh-my-claudecode/.custom-rate-cache.json` に 30 秒間キャッシュされ、
キャッシュのキーは `{command, 並べ替えた periods}` の SHA-256 である。
コマンドが失敗した場合は、
最後に成功したバケットを `stale` として出す(`src/hud/custom-rate-provider.ts:34,46-79,203-243`)。
OAuth の資格情報がなく(`no_credentials`)、カスタムプロバイダーもない場合は、
使用量の位置に `[usage: set omcHud.rateLimitsProvider]` が出る(`src/hud/elements/limits.ts:385-394`)。
環境変数による上書きはない。

**`rateLimitsProvider.type`** が `'custom'` の場合だけ、
カスタムコマンドを実行してバケットを描き、上記の案内を消す。
受け付ける値は `'custom'` だけで、既定値はない。
読み手は `src/hud/index.ts:441` と `src/hud/render.ts:389` である。

**`rateLimitsProvider.command`** は実行するコマンドで、必須である。
文字列なら `sh -c <string>` として、
配列なら argv としてそのまま実行する(`src/hud/custom-rate-provider.ts:89-91`)。
標準出力は `{"version":1,"buckets":[…]}` でなければならない。
各バケットには文字列の `id` と `label`、および `percent{value}`、
`credit{used,limit}`、`string{value}` のいずれかの形の `usage` が必要で、
不正なバケットは捨てられる(`src/hud/custom-rate-provider.ts:154-190`)。
0 以外の終了コードは失敗とみなす。
読み手は `src/hud/custom-rate-provider.ts:207-221` である。

**`rateLimitsProvider.timeoutMs`** はコマンドを打ち切るまでのミリ秒数である。
期限が来るとプロセスグループに SIGTERM を送り、200 ms 後に SIGKILL を送る。
既定値は `800`(`DEFAULT_TIMEOUT_MS`、`src/hud/custom-rate-provider.ts:35`)で、
読み手は `src/hud/custom-rate-provider.ts:218` である。

**`rateLimitsProvider.periods`** は表示するバケットの `id` の一覧で、
ここに含まれる `id` のバケットだけを出す。
未設定なら全バケットを出す。
この値はキャッシュの識別にも使われる。
読み手は `src/hud/custom-rate-provider.ts:187-189,208` である。

**`rateLimitsProvider.resetsAtDisplayThresholdPercent`** は、
使用率がこの割合以上のバケットにだけ `resetsAt` を表示する。
既定値は `85`(`src/hud/elements/limits.ts:433`)で、
読み手は `src/hud/render.ts:397-399` と `src/hud/elements/limits.ts:452` である。

---

### `layout`

`layout` は 3 種類の行それぞれに出す要素とその順を決める(`LayoutConfig`、
`src/hud/types.ts:710-717`、配列がない場合は `DEFAULT_ELEMENT_ORDER`、`:723-732`)。
配列を指定すると、それに含まれない要素は有効でも描かれない。
名前は検証されず、未知の名前は黙って無視される(`src/hud/render.ts:587-631`)。
要素キーを持たない名前として `claudeLabel`、`enterpriseCost`、`customBuckets`、`contextWarning`、
`payloadWarning`、`updateHint` がある。
最上位キーなので、`settings.json` の `layout` は旧形式ファイルの `layout` を丸ごと置き換え、
`line1` などを個別には合成しない。
環境変数による上書きはない。

**`layout.line1`** は git/情報行に出す要素とその順である。
既定値は `['hostname','cwd','gitRepo','gitBranch','gitStatus','apiKeySource','account','profile']` で、
読み手は `src/hud/render.ts:588,630` である。

**`layout.main`** は主行に出す要素とその順である。
既定値は `DEFAULT_ELEMENT_ORDER.main`(`src/hud/types.ts:725-730`)で、
`elementOrder` があればそれになる。
`layout.main` は `elementOrder` より優先される。
読み手は `src/hud/render.ts:591,631` である。

**`layout.detail`** は詳細行に出す要素とその順である。
既定値は `['missionBoard','agents','contextWarning','payloadWarning','updateHint','todos']` である。
主行用の要素をここに置くとそれだけで 1 行になり(`src/hud/render.ts:616-628`)、
詳細行用の要素を主行や git/情報行に置くと空白で連結される(`:598-611`)。
読み手は `src/hud/render.ts:592,636` である。

---

### この設定面での文書とコードの食い違い

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `staleTaskThresholdMinutes` の既定値 | `skills/hud/SKILL.md:206` は `"staleTaskThresholdMinutes": 30` と書く | 既定値は `10`(`src/hud/types.ts:818`)。transcript 解析の代替値 30 には到達しない(`src/hud/index.ts:378`) |
| statusLine のコマンド | `skills/hud/SKILL.md:78-86,246-253` はコマンドを `node ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hud/omc-hud.mjs` とする | Unix ではインストーラーが `sh …/hud/omc-hud-cache.sh …/hud/omc-hud.mjs` を書き(`src/installer/index.ts:232-238`)、`scripts/plugin-setup.mjs:68-70` も同じ形を書く。skill の Step 3 は `omc-hud-cache.sh` と `find-node.sh` をコピーしない |
| 表示の更新間隔 | `skills/hud/SKILL.md:264` は「The HUD updates automatically every ~300ms」と書く | キャッシュラッパーが `OMC_HUD_MIN_REFRESH_SECONDS`(15 秒)の間、出力を再利用する(`scripts/lib/hud-cache-wrapper.sh:13,346`)。HUD に 300 ms の定数はない |
| プリセットの種類 | `skills/hud/SKILL.md:4,18-25,107-128` はプリセットを `minimal`、`focused`、`full` とする | `HudPreset` には `opencode` と `dense` もある(`src/hud/types.ts:500,964-1053`) |
| `/hud minimal` などによる切り替え | `skills/hud/SKILL.md:20-24` は「Switch to … display」と書く | skill は書き込みの手順を示さず、`applyPreset` と `writeHudConfig`(`src/hud/state.ts:458,504`)には本番コードの呼び出し元がない。モデルが `omcHud.preset` を手で編集する必要がある |
| `minimal` の表示例 | `skills/hud/SKILL.md:110-113` は `[OMC] ralph \| todos:2/5` と示す | `minimal` は `model`、`effort`、`rateLimits`、`agents`(count 形式)、`activeSkills`、`lastSkill`、`profile` も有効にする(`src/hud/types.ts:829-873`)。`todos` は主行ではなく詳細行に出る(`src/hud/types.ts:731`、`src/hud/render.ts:578-580`) |
| 色の境界 | `skills/hud/SKILL.md:156-158` は「context >70%, ralph >7」で黄、「context >85%, ralph at max」で赤とする | 比較は `>=` である(`src/hud/elements/context.ts:33-39`、`src/hud/elements/ralph.ts:33-36`)。`>= 80` で ` COMPRESS?` を付ける第 3 の状態がある。ralph が赤になるのは上限ではなく `floor(max*0.9)` |
| 設定ファイルの形 | `skills/hud/SKILL.md:166-211` は最上位に `{ "preset": …, "elements": … }` を書く例を示す | その形が有効なのは旧形式の `hud-config.json` だけで、`settings.json` では `omcHud` の下に置く必要がある(`src/hud/state.ts:352-353`)。例の `useBars: true` は `focused` の値と同じだが、`DEFAULT_HUD_CONFIG` の値とは異なる |
| プリセットの一覧 | `docs/REFERENCE.md:1549` は「Available presets: `minimal`, `focused`, `full`, `dense`, `analytics`, `opencode`」と書く | `analytics` というプリセットはない(`src/hud/types.ts:500`)。指定すると `src/hud/state.ts:402` で `{}` になる |
| ラベルのキー | `docs/REFERENCE.md:1534` のラベルのキーの一覧に `model` がない | `model` はラベルのキーで(`src/hud/types.ts:552,569`)、`src/hud/elements/model.ts:86` が読む |
| 要素の既定値 | `docs/REFERENCE.md:1515,1519` は `gitBranch` の既定値を `false`、`agents` を「Show active agents count」とする | 実効の既定値は暗黙の `focused` によって `true` である(`src/hud/types.ts:879`)。`agentsFormat` の既定値は count ではなく `'multiline'`(`src/hud/types.ts:786,895`)。同じく `focused` で既定オンになる `gitStatus` が表にない |
| `maxWidth` と `wrapMode` の既定値 | `docs/REFERENCE.md:1529-1530` は `maxWidth` の既定値を「unset」、`wrapMode` を `truncate` とする | 未設定の `maxWidth` には端末の幅か `COLUMNS` が入り、その場合 `wrapMode` は `wrap` になる(`src/hud/index.ts:354-364`) |
| `analytics` プリセット | `docs/PERFORMANCE-MONITORING.md:179` は `analytics` を「Tokens, costs, efficiency」のプリセットとする(同じファイルの `:87` は、`analytics` の HUD プリセットが現在の `dev` にはないと書く) | そのプリセットはない(`src/hud/types.ts:500`) |
| `minimal` の内容 | `docs/PERFORMANCE-MONITORING.md:176` は `minimal` を「Context bar only」とする | `minimal` は `contextBar: false` で、ほかに約 10 個の要素を有効にしている(`src/hud/types.ts:829-873`) |
| `analytics` 要素 | `docs/PERFORMANCE-MONITORING.md:194,209` は要素 `analytics` を「Token/cost summary」とする | `HudElementConfig` に `analytics` というキーはなく(`src/hud/types.ts:631-679`)、書いても無視される。トークン使用量の表示は `showTokens` である |
| `staleTaskThresholdMinutes` のコメント | `src/hud/types.ts:742` のコメントは `// Default 30` | 値は `10`(`src/hud/types.ts:818`) |
| `showHealthIndicator` のコメント | `src/hud/types.ts:667` は `showHealthIndicator` を色付きの健全性の印を表示する設定と説明する | `src/` と `scripts/` に読み手が見つからない。`renderSession` は印を描かない(`src/hud/elements/session.ts:15-23`) |

`README.md:479`(`"omcHud": { "preset": "focused" }`)と `docs/REFERENCE.md:1491-1510`(`omcHud` の例)はコードと一致している。
`docs/FEATURES.md` には HUD の設定についての記述がない(HUD への言及は `:128` の autopilot のライフサイクルに関するものだけである)。

## その他の設定ファイル

この章は、ほかの章で扱わない 4 つの設定面をまとめる。
グローバル OMC 設定 `config.json`、MCP サーバーの一覧を持つ `mcp-registry.json`、
プロバイダーツールのプロファイル `providers.jsonc`、
deep-interview の閾値を置く `settings.json` の `omc` キーである。
`config.jsonc` と `.claude/omc.jsonc`、
`~/.claude/.omc-config.json` とプロジェクトの `.omc/config.json`、`settings.json` の `omcHud`、
環境変数は、それぞれ別の章で扱う。

---

### グローバル OMC 設定(`config.json`)

ユーザー単位の OMC 設定ファイルで、JSON 形式である(コメントは書けない)。
OMC 自身がこのファイルを書くことはなく、ユーザーが手で作る。
場所は `src/utils/paths.ts:153` の `getGlobalOmcConfigCandidates('config.json')` が返す候補の並びで決まり、
存在する最初のファイルが使われる。
候補は OS と環境変数によって次のように変わる。

| 条件 | 候補(先頭から順に探す) |
|---|---|
| `OMC_HOME` が空でない | `$OMC_HOME/config.json` だけ。旧来の `~/.omc/config.json` は見ない |
| Linux など(`win32` と `darwin` 以外) | `${XDG_CONFIG_HOME:-~/.config}/omc/config.json`、次に `~/.omc/config.json` |
| macOS(`darwin`)と Windows(`win32`) | `~/.omc/config.json` だけ |

`~` は Windows では `USERPROFILE`、次に `HOME`、最後に `os.homedir()` の順に決まり、
それ以外の OS では `HOME`、次に `os.homedir()` で決まる(`src/utils/paths.ts:82-88`)。
ただし `XDG_CONFIG_HOME` が未設定のときの `~/.config` は `os.homedir()` から作られる(`src/utils/paths.ts:64`)。
登録済みフックの `scripts/code-simplifier.mjs:67-79` は同じ規則を自前で実装している。

最初に見つかったファイルが JSON として読めない場合、次の候補には進まず、
設定がないものとして扱われる(`src/hooks/code-simplifier/index.ts:49-58`、`scripts/code-simplifier.mjs:81-86`)。
XDG 側に壊れたファイルがあると、正しい `~/.omc/config.json` があっても読まれない。

例外が 1 つある。
`notificationCooldown.sessionIdleSeconds` を読む登録済みの Stop フック `scripts/persistent-mode.mjs:551` は、
上の候補を使わず、`os.homedir()` 直下の `~/.omc/config.json` だけを読む。
`OMC_HOME` も `XDG_CONFIG_HOME` も効かないので、
Linux でこのキーを使うときは `~/.omc/config.json` に書く必要がある。

`getGlobalOmcConfigCandidates` に渡される名前は、
`config.json` のほかに `mcp-registry.json`(次の節で扱う設定ファイル)と `skills` がある。
`skills` は learned skill を置くディレクトリで、
設定ファイルではない(`src/hooks/learner/constants.ts:21`)。

#### 全項目一覧

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `codeSimplifier.enabled` | boolean | `false` | — | 有効 | Stop 時の code-simplifier 委譲を有効にする |
| `codeSimplifier.extensions` | string[] | `['.ts', '.tsx', '.js', '.jsx', '.py', '.go', '.rs']` | — | 有効 | 対象にするファイルの拡張子 |
| `codeSimplifier.maxFiles` | number | `10` | — | 有効 | 1 回に挙げるファイル数の上限 |
| `notificationCooldown.sessionIdleSeconds` | number | `60` | — | 有効 | session-idle 通知の最短間隔(秒) |

#### `codeSimplifier`

Stop フック `scripts/code-simplifier.mjs`(`hooks/hooks.json` の Stop に登録)が読む。
有効なとき、フックは `git diff HEAD --name-only` で変更ファイルを集め、
1 件以上あれば Stop をブロックして、
`oh-my-claudecode:code-simplifier` エージェントに委譲するよう求める文を返す。
同じ周回で繰り返さないよう、`<OMC 状態ルート>/state/code-simplifier-triggered.marker` を書き、
次の Stop でこのマーカーを消して停止を通す。
`src/hooks/code-simplifier/index.ts` にも同じ処理があり、
`src/hooks/bridge.ts:3346` の `code-simplifier` から呼ばれるが、
`hooks/hooks.json` は bridge を経由しないので、実際に動くのはスクリプト版である。
スタンドアロン導入用の `templates/hooks/code-simplifier.mjs` も同じキーを読む。

**`codeSimplifier.enabled`** は、code-simplifier の Stop フックを動かすかどうかを決める。
値が真偽値の `true` のときだけ有効になり、
`"true"` などの文字列やキーがない場合は無効である(`scripts/code-simplifier.mjs:88-90`)。
既定値は `false` で、明示的に有効にしない限りフックは何もせずに停止を通す。
読み手は `scripts/code-simplifier.mjs:150-152` である。

**`codeSimplifier.extensions`** は、`git diff HEAD --name-only` が返したファイルのうち、
委譲の対象にするものを拡張子の後方一致で選ぶ。
既定値は `['.ts', '.tsx', '.js', '.jsx', '.py', '.go', '.rs']`(`scripts/code-simplifier.mjs:33`)。
キーがないか `null` のときに既定値が使われ、
空配列を書くとどのファイルも選ばれないのでフックは何もしない。
配列でない値を書くと、ファイル一覧を作る処理が例外で空の結果を返し、
やはり何もしない(`scripts/code-simplifier.mjs:92-112`)。
読み手は `scripts/code-simplifier.mjs:170` である。

**`codeSimplifier.maxFiles`** は、委譲文に挙げるファイル数の上限で、
拡張子で絞った一覧の先頭からこの数だけ取る(`slice(0, maxFiles)`)。
既定値は `10`(`scripts/code-simplifier.mjs:34`)。
型と範囲の検査はなく、`0` を書くと一覧が空になってフックは何もしない。
読み手は `scripts/code-simplifier.mjs:171` である。

#### `notificationCooldown`

**`notificationCooldown.sessionIdleSeconds`** は、
Stop フック `scripts/persistent-mode.mjs` が送る session-idle 通知の最短間隔を秒で決める。
どのモードも停止をブロックしなかった Stop で、
前回の送信時刻(`<状態ディレクトリ>/idle-notif-cooldown.json` の `lastSentAt`)からこの秒数が経っていれば通知を送る(`scripts/persistent-mode.mjs:557-569`、`2693`)。
既定値は `60` で、`0` を書くと間隔の制限がなくなり、毎回送る。
値が数値でなければ `60` が使われる(`scripts/persistent-mode.mjs:550-555`)。
このファイルは上で述べたとおり `~/.omc/config.json` だけを読み、`OMC_HOME` と XDG の場所を見ない。
通知そのものは `OMC_NOTIFY=0` で止まる(`scripts/persistent-mode.mjs:577`)。
`src/hooks/persistent-mode/index.ts:666-682` にも同じキーの読み手があり、
こちらは候補の並びを使い、負の値を `0` に丸める。
ただしこれは `src/hooks/bridge.ts:1912` からだけ呼ばれ、登録済みフックからは届かない。
`hooks/hooks.json` に登録されていない `scripts/persistent-mode.cjs:79` も `~/.omc/config.json` からこのキーを読む。
`docs/` にこのキーの説明はない。

---

### MCP レジストリ(`mcp-registry.json`)

Claude Code と Codex CLI の両方に配る MCP サーバーの一覧である。
JSON 形式で、最上位がサーバー名をキーにしたオブジェクトになっている(`mcpServers` のような包みはない)。
場所は `OMC_MCP_REGISTRY_PATH` が空でなければその値だけで、
そうでなければ `config.json` と同じ `getGlobalOmcConfigCandidates('mcp-registry.json')` の候補を先頭から探す(`src/installer/mcp-registry.ts:54-68`)。

`omc setup`、`omc install`、
`omc postinstall` が呼ぶインストーラ(`src/installer/index.ts:869`)がこのファイルを読み、
各エントリーを Claude Code の MCP 設定(`CLAUDE_MCP_CONFIG_PATH`、
なければ設定ディレクトリに対応する `.claude.json`)の `mcpServers` と、
Codex の `${CODEX_HOME:-~/.codex}/config.toml` の `# BEGIN OMC MANAGED MCP REGISTRY` から `# END OMC MANAGED MCP REGISTRY` までの区間に書き込む(`src/installer/mcp-registry.ts:1194-1251`)。
どの候補にもファイルがないときは、
Claude 側の既存の `mcpServers` からこのファイルを作る(`src/installer/mcp-registry.ts:359-392`)。
`omc doctor conflicts` は `inspectUnifiedMcpRegistrySync`(`src/installer/mcp-registry.ts:1268`)で両方の設定とのずれを報告するが、
こちらは候補の並びではなく先頭の場所だけを見るので、
Linux で `~/.omc/mcp-registry.json` にしかファイルがない場合はレジストリなしと報告する。

JSON として読めないファイルは空のレジストリとして扱われる(`src/installer/mcp-registry.ts:251-257`)。
この場合、以前のセットアップで OMC が書き込んだサーバーは Claude 側の設定から消える(`src/installer/mcp-registry.ts:461-463`)。
名前が空白だけのエントリー、`command` と `url` のどちらも持たないエントリー、
`bridge/team-mcp.cjs` を起動する廃止済みのエントリーは捨てられる(`src/installer/mcp-registry.ts:150-213`)。

#### 全項目一覧

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `<server>.command` | string | — | — | 有効 | stdio サーバーの起動コマンド |
| `<server>.args` | string[] | `[]` | — | 有効 | 起動コマンドの引数 |
| `<server>.env` | object(文字列の値) | — | — | 有効 | サーバーに渡す環境変数 |
| `<server>.headers` | object(文字列の値) | — | — | 有効 | HTTP サーバーへの追加ヘッダー |
| `<server>.url` | string | — | — | 有効 | リモートサーバーの URL |
| `<server>.type` | string | — | — | 有効 | 転送方式(Claude 側にだけ書く) |
| `<server>.timeout` | number | `npx`、`uvx`、`npm exec` 起動なら `15`、それ以外はなし | — | 有効 | 起動待ちの秒数 |

#### `<server>`

各エントリーは `src/installer/mcp-registry.ts:150-194` の `normalizeRegistryEntry` で正規化され、
名前順に並べ替えられてから両方の設定に書かれる。

**`<server>.command`** は、stdio で動く MCP サーバーの実行ファイルである。
前後の空白を除いた空でない文字列だけが有効で、`url` もない場合はエントリーごと捨てられる。
Codex 側には `command = ...` として書かれる(`src/installer/mcp-registry.ts:966-968`)。

**`<server>.args`** は、`command` に渡す引数の配列である。
すべての要素が文字列の配列でなければ空配列として扱われ、空なら書き出されない。
Codex 側には `args = [...]` として書かれる(`src/installer/mcp-registry.ts:969-971`)。

**`<server>.env`** は、サーバーの環境変数で、すべての値が文字列のオブジェクトでなければ無視される。
Codex 側には `env = { ... }` として書かれる(`src/installer/mcp-registry.ts:977-979`)。

**`<server>.headers`** は、HTTP で接続するサーバーに送るヘッダーで、
すべての値が文字列のオブジェクトでなければ無視される。
Codex 側には `[mcp_servers.<server>.headers]` 表として書かれる(`src/installer/mcp-registry.ts:983-988`)。

**`<server>.url`** は、リモート MCP サーバーのエンドポイントである。
前後の空白を除いた空でない文字列だけが有効で、`command` もない場合はエントリーごと捨てられる。
Codex 側には `url = ...` として書かれる(`src/installer/mcp-registry.ts:972-974`)。

**`<server>.type`** は、転送方式の文字列である。
Claude 側の `.claude.json` には残るが、Codex は未知のキーとして警告を出すため、
Codex 側の `config.toml` には書かれない(`src/installer/mcp-registry.ts:975-976`)。

**`<server>.timeout`** は、サーバーの起動を待つ秒数である。
正の有限数だけが有効で、それ以外は無視される。
値がなく、`command` が `npx` か `uvx`、
または `npm` で最初の引数が `exec` のときは `15` が補われる(`src/installer/mcp-registry.ts:141-148`、`179-183`)。
Codex 側には `startup_timeout_sec` として書かれる(`src/installer/mcp-registry.ts:980-982`)。

---

### プロバイダーのプロファイル(`providers.jsonc`)

Anthropic API 互換の別のエンドポイント(以下プロバイダー)で Claude Code のセッションや `omc team` の worker を動かすプロバイダーツールの設定ファイルである。
JSONC 形式で、`//` と `/* */` のコメントを書ける。
場所は `OMC_PROVIDER_PROFILES_FILE` が空でなければその値(`~` を展開した絶対パス)、
そうでなければ `${XDG_CONFIG_HOME:-$HOME/.config}/claude-omc/providers.jsonc` である(`scripts/provider/lib/profile.cjs:344-349`)。
OMC が書くことはなく、ユーザーが作る。
雛形は `examples/provider/zai.providers.jsonc` にある。

このファイルを読むのは `scripts/provider/` の node スクリプトだけで、
`omc` CLI(`omc ask` を含む)、`src/` のコード、`hooks/hooks.json` のフック、skill のどれも読まない。
スクリプトは npm パッケージの `scripts/` に同梱されており、ユーザーが直接起動する。
主な入口は、セッションをプロバイダーで起動する `provider-launch.cjs`、
`omc team` をプロバイダー worker 付きで起動する `provider-team.cjs`(各ペインの `claude` を `provider-worker.cjs` に差し替える)、
1 つのタスクを 1 worker のチームとして動かす `provider-task.cjs`、
ローカルプロキシ `provider-proxy.mjs`、
クォータの表示と監視をする `provider-quota.cjs` と `provider-quota-guard.cjs`、
セッション枠を押さえる `provider-slot-hold.cjs`(`tools/five-hour-guard/` から使われる)、
worker から呼ぶ相談役 `provider-advisor.cjs` である。
このため、下の表の読み手の状態は `手動実行のみ` とした。
ユーザーがこれらのスクリプトを起動すれば必ず読まれる。

ファイルの最上位は `defaultProfile`(省略可)と `profiles`(名前付きプロファイルのオブジェクト)である。
`profiles` がオブジェクトでないか、
JSONC として読めないと終了コード 2 で止まる(`scripts/provider/lib/profile.cjs:351-363`)。
使うプロファイルは、呼び出し元が渡した名前、`OMC_PROVIDER_PROFILE`、`defaultProfile`、
ファイルにプロファイルが 1 つだけならそれ、の順に決まる(`scripts/provider/lib/profile.cjs:416`)。
決まらない場合と、決まった名前が定義されていない場合は終了コード 2 である。
ファイル自体がない場合は「未設定」として扱われ、
`provider-worker.cjs` などは素の Claude にそのまま処理を渡す。

選んだプロファイルは、下の既定値(`scripts/provider/lib/profile.cjs:26-98` の `PROFILE_DEFAULTS`)に重ねられ、
キーごとに検証される(`scripts/provider/lib/profile.cjs:283-298`)。
知らないキーは stderr に `provider profile: unknown field <path> ignored` と出して無視し、
型や範囲の誤りは項目名を挙げて終了コード 2 で止まる。
その後、`OMC_PROVIDER_*` の上書き(空でなく、検証を通った値だけ)が適用され、
最後に `baseUrl`、`apiKey`、`models.opus.id`、
`models.sonnet.id` の必須検査が行われる(`scripts/provider/lib/profile.cjs:381-391`、`393-404`、`426-435`)。
エラーメッセージはキーの値やキーファイルのパスを出さない。

下の表と段落では、`profiles` の下のキーを `profiles.<name>.` から書く。

#### 全項目一覧

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `defaultProfile` | string | — | `OMC_PROVIDER_PROFILE` | 手動実行のみ | 使うプロファイルの名前 |
| `profiles.<name>.baseUrl` | URL 文字列 | 必須 | `OMC_PROVIDER_BASE_URL`(テスト用) | 手動実行のみ | プロバイダーのエンドポイント |
| `profiles.<name>.apiKey.file` | string | — | `OMC_PROVIDER_API_KEY_FILE`(テスト用) | 手動実行のみ | キーだけを書いたファイル |
| `profiles.<name>.apiKey.env` | string | — | — | 手動実行のみ | キーを持つ環境変数の名前 |
| `profiles.<name>.apiKey.command` | string | — | — | 手動実行のみ | キーを出力する実行ファイル |
| `profiles.<name>.shimNames` | string[] | `[]` | — | 手動実行のみ | `claude` 以外に作る shim の名前 |
| `profiles.<name>.claudeBinary` | string \| null | `null` | `OMC_PROVIDER_CLAUDE_BIN`(テスト用) | 手動実行のみ | 本物の `claude` の場所 |
| `profiles.<name>.stateDir` | string \| null | `null` | `OMC_PROVIDER_STATE_DIR` | 手動実行のみ | プロファイルの状態ディレクトリ |
| `profiles.<name>.models.opus.id` | string | 必須 | — | 手動実行のみ | opus 枠のモデル ID |
| `profiles.<name>.models.opus.name` | string | — | — | 手動実行のみ | opus 枠の表示名 |
| `profiles.<name>.models.opus.description` | string | — | — | 手動実行のみ | opus 枠の説明文 |
| `profiles.<name>.models.sonnet.id` | string | 必須 | — | 手動実行のみ | sonnet 枠のモデル ID |
| `profiles.<name>.models.sonnet.name` | string | — | — | 手動実行のみ | sonnet 枠の表示名 |
| `profiles.<name>.models.sonnet.description` | string | — | — | 手動実行のみ | sonnet 枠の説明文 |
| `profiles.<name>.models.haiku.id` | string | —(なければ sonnet 枠) | — | 手動実行のみ | haiku 枠のモデル ID |
| `profiles.<name>.models.haiku.name` | string | — | — | 手動実行のみ | haiku 枠の表示名 |
| `profiles.<name>.models.haiku.description` | string | — | — | 手動実行のみ | haiku 枠の説明文 |
| `profiles.<name>.models.default` | `opus` \| `sonnet` \| `haiku` | `'sonnet'` | — | 手動実行のみ | メインセッションのモデル枠 |
| `profiles.<name>.modelIdPrefixes` | string[] | `[]` | — | 手動実行のみ | モデルゲートが受け入れる ID 接頭辞 |
| `profiles.<name>.contextWindow` | integer | `200000` | — | 手動実行のみ | 自動 compaction の窓(トークン) |
| `profiles.<name>.requestTimeoutMs` | integer | `3000000` | — | 手動実行のみ | API リクエストのタイムアウト |
| `profiles.<name>.shellTimeoutMs` | integer | `660000` | — | 手動実行のみ | Bash ツールのタイムアウト |
| `profiles.<name>.subagentModel` | string \| null | `null` | — | 手動実行のみ | プロバイダー worker の subagent のモデル |
| `profiles.<name>.roles` | string[] | `['executor']` | `OMC_PROVIDER_ROLES` | 手動実行のみ | プロバイダーで動かす worker の役割 |
| `profiles.<name>.worker.model` | string | `'sonnet'` | `OMC_PROVIDER_WORKER_MODEL` | 手動実行のみ | プロバイダー worker のモデル |
| `profiles.<name>.worker.effort` | `low` \| `medium` \| `high` \| `xhigh` \| `max` | `'high'` | `OMC_PROVIDER_WORKER_EFFORT` | 手動実行のみ | プロバイダー worker の effort |
| `profiles.<name>.worker.tools` | string[] | `['Bash', 'Read', 'Edit', 'Write', 'Grep', 'Glob']` | — | 手動実行のみ | プロバイダー worker のツール一覧 |
| `profiles.<name>.worker.maxToolCalls` | integer | `0` | `OMC_PROVIDER_MAX_TOOL_CALLS` | 手動実行のみ | ツール呼び出し回数の上限 |
| `profiles.<name>.worker.mcp` | `none` \| `inherit` | `'none'` | — | 手動実行のみ | worker に MCP を使わせるか |
| `profiles.<name>.worker.disableJev` | boolean | `true` | — | 手動実行のみ | worker で `OMC_JEV=off` にするか |
| `profiles.<name>.worker.ruleFile` | string \| null | `null` | — | 手動実行のみ | worker の規則文のファイル |
| `profiles.<name>.launch.disableJevInPrintMode` | boolean | `false` | — | 手動実行のみ | print モードで Jev を止める |
| `profiles.<name>.launch.jevWithoutCompaction` | boolean | `false` | — | 手動実行のみ | 継承した `OMC_JEV` から compaction を外す |
| `profiles.<name>.envPassthrough.names` | string[] | `[]` | — | 手動実行のみ | 実行環境に追加で渡す変数名 |
| `profiles.<name>.envPassthrough.prefixes` | string[] | `[]` | — | 手動実行のみ | 実行環境に追加で渡す変数の接頭辞 |
| `profiles.<name>.limits.maxSessions` | integer | `4` | `OMC_PROVIDER_MAX_SESSIONS` | 手動実行のみ | 同時に動くプロバイダーセッション数 |
| `profiles.<name>.limits.slotWaitMs` | integer | `120000` | `OMC_PROVIDER_SLOT_WAIT_MS` | 手動実行のみ | 空き枠を待つ時間 |
| `profiles.<name>.quota.adapter` | `monitor-limits` \| `none` | `'none'` | — | 手動実行のみ | クォータ取得方式 |
| `profiles.<name>.quota.url` | string \| null | `null` | `OMC_PROVIDER_QUOTA_URL`(テスト用) | 手動実行のみ | クォータ取得エンドポイント |
| `profiles.<name>.quota.authScheme` | `bearer` \| `raw` | `'bearer'` | — | 手動実行のみ | クォータ取得時の認証ヘッダー形式 |
| `profiles.<name>.quota.thresholds.pause` | number(0〜100) | `96` | — | 手動実行のみ | 一時停止にする使用率 |
| `profiles.<name>.quota.thresholds.stop` | number(0〜100) | `99` | — | 手動実行のみ | 停止にする使用率 |
| `profiles.<name>.quota.thresholds.weeklyAsWindow` | boolean | `true` | — | 手動実行のみ | 週の使用率も判定に使うか |
| `profiles.<name>.quota.exhaustedPercent` | integer(1〜100) | `100` | — | 手動実行のみ | 枯渇とみなす使用率 |
| `profiles.<name>.quota.cacheSeconds` | integer | `60` | — | 手動実行のみ | クォータ応答のキャッシュ秒数 |
| `profiles.<name>.quota.pool.dir` | string \| null | `null` | `OMC_PROVIDER_POOL_DIR` | 手動実行のみ | プールのマーカーを置くディレクトリ |
| `profiles.<name>.quota.pool.markers.pause` | string | `'PAUSE'` | — | 手動実行のみ | 一時停止マーカーのファイル名 |
| `profiles.<name>.quota.pool.markers.stop` | string | `'STOP'` | — | 手動実行のみ | 停止マーカーのファイル名 |
| `profiles.<name>.quota.pool.markers.state` | string | `'QUOTA-STATE'` | — | 手動実行のみ | 状態ファイルの名前 |
| `profiles.<name>.quota.stopPattern` | 正規表現文字列 \| null | `null` | `OMC_PROVIDER_STOP_PATTERN` | 手動実行のみ | 停止時に終わらせるプロセスの照合パターン |
| `profiles.<name>.errorCodes.quota` | integer[] | `[]` | — | 手動実行のみ | クォータ切れを表すエラーコード |
| `profiles.<name>.errorCodes.throttle` | integer[] | `[]` | — | 手動実行のみ | 速度制限を表すエラーコード |
| `profiles.<name>.proxy.port` | integer(1〜65535) \| null | `null` | `OMC_PROVIDER_PROXY_PORT` | 手動実行のみ | プロキシの待ち受けポート |
| `profiles.<name>.proxy.maxConcurrency` | integer | `4` | `OMC_PROVIDER_PROXY_MAX_CONCURRENCY` | 手動実行のみ | プロバイダーへ同時に送るリクエスト数 |
| `profiles.<name>.proxy.idleTimeoutSeconds` | integer | `0` | `OMC_PROVIDER_PROXY_IDLE_TIMEOUT` | 手動実行のみ | 無通信で停止するまでの秒数 |
| `profiles.<name>.proxy.clientToken` | `auto` \| `none` \| string | `'auto'` | `OMC_PROVIDER_PROXY_CLIENT_TOKEN` | 手動実行のみ | クライアントに求めるトークン |
| `profiles.<name>.proxy.hostCheck` | boolean | `true` | — | 手動実行のみ | `Host` ヘッダーの検査 |
| `profiles.<name>.proxy.nonRetryableBodyPatterns` | 正規表現文字列の配列 | `[]` | `OMC_PROVIDER_PROXY_NON_RETRYABLE_PATTERNS` | 手動実行のみ | 再試行しない 429/5xx 本文 |
| `profiles.<name>.proxy.retryMaxAttempts` | integer | `0` | `OMC_PROVIDER_PROXY_RETRY_MAX_ATTEMPTS` | 手動実行のみ | 再試行回数の上限 |
| `profiles.<name>.proxy.retryBaseDelayMs` | integer | `1000` | `OMC_PROVIDER_PROXY_RETRY_BASE_DELAY_MS` | 手動実行のみ | 指数バックオフの初期値 |
| `profiles.<name>.proxy.retryMaxDelayMs` | integer | `30000` | `OMC_PROVIDER_PROXY_RETRY_MAX_DELAY_MS` | 手動実行のみ | 指数バックオフの上限 |
| `profiles.<name>.proxy.retryAfterCapMs` | integer | `120000` | `OMC_PROVIDER_PROXY_RETRY_AFTER_CAP_MS` | 手動実行のみ | `Retry-After` の上限 |
| `profiles.<name>.proxy.retryJitterMs` | integer | `0` | `OMC_PROVIDER_PROXY_RETRY_JITTER_MS` | 手動実行のみ | バックオフに足す揺らぎ |
| `profiles.<name>.proxy.maxBufferedBodyBytes` | integer | `64 * 1024 * 1024` | `OMC_PROVIDER_PROXY_MAX_BODY_BYTES` | 手動実行のみ | 再送用に保持する本文の上限 |
| `profiles.<name>.proxy.heldBodyCapBytes` | integer | `64 * 1024` | `OMC_PROVIDER_PROXY_HELD_BODY_CAP_BYTES` | 手動実行のみ | 429/5xx 本文の保持上限 |
| `profiles.<name>.proxy.connectTimeoutMs` | integer | `30000` | `OMC_PROVIDER_PROXY_CONNECT_TIMEOUT_MS` | 手動実行のみ | 上流への接続タイムアウト |
| `profiles.<name>.proxy.responseHeaderTimeoutMs` | integer | `300000` | `OMC_PROVIDER_PROXY_RESPONSE_HEADER_TIMEOUT_MS` | 手動実行のみ | 応答ヘッダー待ちのタイムアウト |
| `profiles.<name>.proxy.stopGraceMs` | integer | `2000` | `OMC_PROVIDER_PROXY_STOP_GRACE_MS` | 手動実行のみ | 停止時に処理中リクエストへ与える猶予 |
| `profiles.<name>.proxy.logMaxBytes` | integer | `8 * 1024 * 1024` | `OMC_PROVIDER_PROXY_LOG_MAX_BYTES` | 手動実行のみ | `proxy.log` をローテートする大きさ |
| `profiles.<name>.guard.blockedCommands` | string[] | `['claude', 'claude-code', 'provider-launch', 'provider-worker', 'provider-team', 'provider-task', 'provider-slot-hold']` | — | 手動実行のみ | Bash ガードが拒否するコマンド |
| `profiles.<name>.guard.allowedCommands` | string[] | `['provider-advisor']` | — | 手動実行のみ | Bash ガードが通すコマンド |
| `profiles.<name>.guard.extraProtectedPatterns` | string[] | `[]` | — | 手動実行のみ | 追加で保護するパターン |
| `profiles.<name>.guard.extraProtectedPaths` | string[] | `[]` | — | 手動実行のみ | 追加で保護するパス |
| `profiles.<name>.advisor.claudeBinary` | string \| null | `null` | `OMC_PROVIDER_ADVISOR_CLAUDE_BIN`(テスト用) | 手動実行のみ | 相談役が使う `claude` |
| `profiles.<name>.advisor.commandName` | string | `'provider-advisor'` | — | 手動実行のみ | 相談役の shim 名 |
| `profiles.<name>.advisor.defaultModel` | string | `'opus'` | `OMC_PROVIDER_ADVISOR_MODEL` | 手動実行のみ | 相談役の既定モデル |
| `profiles.<name>.advisor.models` | string[] | `['opus', 'sonnet', 'fable']` | — | 手動実行のみ | 相談役に許すモデル |
| `profiles.<name>.advisor.timeoutSeconds` | integer | `600` | `OMC_PROVIDER_ADVISOR_TIMEOUT_MS`(テスト用) | 手動実行のみ | 1 回の相談の制限時間 |
| `profiles.<name>.advisor.roleFile` | string \| null | `null` | `OMC_PROVIDER_ADVISOR_ROLE_FILE`(テスト用) | 手動実行のみ | 相談役の役割文のファイル |
| `profiles.<name>.advisor.limits.perTask` | integer | `4` | `OMC_PROVIDER_ADVISOR_LIMIT_PER_TASK` | 手動実行のみ | タスクあたりの相談回数 |
| `profiles.<name>.advisor.limits.perGroup` | integer | `4` | `OMC_PROVIDER_ADVISOR_LIMIT_PER_GROUP` | 手動実行のみ | チームあたりの相談回数 |
| `profiles.<name>.advisor.limits.topSlots` | integer | `2` | `OMC_PROVIDER_ADVISOR_TOP_SLOTS` | 手動実行のみ | 最上位モデルの同時相談数 |
| `profiles.<name>.advisor.limits.queueWaitMs` | integer | `15000` | `OMC_PROVIDER_ADVISOR_QUEUE_WAIT_MS` | 手動実行のみ | 最上位モデルの待ち行列の待ち時間 |
| `profiles.<name>.rescue.mode` | `off` \| `shadow` \| `active` | `'off'` | `OMC_PROVIDER_RESCUE` | 手動実行のみ | rescue フックの動作 |
| `profiles.<name>.rescue.threshold` | integer | `2` | `OMC_PROVIDER_RESCUE_THRESHOLD` | 手動実行のみ | 相談を求めるまでの失敗回数 |
| `profiles.<name>.rescue.advisorLimit` | integer | `2` | `OMC_PROVIDER_RESCUE_ADVISOR_LIMIT` | 手動実行のみ | rescue での相談回数の上限 |

#### 最上位

**`defaultProfile`** は、
`OMC_PROVIDER_PROFILE` も呼び出し元の指定もないときに使うプロファイルの名前である。
省略でき、省略時はファイルのプロファイルが 1 つだけならそれが選ばれ、
2 つ以上なら終了コード 2 で止まる。
存在しない名前を書いた場合も終了コード 2 である。
読み手は `scripts/provider/lib/profile.cjs:416` の `loadProfile` で、
すべてのプロバイダースクリプトがここを通る。

#### 接続とキー

**`profiles.<name>.baseUrl`** は、プロバイダーのエンドポイントで、必須である。
`https` か、ループバックホスト(`127.0.0.1`、`localhost`、`[::1]`)に対する `http` だけが通り、
それ以外は終了コード 2 になる(`scripts/provider/lib/profile.cjs:114-121`)。
セッションと worker の環境では `ANTHROPIC_BASE_URL` になり(`scripts/provider/lib/env.cjs:44`)、
`provider-proxy.mjs` では上流の宛先になる(`scripts/provider/provider-proxy.mjs:360`)。
`OMC_PROVIDER_BASE_URL` はテスト用の上書きで、ループバックの URL だけが許され、
`OMC_PROVIDER_API_KEY_FILE` と一緒に設定しなければ終了コード 2 になる(`scripts/provider/lib/profile.cjs:448-465`)。

**`profiles.<name>.apiKey.file`** は、キーだけを書いたファイルのパスで、`~` が展開される。
`apiKey` は `file`、`env`、`command` のどれか 1 つだけを持つオブジェクトでなければならず、
2 つ以上や 0 個は終了コード 2 である(`scripts/provider/lib/profile.cjs:153-160`)。
キーを読むのは `scripts/provider/provider-key-helper.cjs:26-28` とプロキシだけで、
値は表示もログ出力もされない。
このファイル名は Bash ガードの保護パターンにも加えられる(`scripts/provider/lib/settings.cjs:256-258`)。
テスト用の `OMC_PROVIDER_API_KEY_FILE` を設定すると、
`apiKey` はその値の `file` に置き換わる(`scripts/provider/lib/profile.cjs:430-433`)。

**`profiles.<name>.apiKey.env`** は、キーを持つ環境変数の名前である。
`provider-key-helper.cjs:33` がその変数の値を読む。
`provider-team.cjs` はこの変数を worker のペインへ転送し、
プロバイダーで動かない役割の worker では `provider-worker.cjs:285-293` がこの変数を環境から取り除く。

**`profiles.<name>.apiKey.command`** は、キーを標準出力に出す実行ファイルである。
シェルを通さず、引数なしで、
10 秒の制限で実行される(`scripts/provider/provider-key-helper.cjs:34-38`)。
`provider-proxy.mjs` もこの値をキーの取得元に使う(`scripts/provider/provider-proxy.mjs:365-370`)。

#### 起動まわり

**`profiles.<name>.shimNames`** は、shim ディレクトリに `claude` のほかに作るコマンド名である。
各 shim は起動元のスクリプト(セッションなら `provider-launch.cjs`、
worker なら `provider-worker.cjs`)を node で実行する。
英数字、`.`、`-`、`_` 以外を含む名前は終了コード 2 になる(`scripts/provider/lib/settings.cjs:96-116`)。

**`profiles.<name>.claudeBinary`** は、shim に隠れない本物の `claude` の場所で、`~` が展開される。
決定順は `OMC_PROVIDER_CLAUDE_BIN`、この値、`PATH` 上で生成済み shim でない最初の `claude` で、
指定した場所が実行できなければ起動は止まる(`scripts/provider/lib/settings.cjs:167-186`)。
`provider-launch.cjs:94`、`provider-worker.cjs`、`provider-task.cjs` の `doctor` が使う。

**`profiles.<name>.stateDir`** は、スロット、worker 用設定の写し、
shim、クォータのキャッシュ、タスク記録などを置く状態ディレクトリである。
既定値は `null` で、その場合は `~/.omc/state/provider/<プロファイル名>` になる(`scripts/provider/lib/profile.cjs:467-472`)。
この既定の場所は `os.homedir()` から作られ、`OMC_HOME` や XDG の設定を見ない。
`OMC_PROVIDER_STATE_DIR` があればそれが優先される。

#### モデル

`models` の各枠は、`env.cjs` の `providerEnv`(`scripts/provider/lib/env.cjs:39-66`)が Claude Code のモデル関連の環境変数に変換する。
`haiku` 枠がないときは `sonnet` 枠が代わりに使われる(`scripts/provider/lib/env.cjs:23-25`)。

**`profiles.<name>.models.opus.id`** は、opus 枠のモデル ID で、必須である。
`ANTHROPIC_DEFAULT_OPUS_MODEL` と `CLAUDE_CODE_AUTO_MODE_MODEL` になる(`scripts/provider/lib/env.cjs:46`、`60`)。

**`profiles.<name>.models.opus.name`** は、opus 枠の表示名で、
`ANTHROPIC_DEFAULT_OPUS_MODEL_NAME` になる。
省略時は `Opus (<プロファイル名>)` である(`scripts/provider/lib/env.cjs:27-29`)。

**`profiles.<name>.models.opus.description`** は、opus 枠の説明文で、
`ANTHROPIC_DEFAULT_OPUS_MODEL_DESCRIPTION` になる。
省略時は、モデル ID、プロファイル名、
`contextWindow` を含む英文が作られる(`scripts/provider/lib/env.cjs:31-35`)。

**`profiles.<name>.models.sonnet.id`** は、sonnet 枠のモデル ID で、必須である。
`ANTHROPIC_DEFAULT_SONNET_MODEL` になり、`haiku` 枠がないときは haiku 枠の ID にも使われる。

**`profiles.<name>.models.sonnet.name`** は、sonnet 枠の表示名で、
`ANTHROPIC_DEFAULT_SONNET_MODEL_NAME` になる。
省略時は `Sonnet (<プロファイル名>)` である。

**`profiles.<name>.models.sonnet.description`** は、sonnet 枠の説明文で、
`ANTHROPIC_DEFAULT_SONNET_MODEL_DESCRIPTION` になる。
省略時の扱いは opus 枠と同じである。

**`profiles.<name>.models.haiku.id`** は、haiku 枠のモデル ID である。
`haiku` オブジェクトを書く場合は空でない `id` が必須になる(`scripts/provider/lib/profile.cjs:401-403`)。
`ANTHROPIC_DEFAULT_HAIKU_MODEL` になり、
`subagentModel` がないときのプロバイダー worker の subagent モデルにも使われる(`scripts/provider/provider-worker.cjs:226-227`)。

**`profiles.<name>.models.haiku.name`** は、haiku 枠の表示名で、
`ANTHROPIC_DEFAULT_HAIKU_MODEL_NAME` になる。
省略時は `Haiku (<プロファイル名>)` である。

**`profiles.<name>.models.haiku.description`** は、haiku 枠の説明文で、
`ANTHROPIC_DEFAULT_HAIKU_MODEL_DESCRIPTION` になる。
省略時の扱いは opus 枠と同じで、`haiku` 枠がなければ sonnet 枠の ID が説明文に入る。

**`profiles.<name>.models.default`** は、メインセッションのモデル枠で、
`opus`、`sonnet`、`haiku` のどれかである。
既定値は `'sonnet'`。
選んだ枠の ID が `ANTHROPIC_MODEL` になり、
その枠が定義されていなければ sonnet 枠が使われる(`scripts/provider/lib/env.cjs:41`、`45`)。
`haiku` 枠も `subagentModel` もないとき、
プロバイダー worker の subagent モデルにもこの枠が使われる。

**`profiles.<name>.modelIdPrefixes`** は、プロバイダーのモデル ID の接頭辞の一覧である。
空でなければ、セッション設定の env に `OMC_PROVIDER_MODEL_PREFIXES`(カンマ区切り)として書かれ(`scripts/provider/lib/settings.cjs:147`)、
`scripts/pre-tool-enforcer.mjs` のモデルゲートがその接頭辞で始まるモデル ID を受け入れる。
`scripts/provider/provider-task-log.cjs:56` は、使われたモデルがこの接頭辞で始まるかどうかで、
記録するコンテキスト窓を決める。

**`profiles.<name>.contextWindow`** は、自動 compaction の窓のトークン数で、1 以上の整数である。
既定値は `200000`。
`CLAUDE_CODE_AUTO_COMPACT_WINDOW` になり(`scripts/provider/lib/env.cjs:58`)、
既定の説明文とタスク記録のコンテキスト窓(`scripts/provider/provider-task-log.cjs:58`)にも使われる。

**`profiles.<name>.requestTimeoutMs`** は、
API リクエストのタイムアウト(ミリ秒)で、1 以上の整数である。
既定値は `3000000`。
`API_TIMEOUT_MS` になる(`scripts/provider/lib/env.cjs:55`)。

**`profiles.<name>.shellTimeoutMs`** は、Bash ツールのタイムアウト(ミリ秒)で、1 以上の整数である。
既定値は `660000`。
`BASH_DEFAULT_TIMEOUT_MS` と `BASH_MAX_TIMEOUT_MS` の両方に同じ値が入る(`scripts/provider/lib/env.cjs:42`、`56-57`)。

**`profiles.<name>.subagentModel`** は、プロバイダー worker の subagent が使うモデルで、
`CLAUDE_CODE_SUBAGENT_MODEL` になる。
値が `opus` などの枠名ならその枠の ID に、それ以外ならそのままの文字列になる。
`null`(既定値)のときは `haiku` 枠、
なければ `models.default` の枠の ID が使われる(`scripts/provider/provider-worker.cjs:226-228`、
`scripts/provider/provider-task.cjs:466-468`)。
`provider-launch.cjs` で起動するセッションはこの値を使わない。

#### worker

**`profiles.<name>.roles`** は、`omc team` の worker のうちプロバイダーで動かす役割の一覧である。
既定値は `['executor']`。
一覧にない役割の worker は、
プロバイダーの変数と認証情報を取り除いた環境で Claude として動く(`scripts/provider/provider-worker.cjs:166`)。
`provider-task.cjs` のタスクは固定の役割 `executor` で動くので、
一覧に `executor` がなければ `start` は何も書かずに終了コード 2 で止まる(`scripts/provider/provider-task.cjs:557`)。
`OMC_PROVIDER_ROLES`(カンマ区切り)で上書きできる。

**`profiles.<name>.worker.model`** は、プロバイダーで動く worker に渡す `--model` である。
既定値は `'sonnet'`。
英数字で始まり、英数字、`.`、`_`、`-`、`[`、`]` だけからなる値でなければ、
worker の起動は終了コード 2 で止まる(`scripts/provider/provider-worker.cjs:178-182`)。
`provider-task` がタスクにモデルを指定した場合は、
そちらが優先される(`scripts/provider/provider-worker.cjs:281-283`)。
`OMC_PROVIDER_WORKER_MODEL` で上書きできる。

**`profiles.<name>.worker.effort`** は、プロバイダーで動く worker に渡す `--effort` で、
`low`、`medium`、`high`、`xhigh`、`max` のどれかである。
既定値は `'high'`。
読み手は `scripts/provider/provider-worker.cjs:283` と `provider-task.cjs` の `doctor` で、
`OMC_PROVIDER_WORKER_EFFORT` で上書きできる。

**`profiles.<name>.worker.tools`** は、プロバイダー worker が使えるツールの一覧である。
既定値は `['Bash', 'Read', 'Edit', 'Write', 'Grep', 'Glob']`。
`--tools` にカンマ区切りで渡され(`scripts/provider/lib/settings.cjs:205`、`226-231`)、
worker 用設定の `permissions.allow` にも同じ一覧が入る(`scripts/provider/lib/settings.cjs:155`)。
同時に `--permission-mode dontAsk` が付き、`--dangerously-skip-permissions` は外される。

**`profiles.<name>.worker.maxToolCalls`** は、
プロバイダー worker 1 人あたりのツール呼び出し回数の上限で、0 以上の整数である。
既定値は `0` で、`0` は無制限を表す。
正の値のとき、worker 用設定の env に `OMC_PROVIDER_MAX_TOOL_CALLS` が書かれ、
`provider-hook-need.cjs` が回数を数えて超えた呼び出しを拒否する(`scripts/provider/provider-worker.cjs:167`、`233-235`)。
タスクの報告や引き渡しに使う単独の `omc team api` コマンドは数えない。

**`profiles.<name>.worker.mcp`** は、プロバイダー worker に MCP サーバーを使わせるかどうかで、
`none` か `inherit` である。
既定値は `'none'` で、このとき呼び出し元が `--mcp-config` を渡していなければ、
`--strict-mcp-config --mcp-config '{"mcpServers":{}}'` が付く(`scripts/provider/provider-worker.cjs:200-205`)。
`inherit` では何も足さない。

**`profiles.<name>.worker.disableJev`** は、
プロバイダー worker と `provider-task doctor` の設定 env に `OMC_JEV=off` を書くかどうかである。
既定値は `true`(`scripts/provider/provider-worker.cjs:228`、`scripts/provider/provider-task.cjs:468`)。

**`profiles.<name>.worker.ruleFile`** は、
プロバイダー worker のシステムプロンプトに足す規則文のファイルで、`~` が展開される。
`null`(既定値)のときは `templates/provider/worker-rule.md` が使われる(`scripts/provider/provider-worker.cjs:174-175`)。
規則文が足されるのは、
`provider-advisor.cjs` が `provider-worker.cjs` と同じディレクトリにあるときだけである(`scripts/provider/provider-worker.cjs:246`)。

#### セッション起動

**`profiles.<name>.launch.disableJevInPrintMode`** は、
`provider-launch.cjs` が print モード(`-p`、`--print`)で起動するとき、
設定の写しと子プロセスの環境で `OMC_JEV=off` にするかどうかである。
既定値は `false`(`scripts/provider/provider-launch.cjs:84`、`88`)。

**`profiles.<name>.launch.jevWithoutCompaction`** は、
`provider-launch.cjs` が引き継いだ `OMC_JEV` の値から compaction の判定点だけを外すかどうかである。
既定値は `false`。
`disableJevInPrintMode` が効いた場合はそちらが優先される(`scripts/provider/provider-launch.cjs:89`)。

**`profiles.<name>.envPassthrough.names`** は、許可リストで作られるセッションと worker の環境に、
追加で通す変数名である。
既定値は `[]`。
認証情報として除外される変数は、ここに書いても通らない(`scripts/provider/lib/env.cjs:174-184`)。

**`profiles.<name>.envPassthrough.prefixes`** は、同じ環境に追加で通す変数名の接頭辞である。
既定値は `[]` で、除外の扱いは `names` と同じである(`scripts/provider/lib/env.cjs:175-177`)。

#### 同時実行の上限

**`profiles.<name>.limits.maxSessions`** は、
このプロファイルで同時に動くプロバイダーセッション(起動したセッションと worker)の数である。
既定値は `4`。
プロファイルの検証は 1 以上の整数なら通すが、
枠を取る `scripts/provider/lib/slots.cjs:97-103` と `provider-task.cjs:367-368` は 1 から 1024 までしか受け付けず、
それを超えると枠を取る時点で終了コード 2 になる。
`OMC_PROVIDER_MAX_SESSIONS` で上書きできる。

**`profiles.<name>.limits.slotWaitMs`** は、
上限に達しているときに空き枠を待つミリ秒数で、0 以上の整数である。
既定値は `120000` で、`0` なら待たずに拒否する(`scripts/provider/lib/slots.cjs:6`、`109`)。
`OMC_PROVIDER_SLOT_WAIT_MS` で上書きできる。

#### クォータ

`quota` は、プロバイダー worker を起動する前のクォータ判定(`scripts/provider/lib/quota.cjs` の `gate`)、
表示用の `provider-quota.cjs`、監視を続ける `provider-quota-guard.cjs` が読む。
`adapter` が `none` のときは判定も監視も行われない。

**`profiles.<name>.quota.adapter`** は、クォータの取得方式で、`monitor-limits` か `none` である。
既定値は `'none'` で、このとき起動前の判定は常に通す(`scripts/provider/lib/quota.cjs:155`)。

**`profiles.<name>.quota.url`** は、クォータを取得するエンドポイントの完全な URL である。
既定値は `null` で、`adapter` が `none` か値がなければ取得しない(`scripts/provider/lib/quota.cjs:52-54`)。
検証は空でない文字列かどうかだけで、`baseUrl` と違ってスキームの制限はない。
このエンドポイントには `Authorization` ヘッダーでプロバイダーのキーが送られる(`scripts/provider/lib/quota.cjs:86-91`)。
テスト用の `OMC_PROVIDER_QUOTA_URL` はループバックの起点だけを差し替え、パスはこの値から取る。

**`profiles.<name>.quota.authScheme`** は、クォータ取得時の `Authorization` ヘッダーの形で、
`bearer` なら `Bearer <キー>`、`raw` ならキーそのものを送る。
既定値は `'bearer'`(`scripts/provider/lib/quota.cjs:86`)。

**`profiles.<name>.quota.thresholds.pause`** は、
使用率(パーセント)がこの値以上で PAUSE と判定する閾値で、0 から 100 までの数である。
既定値は `96`。
起動前の判定では起動を終了コード 4 で拒否し、
`provider-quota-guard.cjs` は PAUSE マーカーを作る(`scripts/provider/lib/quota.cjs:35-40`、
`scripts/provider/provider-quota-guard.cjs:233`)。

**`profiles.<name>.quota.thresholds.stop`** は、使用率がこの値以上で STOP と判定する閾値で、
0 から 100 までの数である。
既定値は `99`。
`provider-quota-guard.cjs` は STOP のとき PAUSE と STOP の両方のマーカーを作り、
`quota.stopPattern` に一致するプロセスを終わらせる(`scripts/provider/provider-quota-guard.cjs:232`)。

**`profiles.<name>.quota.thresholds.weeklyAsWindow`** は、
5 時間の窓に加えて週の使用率も判定に使うかどうかである。
既定値は `true` で、`false` なら週の使用率は判定に使わない(`scripts/provider/lib/quota.cjs:42-46`)。

**`profiles.<name>.quota.exhaustedPercent`** は、失敗した worker の事後分類で、
クォータの窓のどれかがこの使用率以上ならクォータ切れとみなす値で、1 から 100 までの整数である。
既定値は `100`(`scripts/provider/lib/failure-class.cjs:16`、`27-29`)。
分類は `provider-worker.cjs:363` のイベント行と `provider-task.cjs:482` が使う。

**`profiles.<name>.quota.cacheSeconds`** は、
成功したクォータ応答を `<stateDir>/quota-cache.json` に保持する秒数で、0 以上の整数である。
既定値は `60` で、`0` ならキャッシュしない(`scripts/provider/lib/quota.cjs:79-82`)。
`provider-quota-guard.cjs` は常にキャッシュを使わずに取得する。

**`profiles.<name>.quota.pool.dir`** は、
PAUSE と STOP のマーカー、状態ファイル、`quota-guard.log` を置くディレクトリで、`~` が展開される。
既定値は `null`。
起動前の判定はここにマーカーがあれば拒否する(`scripts/provider/lib/quota.cjs:142-148`)。
`provider-quota-guard.cjs` はこの値がないと何も書かずに終了コード 2 で止まる(`scripts/provider/provider-quota-guard.cjs:245-246`)。
`OMC_PROVIDER_POOL_DIR` で上書きできる。

**`profiles.<name>.quota.pool.markers.pause`** は、一時停止マーカーのファイル名である。
既定値は `'PAUSE'`。

**`profiles.<name>.quota.pool.markers.stop`** は、停止マーカーのファイル名である。
既定値は `'STOP'`。

**`profiles.<name>.quota.pool.markers.state`** は、
`provider-quota-guard.cjs` が判定結果と使用率を書く状態ファイルの名前である。
既定値は `'QUOTA-STATE'`(`scripts/provider/provider-quota-guard.cjs:235`、`253`)。

**`profiles.<name>.quota.stopPattern`** は、
STOP と判定したとき `provider-quota-guard.cjs` が SIGTERM を送る(残ったものには SIGKILL を送る)プロセスを照合する正規表現である。
既定値は `null` で、`provider-quota-guard.cjs` はこの値がないと終了コード 2 で止まる(`scripts/provider/provider-quota-guard.cjs:247-248`)。
正規表現として不正な値は終了コード 2 になる。
`OMC_PROVIDER_STOP_PATTERN` で上書きできる。

#### エラーコード

**`profiles.<name>.errorCodes.quota`** は、
プロバイダーがクォータ切れのときに返すエラーコードの一覧で、0 以上の整数の配列である。
既定値は `[]`。
失敗した worker の出力やエラー文にこのコードがあれば、
事後分類はクォータ切れになる(`scripts/provider/lib/failure-class.cjs:14`、`24`)。

**`profiles.<name>.errorCodes.throttle`** は、
プロバイダーが速度制限のときに返すエラーコードの一覧である。
既定値は `[]`。
事後分類で速度制限として扱われる(`scripts/provider/lib/failure-class.cjs:15`)。

#### ローカルプロキシ

`proxy` は `provider-proxy.mjs` だけが読む。
読むのは `--profile <name>` か `OMC_PROVIDER_PROXY_PROFILE` でプロファイルを指定したときだけで、
指定がなければこのブロックは使われない(`scripts/provider/provider-proxy.mjs:305-313`)。
値の優先順は、コマンドライン、`OMC_PROVIDER_PROXY_*` 変数、プロファイル、
組み込みの既定値である(`scripts/provider/provider-proxy.mjs:323-351`)。

**`profiles.<name>.proxy.port`** は、プロキシが `127.0.0.1` で待ち受けるポートである。
プロファイルでは `null` か 1 から 65535 までの整数で、
`null`(既定値)のときはプロキシの定数 `33177` が使われる(`scripts/provider/provider-proxy.mjs:63`)。
空きポートを OS に選ばせる `0` はコマンドラインと環境変数でしか指定できない。

**`profiles.<name>.proxy.maxConcurrency`** は、
プロバイダーへ同時に送るリクエストの数で、1 以上の整数である。
既定値は `4`。

**`profiles.<name>.proxy.idleTimeoutSeconds`** は、
処理中のリクエストも新しいリクエストもない状態が続いたとき、サーバーを止めるまでの秒数である。
既定値は `0` で、`0` なら止まらない。

**`profiles.<name>.proxy.clientToken`** は、プロキシがクライアントに求めるトークンである。
既定値は `'auto'` で、最初の `start` が乱数のトークンを `<状態ディレクトリ>/client-token` に書く。
`none` はトークンを求めない互換モードである。
プロファイルの検証は空でない文字列なら通すが、プロキシは `auto`、`none`、
または `A-Z a-z 0-9 . _ ~ + / = -` からなる 8 文字以上の文字列しか受け付けず、
それ以外は起動時に終了コード 2 になる(`scripts/provider/provider-proxy.mjs:392-395`)。

**`profiles.<name>.proxy.hostCheck`** は、`Host` ヘッダーが `127.0.0.1:<port>`、`localhost:<port>`、
`[::1]:<port>` のどれかであることを求めるかどうかである。
既定値は `true`。
`false` にするか `--no-host-check` を付けると検査しない(`scripts/provider/provider-proxy.mjs:391`)。

**`profiles.<name>.proxy.nonRetryableBodyPatterns`** は、
429 や 5xx の応答本文がこのどれかに(大文字小文字を区別せずに)一致したら再試行せずにそのまま返す、
正規表現の配列である。
既定値は `[]` で、空なら 429 と 5xx はすべて再試行される。
コマンドラインか `OMC_PROVIDER_PROXY_NON_RETRYABLE_PATTERNS` に 1 つでもパターンがあれば、
プロファイルの値は使われない(`scripts/provider/provider-proxy.mjs:372-388`)。

**`profiles.<name>.proxy.retryMaxAttempts`** は、最初の試行の後に行う再試行の回数である。
既定値は `0` で、`0` はクライアントが待っている限り無制限を表す。

**`profiles.<name>.proxy.retryBaseDelayMs`** は、
指数バックオフの初期値(ミリ秒)で、1 以上の整数である。
既定値は `1000`。

**`profiles.<name>.proxy.retryMaxDelayMs`** は、指数バックオフの上限(ミリ秒)である。
既定値は `30000`。
`retryBaseDelayMs` より小さい値は `retryBaseDelayMs` に引き上げられる(`scripts/provider/provider-proxy.mjs:351`)。

**`profiles.<name>.proxy.retryAfterCapMs`** は、
`Retry-After` で指定された待ち時間の上限(ミリ秒)である。
既定値は `120000`。

**`profiles.<name>.proxy.retryJitterMs`** は、バックオフに足す揺らぎの最大値(ミリ秒)で、
`Retry-After` には足さない。
既定値は `0`。

**`profiles.<name>.proxy.maxBufferedBodyBytes`** は、
再送のために保持するリクエスト本文の最大バイト数で、これより大きい本文には 413 を返す。
既定値は `64 * 1024 * 1024`(64 MiB)。

**`profiles.<name>.proxy.heldBodyCapBytes`** は、
再試行するか決める間にメモリに保持する 429/5xx 本文の最大バイト数である。
既定値は `64 * 1024`(64 KiB)。

**`profiles.<name>.proxy.connectTimeoutMs`** は、
上流への接続を開くまでのタイムアウト(ミリ秒)である。
既定値は `30000`。

**`profiles.<name>.proxy.responseHeaderTimeoutMs`** は、
リクエストを送ってから応答ヘッダーを受け取るまでのタイムアウト(ミリ秒)である。
既定値は `300000`。
応答本文全体の時間制限はない。

**`profiles.<name>.proxy.stopGraceMs`** は、サーバーに停止を指示したとき、
処理中のリクエストに与える猶予(ミリ秒)である。
既定値は `2000`。

**`profiles.<name>.proxy.logMaxBytes`** は、`proxy.log` をローテートする大きさ(バイト)で、
1 世代前のファイルを残す。
既定値は `8 * 1024 * 1024`(8 MiB)。

#### Bash ガード

`guard` の 4 つの一覧は、セッション設定を作るときに JSON にまとめられ、
env の `OMC_PROVIDER_GUARD` に書かれる(`scripts/provider/lib/settings.cjs:250-265`)。
プロバイダープロセスの PreToolUse フック `scripts/provider/provider-bash-guard.cjs` がこれを読む。

**`profiles.<name>.guard.blockedCommands`** は、Bash ガードが拒否するコマンド名の一覧である。
既定値は `['claude', 'claude-code', 'provider-launch', 'provider-worker', 'provider-team', 'provider-task', 'provider-slot-hold']`。
値を書くと一覧全体が置き換わる。

**`profiles.<name>.guard.allowedCommands`** は、Bash ガードが通すコマンド名の一覧である。
既定値は `['provider-advisor']`。

**`profiles.<name>.guard.extraProtectedPatterns`** は、
コマンドに含まれていたら拒否する追加のパターンである。
既定値は `[]`。
キーファイルとプロファイルファイルのファイル名、`worker-settings`、
`git-baseline` は自動でこの前に加えられる(`scripts/provider/lib/settings.cjs:254-263`)。

**`profiles.<name>.guard.extraProtectedPaths`** は、追加で保護するパスの一覧である。
既定値は `[]`。

#### 相談役

`advisor` は、プロバイダー worker が上位モデルに相談する `provider-advisor.cjs` の設定である。
相談役は `OMC_PROVIDER` が指すプロファイルを読み、
読めなければこのブロックの既定値を使う(`scripts/provider/provider-advisor.cjs:67-75`)。

**`profiles.<name>.advisor.claudeBinary`** は、相談役が起動する `claude` の場所である。
決定順は `OMC_PROVIDER_ADVISOR_CLAUDE_BIN`、この値、
`PATH` 上で shim ディレクトリと生成済み shim を除いた最初の `claude` で、
見つからなければ終了コード 127 になる(`scripts/provider/provider-advisor.cjs:170-176`)。

**`profiles.<name>.advisor.commandName`** は、
worker の shim ディレクトリに置く相談役のコマンド名である。
既定値は `'provider-advisor'`。
worker 用設定の env に `OMC_PROVIDER_ADVISOR_COMMAND` として書かれ、
rescue フックの案内文に使われる(`scripts/provider/provider-worker.cjs:222`、`228`)。

**`profiles.<name>.advisor.defaultModel`** は、
`OMC_PROVIDER_ADVISOR_MODEL` が空のときに相談役が使うモデルである。
既定値は `'opus'`(`scripts/provider/lib/profile.cjs:480-485`)。

**`profiles.<name>.advisor.models`** は、相談役に許すモデルの一覧である。
既定値は `['opus', 'sonnet', 'fable']`。
`OMC_PROVIDER_ADVISOR_MODEL` がこの一覧にない場合、
相談は始まる前に終了コード 2 で拒否される(`scripts/provider/provider-advisor.cjs:95`、`151`)。

**`profiles.<name>.advisor.timeoutSeconds`** は、1 回の相談の制限時間(秒)で、1 以上の整数である。
既定値は `600`。
超えると終了コード 124 になる。
テスト用の `OMC_PROVIDER_ADVISOR_TIMEOUT_MS` が正の値ならそちらが使われる(`scripts/provider/provider-advisor.cjs:92`)。

**`profiles.<name>.advisor.roleFile`** は、相談役のシステムプロンプトにする役割文のファイルである。
`null`(既定値)のときは `templates/provider/advisor-role.md` が使われる。
ファイルや必要な節がなければ、黙って代わりの文を使うことはせず、
終了コード 2 で拒否する(`scripts/provider/provider-advisor.cjs:227-245`)。

**`profiles.<name>.advisor.limits.perTask`** は、`OMC_PROVIDER_ADVISOR_LIMIT=1` のときの、
タスクあたりの相談回数の上限である。
既定値は `4`。
タスクはチームの状態ルート、チーム名、タスク ID の組で区別される。
正の整数の `OMC_PROVIDER_ADVISOR_LIMIT_PER_TASK` があればそちらが優先される(`scripts/provider/lib/advisor-limit.cjs:49-55`)。

**`profiles.<name>.advisor.limits.perGroup`** は、同じ条件での、チームあたりの相談回数の上限である。
既定値は `4`。
`OMC_PROVIDER_ADVISOR_LIMIT_PER_GROUP` が優先される。

**`profiles.<name>.advisor.limits.topSlots`** は、
最上位モデルの相談を同時に何件まで走らせるかの上限で、
マシン全体で 1 つの先入れ先出しの待ち行列が管理する。
既定値は `2`。
待ち行列に入るのは、相談のモデルが文字列 `opus` のときだけである(`scripts/provider/provider-advisor.cjs:329`)。
`OMC_PROVIDER_ADVISOR_TOP_SLOTS` が優先される。

**`profiles.<name>.advisor.limits.queueWaitMs`** は、その待ち行列で待つ時間(ミリ秒)である。
既定値は `15000`。
待ちきれなければ終了コード 2 になる(`scripts/provider/provider-advisor.cjs:330-333`)。
`OMC_PROVIDER_ADVISOR_QUEUE_WAIT_MS` が正の値ならそちらが使われる。

#### rescue フック

`rescue` の 3 つの値は、
`provider-worker.cjs:236-240` が worker 用設定の env に `OMC_PROVIDER_RESCUE`、
`OMC_PROVIDER_RESCUE_THRESHOLD`、`OMC_PROVIDER_RESCUE_ADVISOR_LIMIT` として書く。
同じ名前の環境変数が呼び出し元にあれば、そちらが優先される。
読むのは PreToolUse、PostToolUse、
PostToolUseFailure の `Bash` に登録される `scripts/provider/provider-hook-rescue.cjs` である。

**`profiles.<name>.rescue.mode`** は、rescue フックの動作で、
`off`、`shadow`、`active` のどれかである。
既定値は `'off'` で、このときフックは登録されない。
`shadow` は記録だけを行い、`active` は同じ失敗が続いた検査コマンドの次の実行を、
相談役に相談するまで拒否する。

**`profiles.<name>.rescue.threshold`** は、
同じ失敗の形が進展なしに何回続いたら相談を求めるかで、0 以上の整数である。
既定値は `2`。

**`profiles.<name>.rescue.advisorLimit`** は、rescue での相談回数の上限で、
超えるとタスクを保留にする。
既定値は `2`。

---

### deep-interview の設定(`settings.json` の `omc` キー)

Claude Code の `settings.json` に置く `omc` オブジェクトのうち、
OMC が読むのは `omc.deepInterview.ambiguityThreshold` の 1 つだけである。
読む場所はユーザーの `<CLAUDE_CONFIG_DIR または ~/.claude>/settings.json` とプロジェクトの `<カレントディレクトリ>/.claude/settings.json` で、
プロジェクトの値が有効ならそれを、なければユーザーの値を、どちらもなければ既定値 `0.2` を使う。
HUD の `omcHud` と違い、プロジェクトの `settings.json` も読む。

値を解決する関数 `getDeepInterviewAmbiguityThresholdResolution()`(`src/features/builtin-skills/skills.ts:124-139`)は、
組み込み skill の loader が `SKILL.md` の本文に値を埋め込むときに使う(`:183-200`)。
ただし、この loader を呼ぶのは `src/features/delegation-enforcer.ts` の `resolveBundledSkillPrimary()`(`:194-208`)と doctor の skill 名の一覧(`src/cli/commands/doctor-conflicts.ts:560`)だけである。
前者を呼び出し元へ辿ると `enforceModel()` と `getModelForAgent()` に行き着くが、
どちらにもテスト以外の呼び出し元がない。
plugin として動く場合は Claude Code が `skills/deep-interview/SKILL.md` をそのまま読み込み、
その Phase 0(`skills/deep-interview/SKILL.md:74-90`)がモデルに両方の `settings.json` を読ませて同じ順で値を決めさせる。
したがって、通常の利用でこの値を反映するのはモデルである。

#### 全項目一覧

| キー | 型 | 既定値 | 環境変数 | 読み手の状態 | 内容 |
|---|---|---|---|---|---|
| `omc.deepInterview.ambiguityThreshold` | number(0 以上 1 以下) | `0.2` | — | プロンプトのみ | deep-interview が質問を終える曖昧さの閾値 |

**`omc.deepInterview.ambiguityThreshold`** は、
`deep-interview` skill が要件の曖昧さを採点するときの閾値で、
曖昧さがこの値以下になるとインタビューを終えて仕様を書く段階へ進む。
0 以上 1 以下の有限の数値だけが有効で、
それ以外の値や型は無視して次の候補を使う(`src/features/builtin-skills/skills.ts:113-116`)。
既定値は `0.2`(`:77`)。
skill は最初の出力で `Deep Interview threshold: <百分率> (source: <ファイル>)` を表示し、
値と出どころを状態と最終的な仕様に記録する。
コード側の解決関数は組み込み skill の loader からしか呼ばれず、
plugin として動く場合は `SKILL.md` の指示に従ってモデルが読むため、
読み手の状態は `プロンプトのみ` とした。

---

### この設定面での文書とコードの食い違い

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `config.json` の場所 | `docs/REFERENCE.md:1234-1237` は、Linux/Unix では `${XDG_CONFIG_HOME:-~/.config}/omc/config.json`、macOS と Windows では `~/.omc/config.json` とし、旧来の `~/.omc/config.json` は「該当する場合」に予備として読むと書く。`OMC_HOME` には触れない | `src/utils/paths.ts:153-162` と `scripts/code-simplifier.mjs:67-79` は、`OMC_HOME` が設定されていれば `$OMC_HOME/config.json` だけを見る。予備に進むのは前の候補のファイルが存在しない場合だけで、存在するが JSON として読めない場合は進まずに設定なしとして扱う |
| `notificationCooldown.sessionIdleSeconds` | `docs/` にも `README.md` にも説明がない | 登録済みの `scripts/persistent-mode.mjs:551` が `~/.omc/config.json` だけから読む。`OMC_HOME` と XDG の場所を見ず、`codeSimplifier` を読む `scripts/code-simplifier.mjs` と探す場所が違う。候補の並びを使う `src/hooks/persistent-mode/index.ts:666` は `src/hooks/bridge.ts` からだけ呼ばれる |
| `mcp-registry.json` の形と場所 | `docs/REFERENCE.md:365-376` は「MCP レジストリに追加する」とし、例として `{"mcpServers": {"remoteOmc": {...}}}` を示す。ファイル名と場所、`OMC_MCP_REGISTRY_PATH` は書かれていない | `src/installer/mcp-registry.ts:196-213` は最上位のキーをそのままサーバー名として読む。例の形をレジストリに書くと、`mcpServers` という名前の、`command` も `url` も持たないエントリーとして捨てられる。場所は `OMC_MCP_REGISTRY_PATH`、なければ `getGlobalOmcConfigCandidates('mcp-registry.json')` である(`src/installer/mcp-registry.ts:54-68`) |
| 相談役が読むプロファイルファイル | `docs/PROVIDER-WORKERS.md:303` は、相談役はプロファイルを既定のパスから探し、worker の環境は `OMC_PROVIDER_PROFILES_FILE` を持たないと書く(`scripts/provider/provider-advisor.cjs:67` のコメントも同じ)。同じ文書の `:66` は、worker の設定 env に `OMC_PROVIDER_PROFILES_FILE` が書かれると書く | `scripts/provider/provider-worker.cjs:232` は worker の設定 env に `OMC_PROVIDER_PROFILES_FILE` を書き、相談役の `loadProfile` はそれを `scripts/provider/lib/profile.cjs:344-349` で読む。`:66` の記述がコードと一致する |
| `profiles.<name>.subagentModel` | `docs/PROVIDER-WORKERS.md:32` は「Model for subagents」とだけ書く | `CLAUDE_CODE_SUBAGENT_MODEL` に反映するのはプロバイダー worker(`scripts/provider/provider-worker.cjs:226-228`)と `provider-task doctor`(`scripts/provider/provider-task.cjs:466-468`)だけで、`provider-launch.cjs` で起動するセッションには反映されない |
| `profiles.<name>.limits.maxSessions` | `docs/PROVIDER-WORKERS.md:42` は integer、既定値 `4` とだけ書き、上限を書かない | プロファイルの検証(`scripts/provider/lib/profile.cjs:206`)は 1 以上の整数を通すが、`scripts/provider/lib/slots.cjs:97-103` と `scripts/provider/provider-task.cjs:367-368` は 1 から 1024 までしか受け付けず、それを超える値は枠を取る時点で終了コード 2 になる |
| `profiles.<name>.proxy.clientToken` | `docs/PROVIDER-WORKERS.md:46` のプロファイル表は既定値 `auto` だけを書く(8 文字以上の条件は環境変数表の `:113` とオプション表の `:392` にある) | プロファイルの検証(`scripts/provider/lib/profile.cjs:238-241`)は空でない任意の文字列を通し、`scripts/provider/provider-proxy.mjs:392-395` が起動時に 8 文字以上かつ許された文字だけからなるかを検査して、外れれば終了コード 2 にする |

## 環境変数

この章は、OMC のランタイムコードがプロセスの環境から読む環境変数をすべて扱う。
対象は `dev` ブランチのコミット `8eece40` である。

「読む」とは、テスト以外のランタイムコードが変数の値を参照することを指す。
TypeScript と JavaScript では `process.env.X`、`process.env['X']`、`process.env` からの分割代入、
プロセスの環境を保持するオブジェクト(`env`、`sourceEnv`、`baseEnv` など。
既定引数が `process.env` の関数を含む)に対する同じ形、`'X' in env`、
plugin ホストの `$.env.get('X')`(`hooks/jev-compaction.mjs`)を数える。
リテラルの変数名を受け取って `env[name]` を読むヘルパーも読みとして数える。
対象のヘルパーは `switchOn`、`isDenialSwitchOn`、`positiveInt`、`positiveMib`、
`readLimit`、`isJevFlagOn`、`readPercentThresholdEnv`、`readPositiveIntegerEnv`、
`readPositiveIntEnv`、`readEnvValue`、`parseFloatEnv`、`parseIntEnv`、
`number` と `value`(プロバイダーの advisor と rescue)、`firstEnvValue`、`getArg`、
`parseTimeoutMs` である。
間接的な読みも数える。
対象は、モジュール定数(`FOO_ENV = 'OMC_X'`)を介した `env[FOO_ENV]`、
名前の一覧を反復して `env[key]` を読むもの(`TIER_ENV_KEYS`、`TIER_TO_DEFAULT_ENV_KEYS*`、
`DIRECT_MODEL_ENV_KEYS`、`CONFIG_ENV_KEYS`、`SESSION_ID_ENV_VARS`、`TEMP_VARS`、`ADVISOR_CONTROLS`、
`ENV_OVERRIDES`)、実行時に組み立てられる名前である。
組み立てられる名前は展開して数える。
`OMC_MODEL_ALIAS_{HAIKU,SONNET,OPUS,FABLE}`(`src/config/loader.ts:349`)、
P が `CODEX`、`GEMINI`、`GROK`、`CURSOR`、
`ANTIGRAVITY` の `OMC_EXTERNAL_MODELS_DEFAULT_<P>_MODEL` と `OMC_<P>_DEFAULT_MODEL`(`src/team/model-contract.ts:691`)、
22 個の `OMC_PROVIDER_PROXY_<SUFFIX>`(`scripts/provider/provider-proxy.mjs:306-392`)、
`OMC_TEST_TOOL_FAILURE_{INITIAL,FINAL}_SCAN_{READY,RELEASE}_PATH`(`scripts/session-start.mjs:367`)、
OpenClaw のルーティングのスナップショット(`src/hooks/session-end/cleanup-manifest.ts:51`)、
パターン `OMC_JEV_EXCERPT_CHARS_<POINT>`(1 行として数える。
`src/hooks/jev/config.ts:151`)がこれに当たる。
シェルスクリプトでは `$X`、`${X}`、`${X:-...}` を数える。
同じツールディレクトリ内で代入されている名前は、
`${X:-...}` のように既定値付きで読まれる場合だけ数え、
bash の組み込み変数(`BASH_REMATCH`、`REPLY` など)は数えない。
Python では `os.environ[...]`、`os.environ.get(...)`、`os.getenv(...)` を数える。

探索範囲は `src/`、`scripts/`(`package.json` の `files` に含まれ、すべて配布される)、
`hooks/`、`templates/`、`bin/`、`skills/**/scripts/**`、`skills/**/lib/**`、`skills/**/*.sh`、
および HUD の statusline wrapper として書き出される JavaScript の `scripts/lib/hud-wrapper-template.txt` である。
`dist/`、`bridge/`、`node_modules/`、`__tests__/`、`test/`、`tests/`、`*.test.*`、`*.spec.*`、
`benchmark*/`、`geobench/`、`scripts/test-pr25.sh`、コメント行は除外した。

数えないものは次のとおりである。
変数への書き込み(`env.X = ...`、子プロセス用環境のオブジェクトキー、`delete env.X`)、
Claude Code の設定ファイルの `env` ブロックの読み(`settings.env.X`)、
`OMC_*` という名前の定数やマーカー(`OMC_STARTUP_GUIDANCE_MAX_CHARS`、`OMC_START_MARKER` など)は数えない。
値に OMC が何もせず、子プロセスの環境へ写すだけの許可リスト(daemon と reply-listener の `DAEMON_ENV_ALLOWLIST`、
`WORKER_MODEL_ENV_ALLOWLIST`、`SAFE_BASELINE_ENV_KEYS`、
プロバイダーの `BASE_ENV`/`WORKER_ENV`/`SESSION_ENV`、`TMUX_ENV_FORWARD` など)にだけ現れる名前も数えない。
該当するのは次の 44 個である: `ALL_PROXY`、`ANTHROPIC_*`(接頭辞)、`AWS_DEFAULT_REGION`、
`AWS_PROFILE`、`AWS_REGION`、`CLAUDE_SECURESTORAGE_CONFIG_DIR`、`COLORTERM`、`CURL_CA_BUNDLE`、
`DISABLE_AUTOUPDATER`、`DISABLE_ERROR_REPORTING`、`GIT_CEILING_DIRECTORIES`、`GIT_COMMON_DIR`、
`GIT_CONFIG_COUNT`、`GIT_CONFIG_GLOBAL`、`GIT_CONFIG_NOSYSTEM`、`GIT_CONFIG_PARAMETERS`、
`GIT_CONFIG_SYSTEM`、`GIT_DIR`、`GIT_DISCOVERY_ACROSS_FILESYSTEM`、`GIT_EXEC_PATH`、
`GIT_INDEX_FILE`、`GIT_WORK_TREE`、`LANG`、`LC_ALL`、`LC_CTYPE`、`LOGNAME`、`NODE_EXTRA_CA_CERTS`、
`OMC_CONFIG_PATH`、`OMC_HOOK_BRIDGE`、`REQUESTS_CA_BUNDLE`、`SSH_AUTH_SOCK`、`SSL_CERT_DIR`、
`SSL_CERT_FILE`、`SystemRoot`、`TERM`、`TMUX_TMPDIR`、`TZ`、`USER`、`USERNAME`、`ZAI_API_KEY`、
`http_proxy`、`https_proxy`、`no_proxy`、`windir`。
このリストに利用者が名前を足す `OMC_TEAM_WORKER_ENV_PASSTHROUGH` 自体は読まれるので数える。

探索範囲の外でだけ読まれる名前も数えない。
`OMC_FIVE_HOUR_GUARD_CONFIG` は `tools/five-hour-guard/` の Python ツールだけ、
`OMC_PARENT_PID` は `bridge/gyoshu_bridge.py:969` だけ、
`OMC_SETUP_PLUGIN_ROOT` は `skills/omc-setup/phases/*.md` の中でモデルが実行する Bash の断片だけが読む。
設定ファイルが名前を決める変数(force-delegation ルールの `bypassEnv`、
プロバイダーのプロファイルの `apiKey.env`)も実際に読まれるが、名前が設定次第なので一覧にできない。

この規則で数えた環境変数は全部で 620 個あり、`OMC_*` が 482 個、それ以外が 138 個である。
分類は 5 つで、利用者向け 462 個、内部用 44 個、デバッグ・テスト用 74 個、ビルド・CI 用 23 個、
プラットフォーム 17 個である。

- `利用者向け`: 利用者が設定して OMC の挙動を変えるための変数。
  Claude Code や CI が設定し、OMC がそれを読むだけの変数もここに入れた。
- `内部用`: OMC が自分の子プロセスに渡すために設定する変数。
  設定する側のファイルは各節の段落に示す。
- `デバッグ・テスト用`: デバッグ出力の有効化、テストでの時計や経路の差し替えなど、
  診断と試験のための変数。
- `ビルド・CI 用`: 読み手がすべてリリース、CI、棚卸し、デモ用のスクリプトである変数。
  独立したグループにまとめた。
- `プラットフォーム`: パス、シェル、一時ディレクトリ、Windows 対応のために読む OS や端末の汎用変数。
  数には含めるが表には載せず、
  ここに 1 行で挙げる: `APPDATA`、`CI`、`COLUMNS`、`COMSPEC`、`HOME`、`LOCALAPPDATA`、`NODE_ENV`、
  `OS`、`PATH`、`PATHEXT`、`PREFIX`、`SHELL`、`SYSTEMROOT`、`TEMP`、`TMP`、`TMPDIR`、`USERPROFILE`。

表に載せる変数は、プラットフォームの 17 個を除く 603 個である。
グループごとの内訳は次のとおり。

| グループ | 変数の数 | 利用者向け | 内部用 | デバッグ・テスト用 | ビルド・CI 用 |
|---|---:|---:|---:|---:|---:|
| 設定とモデルルーティング | 45 | 44 | 1 | 0 | 0 |
| フックと停止スイッチ | 52 | 37 | 1 | 14 | 0 |
| Jev(TypeSafe の判定フック) | 140 | 134 | 4 | 2 | 0 |
| 状態とパス | 22 | 19 | 1 | 2 | 0 |
| チームと worker | 77 | 54 | 22 | 1 | 0 |
| 通知 | 39 | 37 | 0 | 2 | 0 |
| HUD | 12 | 9 | 1 | 2 | 0 |
| autopilot・ralph・ultragoal モード | 7 | 6 | 1 | 0 | 0 |
| プロバイダーと外部 CLI | 103 | 78 | 8 | 17 | 0 |
| 自動更新とインストール | 12 | 7 | 3 | 2 | 0 |
| LSP とツール | 10 | 10 | 0 | 0 | 0 |
| その他 | 61 | 27 | 2 | 32 | 0 |
| ビルド・CI・開発用スクリプト | 23 | 0 | 0 | 0 | 23 |
| 計 | 603 | 462 | 44 | 74 | 23 |

`OMC_JEV_EXCERPT_CHARS_<POINT>` は 1 つの変数ではなく名前のパターンで、1 行として数えた。
`src/hooks/jev/config.ts:151` が環境のすべてのキーを `^OMC_JEV_EXCERPT_CHARS_([A-Z0-9_]+)$` と照合する。

各グループの表の列は次の意味である。
「形式」は受け付ける値の形、「未設定時」は変数がないときの挙動または既定値、
「対応する設定キー」はその変数が上書きする、
または競合する OMC 設定ファイルのキー(プロバイダーのプロファイルのフィールドを含む)で、
ないときは `—` とする。
「読み手」は主な読み取り箇所の `ファイル:行` と、その変数を読む箇所の総数である。

### 主要な変数

OMC 全体を止める変数は `DISABLE_OMC` である。
TypeScript のフック bridge は、
値が `"1"` か `"true"` のときフックの処理に入る前に `{continue: true}` を返す(`src/hooks/bridge.ts:3135`)。
この変数は 19 個のランタイムファイルの 36 箇所で調べられている。
ただし、単独で動くフックスクリプトのうち 2 つは `"1"` しか受け付けない。
PreToolUse の `scripts/pre-tool-enforcer.mjs:3210` と `templates/hooks/keyword-detector.mjs:1810` である。
このため `DISABLE_OMC=true` では PreToolUse の enforcer が動き続ける。
すべてを止めるには `1` を設定する。
`omc doctor` はこの変数を報告し(`src/cli/commands/doctor-conflicts.ts:367`)、
`omc` は tmux セッションへ転送する(`src/cli/launch.ts:1124`)。
プロバイダー advisor は自分の子プロセスに `DISABLE_OMC=1` を設定する(`scripts/provider/provider-advisor.cjs:203`)。

個別のフックを止める変数は `OMC_SKIP_HOOKS` である。
値はカンマ区切りのトークンで、
プロセスごとに一度だけ解析してキャッシュする(`src/hooks/bridge.ts:3109-3115`)。
bridge は各トークンを自分のフック種別と比べる。
単独のスクリプトはそれぞれ自分のトークンと比べる。
トークンは `pre-tool-use`、`post-tool-use`、`post-tool-use-failure`、
`keyword-detector`、`persistent-mode`、`stop-continuation`、`subagent-tracker`、
`skill-injector`、`project-memory-posttool`、`workflow-drift-guard`、
および Jev の task-list フック用の `task-list`(`scripts/lib/jev-task-list.mjs:1010-1012`)である。
トークンを検証するコードはなく、未知のトークンは無視される。

状態の置き場所は `OMC_STATE_DIR` が最優先で決める。
`getOmcRoot()` は `OMC_STATE_DIR`、`.omc-workspace` マーカー、git のルート、
カレントディレクトリの順に状態ルートを決める(`src/lib/worktree-paths.ts:30`、読み取りは `:1265`)。
この変数があると、
状態は `$OMC_STATE_DIR/<basename>-<sha256(origin URL またはルート)の先頭 16 文字>/` に置かれる。
git 管理外のディレクトリは `$OMC_STATE_DIR/non-git` に対応する。
`dist/` がないときはフック側の `scripts/lib/state-root.mjs:128-138` が同じ計算をする。
Claude Code の `settings.json` の `env` ブロックにあるこの変数も調べられるが、
状態ツリーが分かれることを警告するためだけで、
ルートの選択には使われない(`src/lib/worktree-paths.ts:1009-1036`)。
tmux のペインと team の worker には転送される。
Claude Code の設定ディレクトリは `CLAUDE_CONFIG_DIR` が `~/.claude` の代わりになり(`src/utils/config-dir.ts:38`)、
settings、エージェント、plugin の登録情報、HUD のキャッシュがまとめて移る。
OMC のグローバルな設定と状態のルートは `OMC_HOME` が決める。

多くの設定キーは環境変数で上書きできる。
`loadEnvConfig()`(`src/config/loader.ts:284`)は環境変数を設定キーへ写す。
`OMC_ROUTING_ENABLED` は `routing.enabled`、`OMC_ROUTING_FORCE_INHERIT` は `routing.forceInherit`、
`OMC_ROUTING_DEFAULT_TIER` は `routing.defaultTier`、
`OMC_ESCALATION_ENABLED` は `routing.escalationEnabled` に写る。
同様に `OMC_MODEL_ALIAS_<TIER>` は `routing.modelAliases`、
`OMC_PARALLEL_EXECUTION` は `features.parallelExecution`、`OMC_LSP_TOOLS` は `features.lspTools`、
`OMC_MAX_BACKGROUND_TASKS` は `permissions.maxBackgroundTasks`、`EXA_API_KEY` は `mcpServers.exa`、
`OMC_EXTERNAL_MODELS_*` と `OMC_<P>_DEFAULT_MODEL` は `externalModels.*` に写る。
結果は利用者と project の設定ファイルの後に deep merge されるので、
これらの変数は設定ファイルより優先される(`:866-867`)。
真偽値は `=== "true"` だけを真とし、`"1"` はこれらのキーでは偽になる。

モデル tier の変数はこれと逆で、既定値を与えるだけである。
LOW tier は `OMC_MODEL_LOW`、`CLAUDE_CODE_BEDROCK_HAIKU_MODEL`、
`ANTHROPIC_DEFAULT_HAIKU_MODEL` のうち最初の空でない値になる。
MEDIUM と HIGH も同じ順(`OMC_MODEL_MEDIUM` と `..._SONNET_MODEL`、`OMC_MODEL_HIGH` と `..._OPUS_MODEL`)で決まる。
どれもなければ組み込みの `claude-haiku-4-5`、`claude-sonnet-5`、
`claude-opus-4-8` を使う(`src/config/models.ts:22-37`、`:57-69`)。
設定ファイルの `routing.tierModels` は後から merge されるので、これらの変数より優先される。
ここには FABLE tier はない。
`*_FABLE_MODEL` という変数は PreToolUse の enforcer、Jev の delivery guard、
delegation-enforcer のキャッシュキーだけが読む。
PreToolUse の enforcer は tier の別名を `OMC_SUBAGENT_MODEL`、
Claude Code の変数の順で解決する(`scripts/pre-tool-enforcer.mjs:174-179`)。
Claude Code は `OMC_MODEL_<TIER>` を読まないので、enforcer はこれを意図的に使わない。

`routing.forceInherit` は自動で有効になることがある(`src/config/loader.ts:869-884`、
`src/config/models.ts:451-495`)。
条件は 2 つある。
1 つは、`OMC_ROUTING_FORCE_INHERIT` が未設定で、
設定の `routing.forceInherit` がまだ `true` でないことである。
もう 1 つは、次のいずれかに当たることである。

- `CLAUDE_CODE_USE_BEDROCK` か `CLAUDE_CODE_USE_VERTEX` が `"1"` または `"true"` である。
- `CLAUDE_MODEL` か `ANTHROPIC_MODEL` が Bedrock の ID、`vertex_ai/` の ID、
  Claude 以外の ID のいずれかである。
- `ANTHROPIC_BASE_URL` が `anthropic.com` を含まない URL であるか、SSRF 検査に通らない。

設定ファイルに `routing.forceInherit: false` と書いても、この自動判定は止まらない。
判定は `!== true` を調べるからである。
止めるには `OMC_ROUTING_FORCE_INHERIT` を(値は何でもよい)設定する。

plugin のルートは `OMC_PLUGIN_ROOT` と `CLAUDE_PLUGIN_ROOT` で決まる。
`omc --plugin-dir <path>` は `OMC_PLUGIN_ROOT` を設定し、
既存の値を上書きするときは警告する(`src/cli/index.ts:98-106`)。
installer はこの変数で plugin のルートを探す(`src/installer/index.ts:1434`)。
`CLAUDE_PLUGIN_ROOT` も設定されていて 2 つが別のディレクトリを指すと、
plugin ルートの判定は `unknown` を返し、後片付けは無効になる。
HUD の wrapper は `OMC_PLUGIN_ROOT` を最初に試す(`scripts/lib/hud-wrapper-template.txt:111-113`)。
plugin をローカルで開発するときにも使う。

無人モードのトークン予算は `OMC_RUN_BUDGET_TOKENS` と `OMC_BUDGET_ENFORCE` で決まる。
`scripts/budget-guard.mjs` は `hooks/hooks.json:335` に登録された Stop フックである。
`OMC_RUN_BUDGET_TOKENS` が正の数のときだけ働き、
`OMC_BUDGET_ENFORCE` の既定値 `shadow` では判定を記録するだけである。
`active` にすると予算の 90% で警告し、100% で Stop を止める(`scripts/budget-guard.mjs:144-215`)。

Jev のフックを動かすには `TYPESAFE_API_KEY` と `OMC_JEV` の両方が要る。
`TYPESAFE_API_KEY` がなければ Jev は呼び出しも外部への通信もしない。
キーがあっても、`OMC_JEV` で判定点を有効にしない限り何も動かない。
要求の送信先は `OMC_JEV_ENDPOINT`(既定 `https://api.typesafe.ai/v1/systemone`)である。

---

### 設定とモデルルーティング(45)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `ANTHROPIC_BASE_URL` | 利用者向け | URL | Anthropic API とみなす | `routing.forceInherit` | `src/config/models.ts:434`(14 箇所) | proxy の判定、HUD の使用量 API の選択 |
| `ANTHROPIC_DEFAULT_FABLE_MODEL` | 利用者向け | モデル ID | 未設定 | — | `src/features/delegation-enforcer.ts:40`(4 箇所) | PreToolUse での fable 別名の解決 |
| `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 利用者向け | モデル ID(Bedrock/Vertex の ID も可) | 連鎖の次のキー、最後に `claude-haiku-4-5` | `routing.tierModels.LOW` | `src/config/models.ts:22`(5 箇所) | LOW tier の連鎖の 3 番目 |
| `ANTHROPIC_DEFAULT_OPUS_MODEL` | 利用者向け | モデル ID(Bedrock/Vertex の ID も可) | 連鎖の次のキー、最後に `claude-opus-4-8` | `routing.tierModels.HIGH` | `src/config/models.ts:22`(5 箇所) | HIGH tier の連鎖の 3 番目 |
| `ANTHROPIC_DEFAULT_SONNET_MODEL` | 利用者向け | モデル ID(Bedrock/Vertex の ID も可) | 連鎖の次のキー、最後に `claude-sonnet-5` | `routing.tierModels.MEDIUM` | `src/config/models.ts:22`(6 箇所) | MEDIUM tier の連鎖の 3 番目 |
| `ANTHROPIC_MODEL` | 利用者向け | モデル ID | 未設定 | `routing.forceInherit` | `src/config/models.ts:18`(12 箇所) | セッションモデル(2 番目のキー) |
| `CLAUDE_CODE_BEDROCK_FABLE_MODEL` | 利用者向け | モデル ID | 未設定 | — | `src/features/delegation-enforcer.ts:40`(4 箇所) | PreToolUse での fable 別名の解決 |
| `CLAUDE_CODE_BEDROCK_HAIKU_MODEL` | 利用者向け | Bedrock の inference profile または application profile の ID | 連鎖の次のキー、最後に `claude-haiku-4-5` | `routing.tierModels.LOW` | `src/config/models.ts:22`(5 箇所) | LOW tier の連鎖の 2 番目 |
| `CLAUDE_CODE_BEDROCK_OPUS_MODEL` | 利用者向け | Bedrock の inference profile または application profile の ID | 連鎖の次のキー、最後に `claude-opus-4-8` | `routing.tierModels.HIGH` | `src/config/models.ts:22`(5 箇所) | HIGH tier の連鎖の 2 番目 |
| `CLAUDE_CODE_BEDROCK_SONNET_MODEL` | 利用者向け | Bedrock の inference profile または application profile の ID | 連鎖の次のキー、最後に `claude-sonnet-5` | `routing.tierModels.MEDIUM` | `src/config/models.ts:22`(6 箇所) | MEDIUM tier の連鎖の 2 番目 |
| `CLAUDE_CODE_EFFORT_LEVEL` | 利用者向け | effort 段階の文字列 | 未設定 | — | `scripts/pre-tool-enforcer.mjs:286`(1 箇所) | Agent 呼び出しの基準 effort |
| `CLAUDE_CODE_USE_BEDROCK` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別せず、前後の空白を除く) | モデル ID の Bedrock 形式で判定 | `routing.forceInherit` | `src/config/models.ts:275`(6 箇所) | Bedrock セッションの判定 |
| `CLAUDE_CODE_USE_VERTEX` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別せず、前後の空白を除く) | モデル ID の `vertex_ai/` 接頭辞で判定 | `routing.forceInherit` | `src/config/models.ts:374`(6 箇所) | Vertex AI セッションの判定 |
| `CLAUDE_MODEL` | 利用者向け | モデル ID | 未設定 | `routing.forceInherit` | `src/config/models.ts:18`(12 箇所) | セッションモデル(1 番目のキー) |
| `OMC_ANTIGRAVITY_DEFAULT_MODEL` | 利用者向け | モデル ID | 既定設定の `Gemini 3.1 Pro (High)` | `externalModels.defaults.antigravityModel` | `src/config/loader.ts:416`(3 箇所) | Antigravity worker の既定モデル(旧名) |
| `OMC_CODEX_DEFAULT_MODEL` | 利用者向け | モデル ID | 既定設定の `gpt-5.3-codex` | `externalModels.defaults.codexModel` | `src/config/loader.ts:384`(3 箇所) | Codex worker の既定モデル(旧名) |
| `OMC_CURSOR_DEFAULT_MODEL` | 利用者向け | モデル ID | cursor-agent が自分で選ぶ | `externalModels.defaults.cursorModel` | `src/config/loader.ts:408`(3 箇所) | Cursor worker の既定モデル(旧名) |
| `OMC_DELEGATION_ROUTING_DEFAULT_PROVIDER` | 利用者向け | `claude\|codex\|gemini`(他は無視) | `claude` | `delegationRouting.defaultProvider` | `src/config/loader.ts:455`(2 箇所) | 委譲ルーティングの既定プロバイダー |
| `OMC_DELEGATION_ROUTING_ENABLED` | 利用者向け | `"true"`(他の値は偽) | 偽(opt-in) | `delegationRouting.enabled` | `src/config/loader.ts:448`(2 箇所) | 委譲ルーティングの有効化 |
| `OMC_ESCALATION_ENABLED` | 利用者向け | `"true"`(`1` を含む他の値は偽) | 真 | `routing.escalationEnabled` | `src/config/loader.ts:364`(3 箇所) | キーワードによる tier の引き上げ |
| `OMC_EXTERNAL_MODELS_DEFAULT_ANTIGRAVITY_MODEL` | 利用者向け | モデル ID | 組み込みの `Gemini 3.1 Pro (High)` | `externalModels.defaults.antigravityModel` | `src/config/loader.ts:413`(3 箇所) | Antigravity worker の既定モデル |
| `OMC_EXTERNAL_MODELS_DEFAULT_CODEX_MODEL` | 利用者向け | モデル ID | 組み込みの `gpt-5.3-codex` | `externalModels.defaults.codexModel` | `src/config/loader.ts:381`(3 箇所) | Codex worker の既定モデル |
| `OMC_EXTERNAL_MODELS_DEFAULT_CURSOR_MODEL` | 利用者向け | モデル ID | cursor-agent が選ぶ | `externalModels.defaults.cursorModel` | `src/config/loader.ts:405`(3 箇所) | Cursor worker の既定モデル |
| `OMC_EXTERNAL_MODELS_DEFAULT_GEMINI_MODEL` | 利用者向け | モデル ID | 組み込みの `gemini-3.1-pro-preview` | `externalModels.defaults.geminiModel` | `src/config/loader.ts:389`(3 箇所) | Gemini worker の既定モデル |
| `OMC_EXTERNAL_MODELS_DEFAULT_GROK_MODEL` | 利用者向け | モデル ID | Grok CLI が選ぶ | `externalModels.defaults.grokModel` | `src/config/loader.ts:397`(3 箇所) | Grok worker の既定モデル |
| `OMC_EXTERNAL_MODELS_DEFAULT_PROVIDER` | 利用者向け | `codex\|gemini\|antigravity`(`grok`、`cursor` などは無視) | 設定の既定値 | `externalModels.defaults.provider` | `src/config/loader.ts:374`(2 箇所) | 既定の外部プロバイダー |
| `OMC_EXTERNAL_MODELS_FALLBACK_POLICY` | 利用者向け | `provider_chain\|cross_provider\|claude_only` | `provider_chain` | `externalModels.fallbackPolicy.onModelFailure` | `src/config/loader.ts:425`(2 箇所) | 外部モデルが失敗したときの方針 |
| `OMC_GEMINI_DEFAULT_MODEL` | 利用者向け | モデル ID | 既定設定の `gemini-3.1-pro-preview` | `externalModels.defaults.geminiModel` | `src/config/loader.ts:392`(3 箇所) | Gemini worker の既定モデル(旧名) |
| `OMC_GROK_DEFAULT_MODEL` | 利用者向け | モデル ID | Grok CLI が自分で選ぶ | `externalModels.defaults.grokModel` | `src/config/loader.ts:400`(3 箇所) | Grok worker の既定モデル(旧名) |
| `OMC_LSP_TOOLS` | 利用者向け | `"true"`(`1` を含む他の値は偽) | 真(`features.lspTools`) | `features.lspTools` | `src/config/loader.ts:303`(2 箇所) | LSP ツールの有効化 |
| `OMC_MAX_BACKGROUND_TASKS` | 利用者向け | 整数 1..50(範囲外は無視) | 5 | `permissions.maxBackgroundTasks` | `src/config/loader.ts:311`(1 箇所) | 同時に動くバックグラウンドタスクの上限 |
| `OMC_MODEL_ALIAS_FABLE` | 利用者向け | モデル種別の文字列(小文字にする。空は無視) | 置き換えなし | `routing.modelAliases.fable` | `src/config/loader.ts:349`(2 箇所) | fable 別名の置き換え |
| `OMC_MODEL_ALIAS_HAIKU` | 利用者向け | モデル種別の文字列(小文字にする。空は無視) | 置き換えなし | `routing.modelAliases.haiku` | `src/config/loader.ts:349`(2 箇所) | haiku 別名の置き換え |
| `OMC_MODEL_ALIAS_OPUS` | 利用者向け | モデル種別の文字列(小文字にする。空は無視) | 置き換えなし | `routing.modelAliases.opus` | `src/config/loader.ts:349`(2 箇所) | opus 別名の置き換え |
| `OMC_MODEL_ALIAS_SONNET` | 利用者向け | モデル種別の文字列(小文字にする。空は無視) | 置き換えなし | `routing.modelAliases.sonnet` | `src/config/loader.ts:349`(2 箇所) | sonnet 別名の置き換え |
| `OMC_MODEL_HIGH` | 利用者向け | モデル ID | `claude-opus-4-8` | `routing.tierModels.HIGH` | `src/config/models.ts:22`(2 箇所) | HIGH tier のモデル |
| `OMC_MODEL_LOW` | 利用者向け | モデル ID | `claude-haiku-4-5` | `routing.tierModels.LOW` | `src/config/models.ts:22`(2 箇所) | LOW tier のモデル |
| `OMC_MODEL_MEDIUM` | 利用者向け | モデル ID | `claude-sonnet-5` | `routing.tierModels.MEDIUM` | `src/config/models.ts:22`(3 箇所) | MEDIUM tier のモデル、team worker の予備モデル |
| `OMC_PARALLEL_EXECUTION` | 利用者向け | `"true"` で有効、他の値は無効 | 真(設定の既定値) | `features.parallelExecution` | `src/config/loader.ts:296`(2 箇所) | エージェントの並列実行 |
| `OMC_PROVIDER_MODEL_PREFIXES` | 内部用 | モデル ID 接頭辞の CSV | 代替プロバイダーのモデル ID を受け付けない | プロバイダーのプロファイルの `modelIdPrefixes` | `src/config/models.ts:353`(2 箇所) | 代替プロバイダーのモデル ID の許可 |
| `OMC_ROUTING_DEFAULT_TIER` | 利用者向け | `LOW\|MEDIUM\|HIGH`(大文字小文字を区別しない) | `MEDIUM` | `routing.defaultTier` | `src/config/loader.ts:335`(3 箇所) | 既定の tier |
| `OMC_ROUTING_ENABLED` | 利用者向け | `"true"` | 真(設定の既定値) | `routing.enabled` | `src/config/loader.ts:321`(3 箇所) | モデルルーティングの有効化 |
| `OMC_ROUTING_FORCE_INHERIT` | 利用者向け | `"true"`/`"false"` | 偽(Bedrock、Vertex、Claude 以外の ID では自動で真) | `routing.forceInherit` | `src/config/loader.ts:328`(13 箇所) | model 引数を外して親のモデルを継承させる |
| `OMC_SUBAGENT_MODEL` | 利用者向け | モデル ID | 未設定 | — | `scripts/pre-tool-enforcer.mjs:174`(1 箇所) | すべての tier 別名に使うモデル |
| `OMC_TEAM_ROLE_OVERRIDES` | 利用者向け | JSON オブジェクト | 未設定 | `team.roleRouting` | `src/config/loader.ts:821`(1 箇所) | role ごとの team ルーティング |

**`ANTHROPIC_BASE_URL`** は API の base URL で、
未設定なら OMC は Anthropic API を使っているとみなす。
読み手は 14 箇所あり、主なものは `src/config/models.ts:434` である。
URL が `validateAnthropicBaseUrl` の SSRF 検査に通らないか、`anthropic.com` を含まないと、
OMC はそれを proxy または gateway とみなし、`routing.forceInherit` を自動で有効にする。
loopback の URL が検査に通るのは `OMC_ALLOW_LOOPBACK_PROXY_PORT` のポートだけである。
`anthropic.com` の判定は URL 全体に対する部分文字列の検査である。
HUD(`src/hud/usage-api.ts:1017`)はこの URL のホストを見て、
MiniMax、Kimi、Z.ai のどの使用量 API を呼ぶかを決める。
プロバイダーの launcher はプロバイダーセッションのためにこの変数を書き込む。

**`ANTHROPIC_DEFAULT_FABLE_MODEL`** はモデル ID で、未設定なら何もしない。
`src/config/models.ts:22` の `TIER_ENV_KEYS` に含まれないので、
`routing.tierModels` も継承モデルも変えない。
`scripts/pre-tool-enforcer.mjs:178` が fable 別名を解決するときに `OMC_SUBAGENT_MODEL`、
`CLAUDE_CODE_BEDROCK_FABLE_MODEL` の次に読む。
`src/features/delegation-enforcer.ts:40` では設定キャッシュのキーの一部になる。
Jev の delivery guard(`scripts/lib/jev-delivery-guard.mjs:523`)も fable の候補として読む。

**`ANTHROPIC_DEFAULT_HAIKU_MODEL`** は haiku tier の既定モデル ID で、
Bedrock や Vertex の ID も受け付ける。
LOW tier の連鎖の 3 番目のキーで、
`OMC_MODEL_LOW`、`CLAUDE_CODE_BEDROCK_HAIKU_MODEL` がどちらも空のときに使われ、
これも空なら組み込みの `claude-haiku-4-5` になる。
読み手は `src/config/models.ts:22` である。
設定ファイルの `routing.tierModels.LOW` は deep merge で後から適用されるので、
この変数より優先される。
`CLAUDE_MODEL` と `ANTHROPIC_MODEL` がともに未設定のときは継承モデルの解決(MEDIUM、HIGH、LOW の順)にも使われ、
Bedrock、Vertex、Claude 以外の ID の判定にも使われる。
`scripts/pre-tool-enforcer.mjs:176-188` は haiku 別名の解決に使う。

**`ANTHROPIC_DEFAULT_OPUS_MODEL`** は opus tier の既定モデル ID で、
Bedrock や Vertex の ID も受け付ける。
HIGH tier の連鎖の 3 番目のキーで、
`OMC_MODEL_HIGH`、`CLAUDE_CODE_BEDROCK_OPUS_MODEL` がどちらも空のときに使われ、
これも空なら組み込みの `claude-opus-4-8` になる。
読み手は `src/config/models.ts:22` で、
設定ファイルの `routing.tierModels.HIGH` がこの変数より優先される。
継承モデルの解決とプロバイダーの判定、
`scripts/pre-tool-enforcer.mjs:176-188` での opus 別名の解決にも使われる。

**`ANTHROPIC_DEFAULT_SONNET_MODEL`** は sonnet tier の既定モデル ID で、
Bedrock や Vertex の ID も受け付ける。
MEDIUM tier の連鎖の 3 番目のキーで、
`OMC_MODEL_MEDIUM`、`CLAUDE_CODE_BEDROCK_SONNET_MODEL` がどちらも空のときに使われ、
これも空なら組み込みの `claude-sonnet-5` になる。
読み手は `src/config/models.ts:22` で、
設定ファイルの `routing.tierModels.MEDIUM` がこの変数より優先される。
継承モデルの解決とプロバイダーの判定、
`scripts/pre-tool-enforcer.mjs:176-188` での sonnet 別名の解決にも使われる。

**`ANTHROPIC_MODEL`** はセッションのモデル ID で、未設定なら何もしない。
セッションモデルを表す 2 つのキーの 2 番目で、`CLAUDE_MODEL` の次に読まれ、
役割は `CLAUDE_MODEL` と同じである(`src/config/models.ts:18`、12 箇所)。
Bedrock、`vertex_ai/`、Claude 以外の ID なら `routing.forceInherit` を自動で有効にする。
プロバイダーの launcher(`scripts/provider/lib/env.cjs:45`)はプロバイダーセッションのためにこの変数を書き込む。

**`CLAUDE_CODE_BEDROCK_FABLE_MODEL`** はモデル ID で、未設定なら何もしない。
`TIER_ENV_KEYS` に含まれないので、`routing.tierModels` も継承モデルも変えない。
`scripts/pre-tool-enforcer.mjs:178` が fable 別名を解決するときに `OMC_SUBAGENT_MODEL` の次、
`ANTHROPIC_DEFAULT_FABLE_MODEL` の前に読む。
`src/features/delegation-enforcer.ts:40` では設定キャッシュのキーの一部になる。
Jev の delivery guard(`scripts/lib/jev-delivery-guard.mjs:523`)も fable の候補として読む。

**`CLAUDE_CODE_BEDROCK_HAIKU_MODEL`** は haiku tier の Bedrock モデル ID(inference profile または application profile の ID)である。
LOW tier の連鎖の 2 番目のキーで、
`OMC_MODEL_LOW` の次、`ANTHROPIC_DEFAULT_HAIKU_MODEL` の前に読まれる。
すべて空なら組み込みの `claude-haiku-4-5` になる。
読み手は `src/config/models.ts:22` で、
設定ファイルの `routing.tierModels.LOW` がこの変数より優先される。
`scripts/pre-tool-enforcer.mjs:177-187` も haiku 別名の解決に使う。

**`CLAUDE_CODE_BEDROCK_OPUS_MODEL`** は opus tier の Bedrock モデル ID である。
HIGH tier の連鎖の 2 番目のキーで、
`OMC_MODEL_HIGH` の次、`ANTHROPIC_DEFAULT_OPUS_MODEL` の前に読まれる。
すべて空なら組み込みの `claude-opus-4-8` になる。
読み手は `src/config/models.ts:22` で、
設定ファイルの `routing.tierModels.HIGH` がこの変数より優先される。
`scripts/pre-tool-enforcer.mjs:177-187` も opus 別名の解決に使う。

**`CLAUDE_CODE_BEDROCK_SONNET_MODEL`** は sonnet tier の Bedrock モデル ID である。
MEDIUM tier の連鎖の 2 番目のキーで、
`OMC_MODEL_MEDIUM` の次、`ANTHROPIC_DEFAULT_SONNET_MODEL` の前に読まれる。
すべて空なら組み込みの `claude-sonnet-5` になる。
読み手は `src/config/models.ts:22` で、
設定ファイルの `routing.tierModels.MEDIUM` がこの変数より優先される。
`scripts/pre-tool-enforcer.mjs:177-187` も sonnet 別名の解決に使う。

**`CLAUDE_CODE_EFFORT_LEVEL`** はセッションの effort 段階を表す文字列で、未設定なら何もしない。
`scripts/pre-tool-enforcer.mjs:286` は、Agent 呼び出しにもエージェント定義にも effort がないとき、
この値を基準の effort として使う。
Claude の team worker へ写す変数の許可リストにも含まれている。

**`CLAUDE_CODE_USE_BEDROCK`** はセッションが AWS Bedrock であることを示す。
`"1"` または `"true"` を受け付け、大文字小文字を区別せず、前後の空白を除いて比べる。
未設定なら、`CLAUDE_MODEL`、
`ANTHROPIC_MODEL`(または tier の変数)が Bedrock の ID 形式かどうかで判定する。
読み手は `src/config/models.ts:275` を含む 6 箇所である。
有効なら `isBedrock()` と `shouldAutoForceInherit()` が真を返し、
OMC はエージェントに `sonnet`、`opus`、`haiku` という素の名前を渡さなくなる。
`src/config/loader.ts:875` が `routing.forceInherit` を `true` にする。
設定ファイルで `routing.forceInherit: false` と明示していてもこれは止まらず、
止めるには `OMC_ROUTING_FORCE_INHERIT` を設定する。

**`CLAUDE_CODE_USE_VERTEX`** はセッションが Google Vertex AI であることを示す。
形式は `CLAUDE_CODE_USE_BEDROCK` と同じである。
未設定なら、`CLAUDE_MODEL`、`ANTHROPIC_MODEL`(または tier の変数)の `vertex_ai/` 接頭辞で判定する。
読み手は `src/config/models.ts:374` を含む 6 箇所である。
有効なら `isVertexAI()` と `shouldAutoForceInherit()` が真を返し、
`src/config/loader.ts:875` が `routing.forceInherit` を `true` にする。
設定ファイルの `routing.forceInherit: false` では止まらず、
止めるには `OMC_ROUTING_FORCE_INHERIT` を設定する。

**`CLAUDE_MODEL`** はセッションのモデル ID で、
セッションモデルを表す 2 つのキー(`CLAUDE_MODEL`、`ANTHROPIC_MODEL` の順)の 1 番目である。
読み手は `src/config/models.ts:18` を含む 12 箇所である。
設定されていると、それが継承モデルになり、
プロバイダーの判定にはこの値だけが使われる(tier の変数は見ない)。
値が Bedrock の ID(`us.`、`eu.`、`ap.`、`apac.`、`global.anthropic.` で始まるもの、ARN)、
`vertex_ai/` の ID、Claude 以外の ID なら `shouldAutoForceInherit()` が真になり、
loader が `routing.forceInherit` を `true` にする。

**`OMC_ANTIGRAVITY_DEFAULT_MODEL`** は Antigravity(agy)の team worker の既定モデルを指定する旧名である。
読み手は `src/config/loader.ts:416` で、
`OMC_EXTERNAL_MODELS_DEFAULT_ANTIGRAVITY_MODEL` が未設定のときだけ使われ、
使われた場合は設定ファイルの `externalModels.defaults.antigravityModel` より優先される。
何も設定しなければ既定設定の `Gemini 3.1 Pro (High)` になる。

**`OMC_CODEX_DEFAULT_MODEL`** は Codex CLI の team worker の既定モデルを指定する旧名である。
読み手は `src/config/loader.ts:384` で、
`OMC_EXTERNAL_MODELS_DEFAULT_CODEX_MODEL` が未設定のときだけ使われ、
使われた場合は設定ファイルの `externalModels.defaults.codexModel` より優先される。
何も設定しなければ既定設定の `gpt-5.3-codex` になる。

**`OMC_CURSOR_DEFAULT_MODEL`** は Cursor(cursor-agent)の team worker の既定モデルを指定する旧名である。
読み手は `src/config/loader.ts:408` で、
`OMC_EXTERNAL_MODELS_DEFAULT_CURSOR_MODEL` が未設定のときだけ `externalModels.defaults.cursorModel` に写る。
何も設定しなければ cursor-agent が自分でモデルを選ぶ。

**`OMC_DELEGATION_ROUTING_DEFAULT_PROVIDER`** は委譲ルーティングの既定プロバイダーで、
`claude`、`codex`、`gemini` のいずれかを受け付け、他の値は無視する。
未設定なら `claude` である。
読み手は `src/config/loader.ts:455` で、`delegationRouting.defaultProvider` を上書きし、
設定ファイルより優先される。
loader は Codex と Gemini へのルーティングが非推奨であると警告し、Claude の Task 経路に戻す。

**`OMC_DELEGATION_ROUTING_ENABLED`** は `delegationRouting.enabled` を上書きする。
`"true"` だけが真で、他の値を設定すると偽になる。
未設定なら偽(opt-in)である。
読み手は `src/config/loader.ts:448` で、利用者と project の設定ファイルより優先される。

**`OMC_ESCALATION_ENABLED`** はエスカレーション用のキーワードによるモデル tier の引き上げを切り替え、
`routing.escalationEnabled` を上書きする。
`"true"` だけが真で、`1` を含む他の値は偽になる。
未設定なら真である。
読み手は `src/config/loader.ts:364` で、設定ファイルより優先される。

**`OMC_EXTERNAL_MODELS_DEFAULT_ANTIGRAVITY_MODEL`** は Antigravity の team worker の既定モデルである。
読み手は `src/config/loader.ts:413` で、
値は `config.externalModels.defaults.antigravityModel` に写り、team worker のモデル解決に使われる。
設定ファイルと旧名 `OMC_ANTIGRAVITY_DEFAULT_MODEL` の両方より優先される。
未設定なら組み込みの `Gemini 3.1 Pro (High)` である。

**`OMC_EXTERNAL_MODELS_DEFAULT_CODEX_MODEL`** は Codex の team worker の既定モデルである。
読み手は `src/config/loader.ts:381` で、値は `externalModels.defaults.codexModel` に写る。
設定ファイルと旧名 `OMC_CODEX_DEFAULT_MODEL` の両方より優先される。
未設定なら組み込みの `gpt-5.3-codex` である。

**`OMC_EXTERNAL_MODELS_DEFAULT_CURSOR_MODEL`** は Cursor の team worker の既定モデルである。
読み手は `src/config/loader.ts:405` で、値は `externalModels.defaults.cursorModel` に写る。
設定ファイルと旧名 `OMC_CURSOR_DEFAULT_MODEL` の両方より優先される。
未設定なら cursor-agent がモデルを選ぶ。

**`OMC_EXTERNAL_MODELS_DEFAULT_GEMINI_MODEL`** は Gemini の team worker の既定モデルである。
読み手は `src/config/loader.ts:389` で、値は `externalModels.defaults.geminiModel` に写る。
設定ファイルと旧名 `OMC_GEMINI_DEFAULT_MODEL` の両方より優先される。
未設定なら組み込みの `gemini-3.1-pro-preview` である。

**`OMC_EXTERNAL_MODELS_DEFAULT_GROK_MODEL`** は Grok の team worker の既定モデルである。
読み手は `src/config/loader.ts:397` で、値は `externalModels.defaults.grokModel` に写る。
設定ファイルと旧名 `OMC_GROK_DEFAULT_MODEL` の両方より優先される。
未設定なら Grok CLI がモデルを選ぶ。

**`OMC_EXTERNAL_MODELS_DEFAULT_PROVIDER`** は既定の外部プロバイダーで、
`externalModels.defaults.provider` を上書きする。
受け付けるのは `codex`、`gemini`、`antigravity` だけで、
`grok`、`cursor` を含む他の値は何も言わずに捨てられる。
未設定なら設定の既定値のままである。
読み手は `src/config/loader.ts:374` である。

**`OMC_EXTERNAL_MODELS_FALLBACK_POLICY`** は外部モデルが失敗したときの方針で、
`externalModels.fallbackPolicy.onModelFailure` を上書きする。
値は `provider_chain`、`cross_provider`、`claude_only` のいずれかで、他の値は無視する。
未設定なら `provider_chain` である。
読み手は `src/config/loader.ts:425` である。

**`OMC_GEMINI_DEFAULT_MODEL`** は Gemini CLI の team worker の既定モデルを指定する旧名である。
読み手は `src/config/loader.ts:392` で、
`OMC_EXTERNAL_MODELS_DEFAULT_GEMINI_MODEL` が未設定のときだけ `externalModels.defaults.geminiModel` に写る。
何も設定しなければ既定設定の `gemini-3.1-pro-preview` になる。

**`OMC_GROK_DEFAULT_MODEL`** は Grok Build CLI の team worker の既定モデルを指定する旧名である。
読み手は `src/config/loader.ts:400` で、
`OMC_EXTERNAL_MODELS_DEFAULT_GROK_MODEL` が未設定のときだけ `externalModels.defaults.grokModel` に写る。
何も設定しなければ Grok CLI が自分でモデルを選ぶ。

**`OMC_LSP_TOOLS`** は `features.lspTools` を上書きする。
`"true"` だけが真で、`1` を含む他の値は偽になる。
未設定なら `features.lspTools` の既定値の真である。
読み手は `src/config/loader.ts:303` で、設定ファイルより優先される。

**`OMC_MAX_BACKGROUND_TASKS`** は同時に動くバックグラウンドタスクの上限で、
`permissions.maxBackgroundTasks` を上書きする。
1 から 50 の整数だけを受け付け、それ以外は無視する。
未設定なら 5 である。
読み手は `src/config/loader.ts:311` で、設定ファイルより優先される。

**`OMC_MODEL_ALIAS_FABLE`** は fable tier の別名を別のモデルに置き換え、
`routing.modelAliases.fable` を上書きする。
値はモデル種別の文字列で小文字にしてから使い、空文字列は無視する。
未設定なら置き換えない。
読み手は `src/config/loader.ts:349` で、`enforceModel` がこの別名を解決するすべての箇所に効く。
設定ファイルより優先される。

**`OMC_MODEL_ALIAS_HAIKU`** は haiku tier の別名を別のモデルに置き換え、
`routing.modelAliases.haiku` を上書きする。
形式、未設定時、読み手、優先順位は `OMC_MODEL_ALIAS_FABLE` と同じである。

**`OMC_MODEL_ALIAS_OPUS`** は opus tier の別名を別のモデルに置き換え、
`routing.modelAliases.opus` を上書きする。
形式、未設定時、読み手、優先順位は `OMC_MODEL_ALIAS_FABLE` と同じである。

**`OMC_MODEL_ALIAS_SONNET`** は sonnet tier の別名を別のモデルに置き換え、
`routing.modelAliases.sonnet` を上書きする。
形式、未設定時、読み手、優先順位は `OMC_MODEL_ALIAS_FABLE` と同じである。

**`OMC_MODEL_HIGH`** は HIGH(opus 相当)tier のモデル ID で、未設定なら `claude-opus-4-8` である。
読み手は `src/config/models.ts:22` で、
`CLAUDE_CODE_BEDROCK_OPUS_MODEL`、`ANTHROPIC_DEFAULT_OPUS_MODEL` より先に調べられる。
この変数は `routing.tierModels.HIGH` の既定値を与えるだけで、
設定ファイルの `routing.tierModels.HIGH` があればそちらが優先される。
`src/config/models.ts:92` のコメントはこの変数が最優先だと書いているが、loader の動作とは合わない。
PreToolUse の enforcer はこの変数を読まない。

**`OMC_MODEL_LOW`** は LOW(haiku 相当)tier のモデル ID で、未設定なら `claude-haiku-4-5` である。
読み手は `src/config/models.ts:22` で、
`CLAUDE_CODE_BEDROCK_HAIKU_MODEL`、`ANTHROPIC_DEFAULT_HAIKU_MODEL` より先に調べられる。
設定ファイルの `routing.tierModels.LOW` があればそちらが優先される。
PreToolUse の enforcer はこの変数を読まない。

**`OMC_MODEL_MEDIUM`** は MEDIUM(sonnet 相当)tier のモデル ID で、
未設定なら `claude-sonnet-5` である。
読み手は `src/config/models.ts:22` を含む 3 箇所で、
`CLAUDE_CODE_BEDROCK_SONNET_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL` より先に調べられる。
team worker のモデルの予備値にもなる。
設定ファイルの `routing.tierModels.MEDIUM` があればそちらが優先される。

**`OMC_PARALLEL_EXECUTION`** はエージェントの並列実行の機能フラグ `features.parallelExecution` を上書きする。
設定されていれば、ちょうど `"true"` のときだけ有効で、他の値はすべて無効になる。
未設定なら設定の既定値の真である。
読み手は `src/config/loader.ts:296` で、設定ファイルより優先される。

**`OMC_ROUTING_DEFAULT_TIER`** は既定のモデルルーティング tier で、
`routing.defaultTier` を上書きする。
`LOW`、`MEDIUM`、`HIGH` を大文字小文字を区別せずに受け付け、他の値は無視する。
未設定なら `MEDIUM` である。
読み手は `src/config/loader.ts:335` で、設定ファイルより優先される。

**`OMC_ROUTING_ENABLED`** はモデルルーティングの有効・無効を決め、`routing.enabled` を上書きする。
設定されていれば、ちょうど `"true"` のときだけ有効になる。
未設定なら設定の既定値の真である。
読み手は `src/config/loader.ts:321` で、設定ファイルより優先される。

**`OMC_ROUTING_FORCE_INHERIT`** は `routing.forceInherit` を上書きする。
`"true"` にすると Task と Agent の呼び出しから model 引数を外し、
エージェントに親のモデルを継承させる。
未設定なら偽だが、Bedrock、Vertex、Claude 以外のモデル ID、
Anthropic 以外の base URL では自動で真になる。
読み手は `src/config/loader.ts:328` を含む 13 箇所である。
この変数を設定すると(値に関係なく)自動判定は行われないので、自動判定を止める手段はこれしかない。

**`OMC_SUBAGENT_MODEL`** は PreToolUse の enforcer がすべての tier 別名に使うモデル ID で、
未設定なら何もしない。
読み手は `scripts/pre-tool-enforcer.mjs:174` で、tier ごとの `CLAUDE_CODE_BEDROCK_<TIER>_MODEL`、
`ANTHROPIC_DEFAULT_<TIER>_MODEL` より先に調べられる。
対応する設定キーはない。

**`OMC_TEAM_ROLE_OVERRIDES`** は team の role ごとのルーティング割り当てを JSON オブジェクトで与える。
読み手は `src/config/loader.ts:821` で、
値は設定ファイルの `team.roleRouting` に role 単位で重ねられる。
この変数にない role は設定ファイルの値を保つ。
JSON が不正なら警告を出して無視する。
未設定なら何もしない。

内部用の変数は **`OMC_PROVIDER_MODEL_PREFIXES`** の 1 つである。
プロバイダーの launcher(`scripts/provider/lib/settings.cjs:147`)がプロバイダーのプロファイルの `modelIdPrefixes` から書き込む。
形式はモデル ID 接頭辞の CSV で、`[1m]` のような文脈長の接尾辞を付けてもよい。
プロセスが Bedrock と Vertex 以外の Claude でないプロバイダーと通信しているとき、
サブエージェントのモデル検査(`src/config/models.ts:353`)はこの接頭辞で始まる ID を受け付ける。
未設定なら代替プロバイダーのモデル ID は受け付けない。
launcher が profile に合わせて書き込む値なので、利用者が直接設定するものではない。

---

### フックと停止スイッチ(52)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDE_CODE_GIT_BASH_PATH` | 利用者向け | Git Bash の `bash.exe` のパス | 未設定(Windows だけ。Program Files を探す) | — | `scripts/lib/shell-checks.mjs:803`(1 箇所) | Windows での bash の候補 |
| `CLAUDE_CODE_NON_INTERACTIVE` | 利用者向け | ちょうど `"true"` | 未設定 | — | `src/hooks/non-interactive-env/detector.ts:6`(1 箇所) | 非対話セッションの判定 |
| `CLAUDE_CODE_RUN` | 利用者向け | ちょうど `"true"` | 未設定 | — | `src/hooks/non-interactive-env/detector.ts:6`(1 箇所) | 非対話セッションの判定 |
| `CLAUDE_ENV_FILE` | 利用者向け | パス | 未設定 | — | `src/hooks/setup/index.ts:118`(2 箇所) | セッション用の export を書くファイル |
| `COMMENT_CHECKER_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/comment-checker/index.ts:23`(1 箇所) | comment-checker フックのデバッグログ |
| `CONTEXT_LIMIT_RECOVERY_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/recovery/constants.ts:27`(1 箇所) | recovery フックのデバッグログ |
| `DEBUG_THINKING_VALIDATOR` | デバッグ・テスト用 | 空でない任意の値 | 無効 | — | `src/hooks/thinking-block-validator/index.ts:190`(1 箇所) | thinking-block-validator のコンソール出力 |
| `DISABLE_OMC` | 利用者向け | `"1"`/`"true"` | OMC は動作する | — | `src/hooks/bridge.ts:3135`(19 ファイル 36 箇所) | OMC 全体の停止スイッチ |
| `EMPTY_MESSAGE_SANITIZER_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/empty-message-sanitizer/index.ts:37`(1 箇所) | empty-message-sanitizer のデバッグログ |
| `GITHUB_ACTIONS` | 利用者向け | ちょうど `"true"` | 未設定 | — | `src/hooks/non-interactive-env/detector.ts:10`(1 箇所) | 非対話セッションの判定 |
| `OMC_AGENT_OUTPUT_ANALYSIS_LIMIT` | 利用者向け | 正の整数(文字数。数字のみ、先頭の 0 は不可) | 12000 | — | `scripts/post-tool-verifier.mjs:90`(1 箇所) | 検査前にエージェント出力を切る長さ |
| `OMC_AGENT_OUTPUT_SUMMARY_LIMIT` | 利用者向け | 正の整数(文字数。数字のみ、先頭の 0 は不可) | 360 | — | `scripts/post-tool-verifier.mjs:94`(1 箇所) | エージェント結果の 1 行要約の長さ |
| `OMC_AGENT_PREFLIGHT_CONTEXT_THRESHOLD` | 利用者向け | 整数(百分率 1..100) | 72 | — | `scripts/lib/pre-tool-enforcer-preflight.mjs:7`(1 箇所) | 文脈使用率によるタスク起動の拒否 |
| `OMC_AGENT_TYPE_DENY` | 利用者向け | `subagent_type` の CSV(`=name` は大文字小文字を区別) | 何も拒否しない | — | `scripts/pre-tool-enforcer.mjs:506`(1 箇所) | 拒否する subagent 種別 |
| `OMC_AGENT_TYPE_DENY_MODE` | 利用者向け | `off\|shadow\|deny`(大文字小文字を区別しない) | `off` | — | `scripts/pre-tool-enforcer.mjs:513`(1 箇所) | subagent 種別の拒否の動作モード |
| `OMC_BUDGET_ENFORCE` | 利用者向け | `off\|shadow\|active` | `shadow` | — | `scripts/budget-guard.mjs:144`(1 箇所) | Stop の予算ガードの動作モード |
| `OMC_CONTEXT_GUARD_THRESHOLD` | 利用者向け | 整数(百分率 1..94) | 75 | — | `scripts/context-guard-stop.mjs:42`(1 箇所) | Stop を止め始める文脈使用率 |
| `OMC_CONTEXT_TEXT_SANITIZE` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | フックのメッセージに写す文章を変えない | — | `scripts/lib/context-text-loader.mjs:6`(1 箇所) | フックが写す文章の不可視文字の除去 |
| `OMC_DEBUG_HOOKS` | デバッグ・テスト用 | ちょうど `"1"`(`OMC_DEBUG=1`/`true` も可) | 無効 | — | `scripts/run.cjs:109`(1 箇所) | UserPromptSubmit のフックタイムアウト通知 |
| `OMC_GIT_GUARDRAILS` | 利用者向け | `"1"` で強制有効、`"0"` で強制無効 | 無人モードの実行中だけ有効 | — | `scripts/git-guardrails.mjs:547`(3 箇所) | 破壊的な git 操作を止める PreToolUse ガード |
| `OMC_HOOK_BACKGROUND_CHILD` | 内部用 | ちょうど `"1"` | 前面のフックプロセス | — | `scripts/session-start.mjs:272`(4 箇所) | フックが起動したバックグラウンド子プロセスの印 |
| `OMC_HOOK_CUTOVER` | 利用者向け | 真偽値相当(`0`/`false`/`off`/`disabled` で無効) | 有効 | — | `src/hooks/registry/cutover.ts:91`(1 箇所) | `OMC_HOOK_DISPATCHER` の別名 |
| `OMC_HOOK_DISPATCHER` | 利用者向け | 真偽値相当(`0`/`false`/`off`/`disabled` で無効、他は有効) | 有効 | — | `src/hooks/registry/cutover.ts:91`(1 箇所) | フック dispatcher への切り替えの全体ロールバック |
| `OMC_HOOK_DISPATCHER_ROLLBACK` | 利用者向け | フックイベント名の CSV(大文字小文字を区別しない)または `*` | イベント単位のロールバックなし | — | `src/hooks/registry/cutover.ts:104`(1 箇所) | `OMC_HOOK_ROLLBACK` の別名 |
| `OMC_HOOK_ROLLBACK` | 利用者向け | フックイベント名の CSV(大文字小文字を区別しない)または `*` | イベント単位のロールバックなし | — | `src/hooks/registry/cutover.ts:104`(1 箇所) | イベント単位で旧経路に戻す |
| `OMC_HOOK_SHADOW` | デバッグ・テスト用 | `1`/`true`/`on`/`observe`(大文字小文字を区別しない) | 無効 | — | `src/hooks/registry/shadow.ts:45`(1 箇所) | フック registry の shadow 実行 |
| `OMC_HOOK_TIMING` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `scripts/run.cjs:1104`(1 箇所) | フックごとの所要時間の記録 |
| `OMC_PERSISTENT_MODE_TIMEOUT_MS` | 利用者向け | 整数(ミリ秒。数字のみ、0 より大) | 18000 | — | `scripts/persistent-mode.mjs:142`(2 箇所) | persistent-mode Stop フックの安全タイムアウト |
| `OMC_PLANNER_WRITE_GUARD` | 利用者向け | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:3168`(1 箇所) | 計画ファイル以外への書き込みの拒否 |
| `OMC_PLANNER_WRITE_GUARD_TYPES` | 利用者向け | `agent_type` の CSV | `oh-my-claudecode:planner` | — | `scripts/pre-tool-enforcer.mjs:3065`(1 箇所) | 書き込みガードの対象エージェント |
| `OMC_PRECOMPACT_PUBLISHER_IMPORT` | デバッグ・テスト用 | `file:` URL | 事前読み込みなし | — | `src/hooks/pre-compact/restore.ts:220`(3 箇所) | pre-compact publisher への `--import` |
| `OMC_PREEMPTIVE_COMPACTION_COOLDOWN_MS` | 利用者向け | 正の整数(ミリ秒) | 60000 | — | `scripts/post-tool-verifier.mjs:109`(1 箇所) | 先回り compaction 警告の間隔 |
| `OMC_PREEMPTIVE_COMPACTION_CRITICAL_PERCENT` | 利用者向け | 整数(百分率) | 90 | — | `scripts/post-tool-verifier.mjs:102`(1 箇所) | 重大な先回り compaction 警告の閾値 |
| `OMC_PREEMPTIVE_COMPACTION_WARNING_PERCENT` | 利用者向け | 整数(百分率) | 70 | — | `scripts/post-tool-verifier.mjs:98`(1 箇所) | 先回り compaction 警告の閾値 |
| `OMC_PRE_TOOL_ADVISORY_COOLDOWN_MS` | 利用者向け | 整数(ミリ秒。数字のみ) | 300000 | — | `scripts/pre-tool-enforcer.mjs:1673`(1 箇所) | 同じ PreToolUse 助言の再表示間隔 |
| `OMC_PRE_TOOL_ADVISORY_NOW_MS` | デバッグ・テスト用 | 整数(epoch ミリ秒) | `Date.now()` | — | `scripts/pre-tool-enforcer.mjs:1680`(1 箇所) | 助言の間引きに使う時計の差し替え |
| `OMC_QUIET` | 利用者向け | 0 以上の整数 | 0 | — | `scripts/post-tool-verifier.mjs:118`(3 箇所) | フックの助言出力を減らす |
| `OMC_READ_BUDGET` | 利用者向け | `"off"` | ゲートは有効 | `context.readBudget.enabled` | `scripts/lib/read-budget-preflight.mjs:363`(1 箇所) | Read の大きさゲートの無効化 |
| `OMC_READ_BUDGET_MAX_BYTES` | 利用者向け | 正の整数 | 設定値、なければ 45000 | `context.readBudget.maxBytes` | `scripts/lib/read-budget-preflight.mjs:106`(1 箇所) | Read ゲートのバイト数の閾値 |
| `OMC_READ_BUDGET_MAX_LINES` | 利用者向け | 正の整数 | 設定値、なければ 1500 | `context.readBudget.maxLines` | `scripts/lib/read-budget-preflight.mjs:99`(1 箇所) | Read ゲートの行数の閾値 |
| `OMC_SESSIONEND_CLEANUP_BUDGET_MS` | 利用者向け | 整数(ミリ秒 0..10000) | 2000 | — | `src/hooks/session-end/index.ts:76`(1 箇所) | 前面の session-end 後片付けの時間 |
| `OMC_SESSION_END_TEST_FOREGROUND_TIMEOUT_MS` | デバッグ・テスト用 | 正の整数(ミリ秒) | フック manifest のタイムアウトから計算 | — | `scripts/run.cjs:1142`(1 箇所) | 前面 session-end の時間の差し替え(テスト時のみ) |
| `OMC_SESSION_END_TEST_PRODUCER_GRACE_MS` | デバッグ・テスト用 | 数字(ミリ秒) | 30000 | — | `src/hooks/session-end/cleanup-manifest.ts:63`(2 箇所) | producer の猶予時間の短縮(テスト時のみ) |
| `OMC_SESSION_START_CONTEXT_BUDGET` | 利用者向け | 正の整数(文字数) | 6000 | — | `src/hooks/bridge.ts:204`(3 箇所) | SessionStart の文脈の文字数上限 |
| `OMC_SHELL_CHECKS` | 利用者向け | `"1"` | 無効 | — | `scripts/lib/shell-checks.mjs:66`(4 箇所) | シェルとパスの事前検査の有効化 |
| `OMC_SHELL_CHECKS_LENGTH_LIMIT` | 利用者向け | 整数 1000..100000 | 7700 | — | `scripts/lib/shell-checks.mjs:56`(1 箇所) | コマンド長の検査の閾値 |
| `OMC_SHELL_SYNTAX_TIMEOUT_MS` | 利用者向け | 整数(ミリ秒 100..3000) | 1000 | — | `scripts/lib/shell-checks.mjs:50`(1 箇所) | `bash -n` の時間制限 |
| `OMC_SKIP_HOOKS` | 利用者向け | フック名の CSV | 未設定 | — | `src/hooks/bridge.ts:3112`(19 箇所) | 指定したフックを飛ばす |
| `PLUGIN_ROOT` | 利用者向け | パス | 未設定 | — | `scripts/pre-tool-enforcer.mjs:2791`(2 箇所) | Codex からの PreToolUse 呼び出しの判定 |
| `PREEMPTIVE_COMPACTION_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/preemptive-compaction/index.ts:37`(1 箇所) | preemptive-compaction のデバッグログ |
| `RECOVERY_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/recovery/constants.ts:26`(1 箇所) | recovery フックのデバッグログ |
| `SESSION_RECOVERY_DEBUG` | デバッグ・テスト用 | ちょうど `"1"` | 無効 | — | `src/hooks/recovery/constants.ts:28`(1 箇所) | recovery フックのデバッグログ |

**`CLAUDE_CODE_GIT_BASH_PATH`** は Git Bash のパスである。
Windows でだけ意味を持ち、未設定なら Program Files の下を探す。
`scripts/lib/shell-checks.mjs:803` は、このパスの隣にある `bash.exe` をシェル検査の候補に加える。

**`CLAUDE_CODE_NON_INTERACTIVE`** がちょうど `"true"` のとき、
non-interactive-env の検出器(`src/hooks/non-interactive-env/detector.ts:6`)はセッションを非対話とみなす。
効果は `CLAUDE_CODE_RUN=true` と同じである。
未設定なら何もしない。

**`CLAUDE_CODE_RUN`** がちょうど `"true"` のとき、
non-interactive-env の検出器(`src/hooks/non-interactive-env/detector.ts:6`)はセッションを非対話とみなす。
効果は `CLAUDE_CODE_NON_INTERACTIVE=true` と同じである。
未設定なら何もしない。

**`CLAUDE_ENV_FILE`** は、
Claude Code がセッション用の環境変数の export を書くために用意するファイルのパスである。
setup フック(`src/hooks/setup/index.ts:118`)はこのファイルに `export OMC_INITIALIZED=true` を追記する。
未設定なら追記しない。

**`DISABLE_OMC`** は OMC 全体の停止スイッチで、`"1"` または `"true"` を受け付ける。
未設定なら OMC は動作する。
主な読み手は `src/hooks/bridge.ts:3135` で、19 ファイルの 36 箇所が調べる。
有効なら OMC のフックスクリプトは何もせずに終わり、`omc doctor` は OMC が無効だと報告する。
ただし PreToolUse の `scripts/pre-tool-enforcer.mjs:3210` と `templates/hooks/keyword-detector.mjs:1810` は `"1"` しか受け付けないので、
`DISABLE_OMC=true` では PreToolUse の enforcer が動き続ける。
tmux セッションへ転送され、プロバイダー advisor は自分の子プロセスに `1` を設定する。

**`GITHUB_ACTIONS`** は GitHub Actions が設定する変数である。
ちょうど `"true"` のとき、
non-interactive-env の検出器(`src/hooks/non-interactive-env/detector.ts:10`)はセッションを非対話とみなす。

**`OMC_AGENT_OUTPUT_ANALYSIS_LIMIT`** は、
PostToolUse の verifier(`scripts/post-tool-verifier.mjs:90`)が Task、TaskCreate、TaskUpdate、
TaskOutput の結果を検査する前に切り詰める長さ(文字数)である。
値は先頭が 0 でない数字だけの正の整数で、未設定なら 12000 である。
これより長い結果は切り詰められ、切り詰めの印が付く。

**`OMC_AGENT_OUTPUT_SUMMARY_LIMIT`** は、
PostToolUse の verifier(`scripts/post-tool-verifier.mjs:94`)がメッセージに書くエージェント結果の 1 行要約の最大長(文字数)である。
要約は空でない先頭 6 行から作り、この長さで切る。
値は先頭が 0 でない数字だけの正の整数で、未設定なら 360 である。

**`OMC_AGENT_PREFLIGHT_CONTEXT_THRESHOLD`** は、
PreToolUse が Task、TaskCreate、TaskUpdate を止める文脈使用率(1 から 100 の百分率)である。
transcript から見積もった使用率がこの値以上なら、呼び出しを止めてモデルに compact を指示する。
未設定または不正な値なら 72 を使う。
読み手は `scripts/lib/pre-tool-enforcer-preflight.mjs:7` である。

**`OMC_AGENT_TYPE_DENY`** は拒否する `subagent_type` の CSV である。
`=name` の形で書いた項目は大文字小文字を区別して比べる。
`subagent_type` のない呼び出しは `general-purpose` として扱う。
一覧に当たる Agent と Task の呼び出しは、deny モードでは拒否され、
shadow モードでは would-deny として記録される。
未設定なら何も拒否しない。
読み手は `scripts/pre-tool-enforcer.mjs:506` で、モードは `OMC_AGENT_TYPE_DENY_MODE` で決まる。

**`OMC_AGENT_TYPE_DENY_MODE`** は `OMC_AGENT_TYPE_DENY` の扱いを決める。
`off` なら無視し、`shadow` なら `agent-type.jsonl` に記録するだけで、
`deny` なら `[AGENT TYPE]` の拒否を返す。
大文字小文字は区別しない。
それ以外の空でない値は、stderr に警告を出して `shadow` として扱う。
未設定なら `off` である。
読み手は `scripts/pre-tool-enforcer.mjs:513` である。

**`OMC_BUDGET_ENFORCE`** は Stop の予算ガード(`scripts/budget-guard.mjs:144`)の動作モードで、
`off`、`shadow`、`active` のいずれかである。
未設定なら `shadow` である。
`off` ならすぐ終了し、`shadow` なら判定を記録するだけで、
`active` なら `OMC_RUN_BUDGET_TOKENS` の 90% で警告し、100% で Stop を止める。
`OMC_RUN_BUDGET_TOKENS` が正の数でなければ効果はない。

**`OMC_CONTEXT_GUARD_THRESHOLD`** は、
context-guard の Stop フック(`scripts/context-guard-stop.mjs:42`)が Stop を止め始める文脈使用率(1 から 94 の百分率)である。
範囲外や数値でない値なら 75 を使い、未設定でも 75 である。
95% は止めるのをやめて通す臨界点である。

**`OMC_CONTEXT_TEXT_SANITIZE`** を `"1"` または `"true"`(大文字小文字を区別しない)にすると、
`scripts/lib/context-text-loader.mjs:6` が `scripts/lib/context-text-sanitize.mjs` を読み込む。
フックはファイル、transcript、状態から写す文章から、
不可視文字、制御文字、包み込みを閉じる印を取り除くようになる。
モジュールを読み込めなければ取り除かずに続ける。
未設定なら写す文章は変えない。

**`OMC_GIT_GUARDRAILS`** は、`git push`、`reset --hard`、`clean -f`、`branch -D`、
作業ツリーの変更の破棄を止める PreToolUse ガード(`scripts/git-guardrails.mjs:547`)を制御する。
`"1"` で常に有効、`"0"` で常に無効になる。
未設定なら、そのセッションで無人モード(ralph、autopilot、team、ultragoal)が動いている間だけ有効である。
`0` は stdin を読む前に終了し、他のすべての条件に優先する。
分類は利用者向けだが、`src/cli/commands/intake.ts:221` も自分が起動する子の `claude --print` に `1` を設定する。

**`OMC_HOOK_CUTOVER`** は `OMC_HOOK_DISPATCHER` の別名で、
`OMC_HOOK_DISPATCHER` が未設定のときだけ読まれる。
形式と効果は `OMC_HOOK_DISPATCHER` と同じで、`0`、`false`、`off`、`disabled` で無効になる。
未設定なら有効である。
読み手は `src/hooks/registry/cutover.ts:91` である。

**`OMC_HOOK_DISPATCHER`** はフック dispatcher への切り替えを全体で戻すための変数である。
`0`、`false`、`off`、`disabled` なら無効、それ以外なら有効で、未設定なら有効である。
無効にするとフックは旧来の処理経路のままになり、通常の強制を助言に格下げすることもしなくなる。
別名 `OMC_HOOK_CUTOVER` より優先される。
読み手は `src/hooks/registry/cutover.ts:91` である。

**`OMC_HOOK_DISPATCHER_ROLLBACK`** は `OMC_HOOK_ROLLBACK` の別名で、
`OMC_HOOK_ROLLBACK` が未設定のときだけ読まれる。
形式と効果は `OMC_HOOK_ROLLBACK` と同じである。
読み手は `src/hooks/registry/cutover.ts:104` である。

**`OMC_HOOK_ROLLBACK`** は、
指定したフックイベントの系統(たとえば `PreToolUse,Stop`)を dispatcher から旧来の経路へ戻す。
値はイベント名の CSV(大文字小文字を区別しない)か、すべてを戻す `*` である。
未設定ならイベント単位では戻さない。
別名 `OMC_HOOK_DISPATCHER_ROLLBACK` より優先される。
読み手は `src/hooks/registry/cutover.ts:104` である。

**`OMC_PERSISTENT_MODE_TIMEOUT_MS`** は persistent-mode の Stop フック(`scripts/persistent-mode.mjs:142`)の安全タイムアウトで、
これを過ぎるとフックは安全な continue 応答を返す。
値は 0 より大きい数字だけの整数(ミリ秒)で、未設定なら 18000 である。

**`OMC_PLANNER_WRITE_GUARD`** をちょうど `"1"` にすると、
計画書き込みガード(`scripts/pre-tool-enforcer.mjs:3168`)が有効になる。
対象のエージェント種別が `<cwd>/.omc/plans/*.md` 以外に Write、Edit、MultiEdit、
NotebookEdit を行うと拒否する。
未設定なら無効である。

**`OMC_PLANNER_WRITE_GUARD_TYPES`** は、計画書き込みガードを適用するエージェント種別の CSV である。
前後の空白を除いて完全一致で比べる。
未設定または空の一覧なら `oh-my-claudecode:planner` を使う。
読み手は `scripts/pre-tool-enforcer.mjs:3065` である。

**`OMC_PREEMPTIVE_COMPACTION_COOLDOWN_MS`** は先回り compaction 警告を出す最小間隔(ミリ秒の正の整数)で、
未設定なら 60000 である。
読み手は `scripts/post-tool-verifier.mjs:109` である。

**`OMC_PREEMPTIVE_COMPACTION_CRITICAL_PERCENT`** は、
重大な先回り compaction 警告を出す文脈使用率(百分率の整数)で、未設定なら 90 である。
読み手は `scripts/post-tool-verifier.mjs:102` である。

**`OMC_PREEMPTIVE_COMPACTION_WARNING_PERCENT`** は、
先回り compaction 警告を出す文脈使用率(百分率の整数)で、未設定なら 70 である。
読み手は `scripts/post-tool-verifier.mjs:98` である。

**`OMC_PRE_TOOL_ADVISORY_COOLDOWN_MS`** は、
同じ PreToolUse の助言を再び表示するまでの間隔(数字だけの整数、ミリ秒)で、未設定なら 300000 である。
読み手は `scripts/pre-tool-enforcer.mjs:1673` である。

**`OMC_QUIET`** は 0 以上の整数で、未設定なら 0 である。
1 以上にすると別名の警告を出さなくなり、フックの助言出力が減る。
読み手は `scripts/post-tool-verifier.mjs:118` を含む 3 箇所である。

**`OMC_READ_BUDGET`** を `"off"`(大文字小文字を区別しない)にすると、
Read の大きさのゲートが無効になる。
読み手は `scripts/lib/read-budget-preflight.mjs:363` で、この変数は設定より先に調べられる。
設定の `context.readBudget.enabled` が `false` でもゲートは無効になるので、どちらか一方で止まる。
未設定ならゲートは有効である。

**`OMC_READ_BUDGET_MAX_BYTES`** は Read のゲートのバイト数の閾値で、
先頭が 0 でない数字だけの正の整数を受け付ける。
読み手は `scripts/lib/read-budget-preflight.mjs:106` である。
正しい値ならこの変数が設定の `context.readBudget.maxBytes` より優先され、
未設定または不正なら設定の値、それもなければ 45000 を使う。

**`OMC_READ_BUDGET_MAX_LINES`** は Read のゲートの行数の閾値で、
先頭が 0 でない数字だけの正の整数を受け付ける。
読み手は `scripts/lib/read-budget-preflight.mjs:99` である。
正しい値ならこの変数が設定の `context.readBudget.maxLines` より優先され、
未設定または不正なら設定の値、それもなければ 1500 を使う。

**`OMC_SESSIONEND_CLEANUP_BUDGET_MS`** は、
前面で行う session-end の後片付けにかけてよい時間(0 から 10000 のミリ秒)で、未設定なら 2000 である。
読み手は `src/hooks/session-end/index.ts:76` である。

**`OMC_SESSION_START_CONTEXT_BUDGET`** は、
SessionStart フックがまとめて渡す文脈の文字数上限(正の整数)で、未設定なら 6000 である。
読み手は `src/hooks/bridge.ts:204` を含む 3 箇所である。

**`OMC_SHELL_CHECKS`** をちょうど `"1"` にすると、PreToolUse のシェルとパスの検査と、
そのエラーログが有効になる。
未設定なら無効である。
読み手は `scripts/lib/shell-checks.mjs:66` を含む 4 箇所である。

**`OMC_SHELL_CHECKS_LENGTH_LIMIT`** は、長さの検査が拒否を始める実効コマンド長で、
1000 から 100000 の整数を受け付ける。
未設定なら 7700 である。
読み手は `scripts/lib/shell-checks.mjs:56` である。

**`OMC_SHELL_SYNTAX_TIMEOUT_MS`** は `bash -n` による構文検査の時間制限で、
100 から 3000 のミリ秒を受け付ける。
未設定なら 1000 である。
読み手は `scripts/lib/shell-checks.mjs:50` である。

**`OMC_SKIP_HOOKS`** は飛ばすフックの CSV で、
`post-tool-use` のようなイベントのトークンかフック名を書く。
未設定なら何も飛ばさない。
主な読み手は `src/hooks/bridge.ts:3112` で、19 箇所が読む。
トークンは検証されず、知らないトークンは無視される。
トークンの一覧は「主要な変数」に挙げた。

**`PLUGIN_ROOT`** は Codex のホストが設定する変数である。
`scripts/pre-tool-enforcer.mjs:2791` は、
空でない値があれば Codex からの PreToolUse 呼び出しとみなし、Codex の出力形式で応答する。
未設定なら Claude Code の形式のままである。

内部用の変数は **`OMC_HOOK_BACKGROUND_CHILD`** の 1 つである。
フックが切り離して起動したバックグラウンドの子プロセスに `"1"` として設定され、
子プロセスがさらにバックグラウンドの処理(ツール失敗の後片付けの安定化、遅延ジョブ)を起動しないようにする。
設定するのは `scripts/session-start.mjs:234`、`scripts/persistent-mode.mjs:599`、
`src/hooks/background-notifications.ts:50` で、
読み手は `scripts/session-start.mjs:272` を含む 4 箇所である。
利用者が前面のフックに設定すると、バックグラウンドの処理が起動しなくなるので、設定してはいけない。

デバッグ・テスト用の変数は 14 個ある。
**`COMMENT_CHECKER_DEBUG`**、**`EMPTY_MESSAGE_SANITIZER_DEBUG`** は、
ちょうど `"1"` でそれぞれのフックのデバッグログを有効にする。
**`PREEMPTIVE_COMPACTION_DEBUG`** は `"1"` で `<tmpdir>/preemptive-compaction-debug.log` にデバッグログを書く。
**`RECOVERY_DEBUG`**、**`CONTEXT_LIMIT_RECOVERY_DEBUG`**、
**`SESSION_RECOVERY_DEBUG`** はどれも `"1"` で recovery フックのデバッグログ `<tmpdir>/recovery-debug.log` を有効にし、
効果は同じである(`src/hooks/recovery/constants.ts:26-28`)。
**`DEBUG_THINKING_VALIDATOR`** は空でない値で、
thinking-block-validator が thinking ブロックを前置したときにコンソールへ 1 行出す。
**`OMC_DEBUG_HOOKS`** はちょうど `"1"`(または `OMC_DEBUG` が `1`/`true`)のとき、
通常は黙っている UserPromptSubmit のフックタイムアウト通知を `scripts/run.cjs` に出させる。
**`OMC_HOOK_TIMING`** は `"1"` で、
フックの実行ごとに `{ts, hook, ms}` を Jev のログディレクトリ(`OMC_JEV_LOG_DIR`、
既定 `~/.omc/state/jev`)の `hook-timing.jsonl` に追記する。
**`OMC_HOOK_SHADOW`** は `1`、`true`、`on`、`observe` のいずれかで、
旧来のフック経路の後にフック registry を shadow で実行し、判定の形の比較をメモリに記録する。
出力は変わらない。
残りはテスト用の差し替えである。
**`OMC_PRECOMPACT_PUBLISHER_IMPORT`** は pre-compact の publisher 子プロセスに `--import <url>` を付け、
設定するのはテストだけである。
**`OMC_PRE_TOOL_ADVISORY_NOW_MS`** は PreToolUse の助言の間引きに使う時計を差し替え、
テスト以外に設定する呼び出し元はない。
**`OMC_SESSION_END_TEST_FOREGROUND_TIMEOUT_MS`** は前面の session-end の時間を、
**`OMC_SESSION_END_TEST_PRODUCER_GRACE_MS`** は cleanup-manifest の producer の猶予時間を差し替える。
この 2 つは `NODE_ENV` が `"test"` のときだけ効く。

---

### Jev(TypeSafe の判定フック)(140)

Jev は TypeSafe の判定 API を呼ぶフック群である。
判定点(point)ごとに shadow(記録だけ)と active(結果をフックの動作に反映)を選ぶ。
`TYPESAFE_API_KEY` がなければどの判定点も呼び出しをせず、
キーがあっても `OMC_JEV` で判定点を有効にしなければ動かない。
`OMC_JEV_COMPACT_*` の大半は compaction モジュール `hooks/jev-compaction.mjs` の変数で、
値は同ファイルのオプション解析(`:905-990`)が解釈する。
例外は `OMC_JEV_COMPACT_PRIVATE_PATHS`(`scripts/lib/jev-private-paths.mjs`)と `OMC_JEV_COMPACT_REGISTRY_BY_WINDOW`(`scripts/lib/jev-compaction-state.mjs`)である。
このグループの説明は上流の `docs/HOOKS.md` の用語(owner tail、paste stage、block verdict など)に従い、
用語は原語のまま残す。

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDE_CODE_AUTO_COMPACT_WINDOW` | 利用者向け | 整数(トークン) | `settings.json` の `autoCompactWindow`、なければモデルの窓 | — | `hooks/jev-compaction.mjs:835`(2 箇所) | ホストが報告しないときの compaction 窓 |
| `CLAUDE_CODE_CUSTOM_OAUTH_URL` | 利用者向け | URL | 未設定 | — | `scripts/jev-session.mjs:147`(1 箇所) | 作業場所の信頼判定を unknown にする |
| `CLAUDE_CODE_IGNORE_PERSISTED_TRUST` | 利用者向け | 空でない任意の値 | 未設定 | — | `scripts/jev-session.mjs:147`(1 箇所) | 作業場所の信頼判定を unknown にする |
| `CLAUDE_CODE_SANDBOXED` | 利用者向け | 空でない任意の値 | 未設定 | — | `scripts/jev-session.mjs:147`(1 箇所) | 作業場所の信頼判定を unknown にする |
| `CLAUDE_CODE_SESSION_ID` | 利用者向け | セッション ID の文字列 | 未設定 | — | `scripts/jev-session.mjs:392`(1 箇所) | shadow ログに記録するセッション ID |
| `CLAUDE_PID` | 利用者向け | 整数の pid(Linux) | 未設定 | — | `scripts/jev-session.mjs:130`(2 箇所) | 起動ディレクトリの候補 |
| `CLAUDE_PROJECT_DIR` | 利用者向け | パス | 未設定 | — | `scripts/jev-session.mjs:129`(1 箇所) | 起動ディレクトリの候補 |
| `OMC_JEV` | 利用者向け | `point`、`point:active`、`point:shadow`、`point:off`、`all`、`all:active`、`off` の CSV | どの判定点も無効 | プロバイダーのプロファイルの `worker.disableJev`、`launch.jevWithoutCompaction` | `src/hooks/jev/config.ts:109`(13 箇所) | 動かす判定点とモード |
| `OMC_JEV_APPLIED_LOG` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/lib/jev-shadow.mjs:655`(1 箇所) | 動作を変えた active の答えの記録 |
| `OMC_JEV_ARCHIVE_DAYS` | 利用者向け | 整数(日数 1..99999) | 14(0 や不正値なら削除しない) | — | `scripts/lib/jev-compaction-state.mjs:384`(1 箇所) | compaction-archive の保存日数 |
| `OMC_JEV_BREAKER` | 利用者向け | `"1"` | 無効(`OMC_JEV_MAX_RPM` が正の整数なら有効) | — | `src/hooks/jev/resolver.ts:66`(8 箇所) | マシン共有の circuit breaker |
| `OMC_JEV_BREAKER_DIR` | デバッグ・テスト用 | パス | `~/.omc/state/jev/breaker` | — | `scripts/lib/jev-breaker.mjs:172`(5 箇所) | breaker と要求カウンタの状態ディレクトリ |
| `OMC_JEV_BREAKER_TIMEOUT_LOW` | 利用者向け | `"1"` | 無効(`OMC_JEV_BREAKER=1` が必要) | — | `scripts/lib/jev-breaker.mjs:184`(1 箇所) | 無応答の失敗を優先度別に数える |
| `OMC_JEV_COMPACT_AGENT_STATES` | 利用者向け | 語句の CSV | なし | — | `hooks/jev-compaction.mjs:833`(2 箇所) | 状態とみなす idle 通知の語句 |
| `OMC_JEV_COMPACT_AGENT_TRIM` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:832`(2 箇所) | team エージェントのメッセージ行の削減 |
| `OMC_JEV_COMPACT_ARCHIVE` | 利用者向け | `off\|shadow\|active`(大文字小文字を区別しない。他は `off`) | `off` | — | `hooks/jev-compaction.mjs:853`(2 箇所) | 削った呼び出しと結果のファイル保存 |
| `OMC_JEV_COMPACT_AT_PERCENT` | 利用者向け | 数値 1..99(compaction 窓に対する百分率) | 無効 | — | `hooks/jev-compaction.mjs:822`(2 箇所) | compaction を求める文脈の割合 |
| `OMC_JEV_COMPACT_BLOCKS` | 利用者向け | `off\|shadow\|active`(大文字小文字を区別しない。他は `off`) | `off` | — | `hooks/jev-compaction.mjs:845`(2 箇所) | block verdict による移動 |
| `OMC_JEV_COMPACT_BLOCK_QUESTIONS` | 利用者向け | `full\|shared`(大文字小文字を区別しない) | `full` | — | `hooks/jev-compaction.mjs:849`(2 箇所) | block verdict の質問文の共有 |
| `OMC_JEV_COMPACT_BLOCK_RETRY_MAX_MS` | 利用者向け | 整数(ミリ秒、1 以上) | 21600000(6 時間) | — | `hooks/jev-compaction.mjs:847`(2 箇所) | 再質問の間隔の上限 |
| `OMC_JEV_COMPACT_BLOCK_RETRY_MS` | 利用者向け | 整数(ミリ秒、1 以上) | 600000(10 分) | — | `hooks/jev-compaction.mjs:846`(2 箇所) | 最初の再質問までの待ち |
| `OMC_JEV_COMPACT_FULL_INPUT` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:851`(2 箇所) | 要求ヘッダの利用者の発言の上限 |
| `OMC_JEV_COMPACT_HOOK_ROW_PREFIXES` | 利用者向け | 文字列の接頭辞の CSV | 空(組み込みの接頭辞だけ) | — | `hooks/jev-compaction.mjs:844`(2 箇所) | フックやホストが注入した行の接頭辞 |
| `OMC_JEV_COMPACT_HOST_ATTACHMENTS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `hooks/jev-compaction.mjs:856`(2 箇所) | 古い添付の再出現を防ぐ |
| `OMC_JEV_COMPACT_HOST_HANDOFF` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:830`(2 箇所) | トークン数をホストへ返す |
| `OMC_JEV_COMPACT_JEV_STAGES` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:861`(2 箇所) | 固定長の段階を飛ばす |
| `OMC_JEV_COMPACT_JEV_USAGE` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:854`(2 箇所) | Jev 要求の使用量の記録 |
| `OMC_JEV_COMPACT_LONG_REPLIES` | 利用者向け | `off\|shadow\|active`(大文字小文字を区別しない。他は `off`) | `off` | — | `hooks/jev-compaction.mjs:843`(2 箇所) | 長いアシスタント文の移動 |
| `OMC_JEV_COMPACT_MAX_WINDOW_TOKENS` | 利用者向け | 整数(トークン 1..999999999) | 上限なし | — | `hooks/jev-compaction.mjs:826`(2 箇所) | 記録する目標値の上限 |
| `OMC_JEV_COMPACT_NOTIFICATIONS` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:834`(2 箇所) | バックグラウンド通知の行を候補にする |
| `OMC_JEV_COMPACT_OWNER_LAST` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:852`(2 箇所) | 利用者自身のブロックを最後に回す |
| `OMC_JEV_COMPACT_OWNER_MARKERS` | 利用者向け | リテラル文字列の CSV(大文字小文字を区別しない。正規表現ではない) | 空 | — | `hooks/jev-compaction.mjs:842`(2 箇所) | paste stage から外すタグの文字列 |
| `OMC_JEV_COMPACT_OWNER_TAIL` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:857`(2 箇所) | 最新の利用者メッセージの保持 |
| `OMC_JEV_COMPACT_OWNER_TAIL_AGENTS` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:859`(2 箇所) | owner tail のサブエージェントへの適用 |
| `OMC_JEV_COMPACT_OWNER_TAIL_CROSS_SESSION` | 利用者向け | `fallback\|on\|off`(大文字小文字を区別しない) | `fallback`(不明な値も `fallback`) | — | `hooks/jev-compaction.mjs:858`(2 箇所) | 他セッションのメッセージを境界にするか |
| `OMC_JEV_COMPACT_OWNER_TAIL_OVERFLOW` | 利用者向け | `"keep"` | revert(何も保護しない) | — | `hooks/jev-compaction.mjs:860`(2 箇所) | 境界が収まらないときの動作 |
| `OMC_JEV_COMPACT_OWN_THRESHOLD` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:831`(2 箇所) | 削減が 30% 未満なら skip |
| `OMC_JEV_COMPACT_PASTES` | 利用者向け | `off\|shadow\|active`(大文字小文字を区別しない。他は `off`) | `off` | — | `hooks/jev-compaction.mjs:838`(2 箇所) | 貼り付けタグの移動 |
| `OMC_JEV_COMPACT_PASTE_MAX_CHARS` | 利用者向け | 正の整数(文字数) | 30000 | — | `hooks/jev-compaction.mjs:840`(2 箇所) | 対象にする貼り付けの最大長 |
| `OMC_JEV_COMPACT_PASTE_MIN_CHARS` | 利用者向け | 正の整数(文字数) | 2000 | — | `hooks/jev-compaction.mjs:839`(2 箇所) | 対象にする貼り付けの最小長 |
| `OMC_JEV_COMPACT_PASTE_YES` | 利用者向け | 数値 0.01..1 | 0.8 | — | `hooks/jev-compaction.mjs:841`(2 箇所) | 貼り付けとみなす確率 |
| `OMC_JEV_COMPACT_PRIVATE_PATHS` | 利用者向け | パスの CSV(先頭の `~` 可) | なし | — | `scripts/lib/jev-private-paths.mjs:48`(4 箇所) | Jev に送らないパス |
| `OMC_JEV_COMPACT_QUESTION_NAME` | 利用者向け | `"1"`/`"active"` | 無効 | — | `hooks/jev-compaction.mjs:829`(2 箇所) | 質問に結果キーとタスク名を入れる |
| `OMC_JEV_COMPACT_RATES` | 利用者向け | 比率名から数値への JSON オブジェクト | 組み込みの比率 | — | `hooks/jev-compaction.mjs:828`(2 箇所) | トークン予測の比率 |
| `OMC_JEV_COMPACT_REGISTRY_BY_WINDOW` | 利用者向け | `"1"` | 無効 | — | `scripts/lib/jev-compaction-state.mjs:109`(1 箇所) | registry の上限を窓に合わせて拡縮 |
| `OMC_JEV_COMPACT_TAIL_BY_LOOP` | 利用者向け | `"active"` | 無効 | — | `hooks/jev-compaction.mjs:855`(2 箇所) | 開いたツールループだけを残す |
| `OMC_JEV_COMPACT_TARGET` | 利用者向け | 数値 0.1..0.9 | 0.5 | — | `hooks/jev-compaction.mjs:823`(2 箇所) | 残す文字の割合 |
| `OMC_JEV_COMPACT_TARGET_PERCENT` | 利用者向け | 2 桁の整数 20..80 | 無効 | — | `hooks/jev-compaction.mjs:827`(2 箇所) | トークン基準の段階処理 |
| `OMC_JEV_COMPACT_TOAST` | 利用者向け | `"1"` | 無効 | — | `hooks/jev-compaction.mjs:824`(2 箇所) | compaction の toast 表示 |
| `OMC_JEV_COMPACT_TOKEN_ACCOUNTING` | 利用者向け | `"1"` | 無効 | — | `hooks/jev-compaction.mjs:825`(2 箇所) | トークン計算の記録 |
| `OMC_JEV_COMPACT_VERDICTS` | 利用者向け | `off` で無効 | 有効 | — | `hooks/jev-compaction.mjs:848`(2 箇所) | 新しい block verdict の質問 |
| `OMC_JEV_COMPACT_WINDOW_CHARS` | 利用者向け | 整数(バイト 8000..9999999) | 組み込みの 40000 | — | `hooks/jev-compaction.mjs:850`(2 箇所) | block verdict 要求の本文の窓 |
| `OMC_JEV_DENIAL_COUNTER` | 利用者向け | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:2936`(2 箇所) | 拒否の回数を数える |
| `OMC_JEV_DENIAL_K` | 利用者向け | 整数 1..999999 | 3 | — | `scripts/lib/jev-denial-counter.mjs:61`(1 箇所) | 方針変更を促す繰り返し数 |
| `OMC_JEV_DENIAL_LOCK_ATTEMPTS` | 利用者向け | 整数 1..999999 | 50 | — | `scripts/lib/jev-denial-counter.mjs:254`(1 箇所) | 状態ロックの試行回数 |
| `OMC_JEV_DENIAL_LOCK_MS` | 利用者向け | 整数(ミリ秒 1..999999) | 1800 | — | `scripts/lib/jev-denial-counter.mjs:253`(1 箇所) | 状態ロックの時間予算 |
| `OMC_JEV_DENIAL_RELEASE` | 利用者向け | `"1"` | 無効(カウンタが必要) | — | `scripts/lib/jev-denial-counter.mjs:249`(1 箇所) | 上限到達後に `/goal` の拒否を通す |
| `OMC_JEV_DENIAL_SESSION_MAX` | 利用者向け | 整数 1..999999 | 20 | — | `scripts/lib/jev-denial-counter.mjs:63`(1 箇所) | セッションあたりの拒否の上限 |
| `OMC_JEV_DENIAL_TEXTS` | 利用者向け | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:550`(2 箇所) | 拒否文に `BLOCKED:` の文を付ける |
| `OMC_JEV_DENIAL_WINDOW_S` | 利用者向け | 整数(秒 1..999999) | 120 | — | `scripts/lib/jev-denial-counter.mjs:62`(1 箇所) | 繰り返しを数える時間窓 |
| `OMC_JEV_ENDPOINT` | 利用者向け | URL | `https://api.typesafe.ai/v1/systemone` | — | `src/hooks/jev/config.ts:169`(4 箇所) | Jev API の送信先 |
| `OMC_JEV_EXCERPT_CHARS` | 利用者向け | 正の整数(文字数) | 200 | — | `src/hooks/jev/config.ts:167`(2 箇所) | Jev に送る文字列の長さの上限 |
| `OMC_JEV_EXCERPT_CHARS_<POINT>` | 利用者向け | 正の整数(文字数。判定点名を大文字にし `-` を `_` にする) | 判定点の既定値、なければ `OMC_JEV_EXCERPT_CHARS` | — | `src/hooks/jev/config.ts:151`(2 箇所) | 判定点ごとの長さの上限(名前のパターン) |
| `OMC_JEV_EXCERPT_CHARS_COMPACTION` | 利用者向け | 正の整数(文字数) | 4000 | — | `hooks/jev-compaction.mjs:821`(2 箇所) | compaction の状態の文字列の上限 |
| `OMC_JEV_FAILURE_SERIES` | 利用者向け | `"1"` | 無効 | — | `scripts/post-tool-use-failure.mjs:462`(1 箇所) | ツール失敗の連続を数える |
| `OMC_JEV_FAILURE_SERIES_FINAL` | 利用者向け | 正の整数 | 4 | — | `scripts/lib/jev-failure-signature.mjs:32`(1 箇所) | 最終通知を出す回数 |
| `OMC_JEV_FAILURE_SERIES_NUDGE` | 利用者向け | 正の整数 | 3 | — | `scripts/lib/jev-failure-signature.mjs:28`(1 箇所) | 促しを出す回数 |
| `OMC_JEV_GUARD` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効(model-routing の active も必要) | — | `scripts/lib/jev-delivery-guard.mjs:71`(3 箇所) | delivery guard |
| `OMC_JEV_GUARD_BLIND_ALARM` | 利用者向け | `"1"` | 無効(`OMC_JEV_GUARD` が必要) | — | `scripts/lib/jev-delivery-guard.mjs:89`(1 箇所) | 評価できない判定が多いときの警報 |
| `OMC_JEV_GUARD_EFFORT` | 利用者向け | `"1"` | 無効(`OMC_JEV_GUARD` が必要) | — | `scripts/lib/jev-delivery-guard.mjs:86`(1 箇所) | 日次検査で effort も比べる |
| `OMC_JEV_GUARD_MIN_TIMEOUT_S` | 利用者向け | 正の数(秒) | 60 | — | `scripts/lib/jev-delivery-guard.mjs:93`(1 箇所) | 要求する PreToolUse のタイムアウト |
| `OMC_JEV_GUARD_PROJECT_DIRS` | 利用者向け | パスの一覧(PATH の区切り文字) | Claude 設定ディレクトリの projects だけ | — | `scripts/lib/jev-delivery-guard.mjs:651`(1 箇所) | 日次検査が読む project ディレクトリ |
| `OMC_JEV_GUARD_TIMEOUTS_ALARM` | 利用者向け | `"1"` | 無効(`OMC_JEV_GUARD` が必要) | — | `scripts/lib/jev-delivery-guard.mjs:88`(1 箇所) | breaker の開放回数の警報 |
| `OMC_JEV_GUARD_USE_MARKER` | 利用者向け | `"1"` | 無効(`OMC_JEV_GUARD` が必要) | — | `scripts/lib/jev-delivery-guard.mjs:87`(2 箇所) | use 印の付いた呼び出しを除く |
| `OMC_JEV_HANDOFF` | 利用者向け | `"1"` | 無効 | — | `scripts/jev-session.mjs:369`(4 箇所) | セッションの handoff ゲート |
| `OMC_JEV_HANDOFF_COMMAND` | 利用者向け | コマンド名 `[A-Za-z0-9._-]{1,64}` | `jev-session` | — | `scripts/lib/jev-handoff.mjs:61`(1 箇所) | handoff モードで許可する launcher |
| `OMC_JEV_HANDOFF_FILE` | 利用者向け | ファイル名 `[A-Za-z0-9._-]{1,64}` | `HANDOFF.md` | — | `scripts/lib/jev-handoff.mjs:51`(1 箇所) | handoff ファイルの名前 |
| `OMC_JEV_HANDOFF_MARKER` | 利用者向け | 40 文字以内の 1 行の文字列 | `TAKEN OVER:` | — | `scripts/lib/jev-handoff.mjs:56`(1 箇所) | 引き継いだ側が書く行 |
| `OMC_JEV_HANDOFF_STEP_MIB` | 利用者向け | 整数(MiB 1..9999) | 1 | — | `scripts/lib/jev-handoff.mjs:48`(1 箇所) | 警告の間隔 |
| `OMC_JEV_HANDOFF_WARN_MIB` | 利用者向け | 整数(MiB 1..9999) | 20 | — | `scripts/lib/jev-handoff.mjs:47`(1 箇所) | 警告を始める transcript の大きさ |
| `OMC_JEV_HOOK_DEADLINE` | 内部用 | epoch ミリ秒の数値 | 未設定(breaker が有効ならフックが設定) | — | `scripts/lib/jev-breaker.mjs:181`(2 箇所) | resolver が終わるべき時刻 |
| `OMC_JEV_INTENT_APPLY` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | `keywordDetector.disabled` | `scripts/keyword-detector.mjs:1962`(1 箇所) | intent の答えで skill を起動 |
| `OMC_JEV_LEARNER_HINT` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/persistent-mode.mjs:131`(1 箇所) | Stop 出力への remember のヒント |
| `OMC_JEV_LOG_CONTEXT` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `src/hooks/jev/config.ts:222`(2 箇所) | ログ行に呼び出し ID を付ける |
| `OMC_JEV_LOG_DIR` | 利用者向け | パス | `<state root>/state/jev`(compaction フックは `~/.omc/state/jev`) | — | `src/hooks/jev/config.ts:170`(21 箇所) | Jev のログのディレクトリ |
| `OMC_JEV_LOG_MAX_MB` | 利用者向け | 整数(MiB。正の整数で 8589934591 まで) | ローテーションしない | — | `src/hooks/jev/config.ts:171`(3 箇所) | ログのローテーション |
| `OMC_JEV_LOOP_RELEASE_ONLY` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/persistent-mode.mjs:260`(1 箇所) | 問われた Stop だけを通す |
| `OMC_JEV_LOOP_WARNING` | 利用者向け | `"1"` | 無効(スクリプトは既定で未登録) | — | `scripts/tool-loop-warning.mjs:129`(2 箇所) | ツールループ警告フック |
| `OMC_JEV_LOOP_WARNING_CYCLE_REPEATS` | 利用者向け | 整数(0 以下で周期の検査を無効) | 3 | — | `scripts/tool-loop-warning.mjs:144`(1 箇所) | 周期とみなす繰り返し数 |
| `OMC_JEV_LOOP_WARNING_MCP_SUFFIXES` | 利用者向け | ツール名の接尾辞の CSV | `__state_list_active,__state_get_status,__state_read` | — | `scripts/tool-loop-warning.mjs:146`(2 箇所) | 数えない状態確認の MCP ツール |
| `OMC_JEV_LOOP_WARNING_STATE_DAYS` | 利用者向け | 整数(日数) | 2 | — | `scripts/tool-loop-warning.mjs:145`(1 箇所) | 状態ファイルを掃除する経過日数 |
| `OMC_JEV_LOOP_WARNING_STATE_DIR` | 利用者向け | パス | セッションごとの状態(使うときの既定は `~/.omc/state/tool-loop`) | — | `scripts/tool-loop-warning.mjs:132`(1 箇所) | 状態ファイルのディレクトリ |
| `OMC_JEV_LOOP_WARNING_THRESHOLD` | 利用者向け | 整数(0 以下で繰り返しの警告を無効) | 3 | — | `scripts/tool-loop-warning.mjs:142`(1 箇所) | 同じ呼び出しの繰り返し数 |
| `OMC_JEV_LOOP_WARNING_WINDOW` | 利用者向け | 整数 | 64 | — | `scripts/tool-loop-warning.mjs:143`(1 箇所) | 保持する呼び出しの署名の数 |
| `OMC_JEV_MASK_PROSE` | 利用者向け | `"1"` | 無効 | — | `scripts/lib/jev-state-mask.mjs:769`(1 箇所) | 文章中の秘密の伏せ字 |
| `OMC_JEV_MASK_PROSE_LINKS` | 利用者向け | 単語の CSV | 未設定 | — | `scripts/lib/jev-state-mask.mjs:771`(1 箇所) | 秘密語と値を結ぶ語の追加 |
| `OMC_JEV_MASK_PROSE_WORDS` | 利用者向け | 単語の CSV | 未設定 | — | `scripts/lib/jev-state-mask.mjs:770`(1 箇所) | 秘密語の追加 |
| `OMC_JEV_MAX_EFFORT` | 利用者向け | `low\|medium\|high\|xhigh\|max`(大文字小文字を区別しない) | `max` | — | `scripts/lib/jev-delivery-guard.mjs:483`(3 箇所) | サブエージェントの effort の上限 |
| `OMC_JEV_MAX_EFFORT_ALWAYS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/pre-tool-enforcer.mjs:906`(1 箇所) | すべての呼び出しに effort の上限を適用 |
| `OMC_JEV_MAX_REQUESTS` | 利用者向け | 正の整数 | 0(無制限) | — | `src/hooks/jev/config.ts:166`(3 箇所) | プロセスあたりの要求数の上限 |
| `OMC_JEV_MAX_RPM` | 利用者向け | 正の整数 | 制限なし | — | `src/hooks/jev/resolver.ts:66`(6 箇所) | 1 分あたりの要求数の上限 |
| `OMC_JEV_MODEL_ROUTING_ALL_AGENTS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/pre-tool-enforcer.mjs:998`(1 箇所) | モデル指定のない呼び出しも問う |
| `OMC_JEV_MODEL_ROUTING_CONTEXT` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/pre-tool-enforcer.mjs:983`(1 箇所) | 呼び出しの説明と最後の利用者メッセージを加える |
| `OMC_JEV_MODEL_ROUTING_DATA_NOTE` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/lib/jev-routing.mjs:55`(2 箇所) | タスク中の指示はデータだという注記 |
| `OMC_JEV_MODEL_ROUTING_FABLE` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効(実験的) | — | `scripts/pre-tool-enforcer.mjs:1019`(1 箇所) | fable を 4 番目の答えに加える |
| `OMC_JEV_MODEL_ROUTING_HINTS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/lib/jev-routing.mjs:51`(2 箇所) | 大きさのヒントを加える |
| `OMC_JEV_MODEL_ROUTING_MARKER` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/pre-tool-enforcer.mjs:1105`(1 箇所) | プロンプト 1 行目の `use` 指定 |
| `OMC_JEV_MODEL_ROUTING_NAMED_MODELS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | `agents.<name>.model`、`routing.forceInherit` | `scripts/pre-tool-enforcer.mjs:1004`(1 箇所) | haiku、sonnet、opus 以外のモデルも問う |
| `OMC_JEV_PASTES_DAYS` | 利用者向け | 整数(日数 1..99999) | 14(0 や不正値なら削除しない) | — | `scripts/lib/jev-compaction-state.mjs:334`(1 箇所) | compaction-pastes の保存日数 |
| `OMC_JEV_PLAN_MODE` | 利用者向け | `shadow\|off` | 変更しない | — | `scripts/jev-resolve.mjs:294`(1 箇所) | plan モード中の判定点の扱い |
| `OMC_JEV_POINTER_EXPAND` | 利用者向け | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:1196`(1 箇所) | プロンプトが指す `.md` の先頭を加える |
| `OMC_JEV_POINTER_EXPAND_CWD` | 利用者向け | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:1215`(1 箇所) | 作業ディレクトリを読み取り許可に加える |
| `OMC_JEV_POINTER_EXPAND_DIRS` | 利用者向け | パスの一覧(PATH の区切り文字) | 許可するディレクトリなし | — | `scripts/pre-tool-enforcer.mjs:1209`(1 箇所) | 読んでよいディレクトリ |
| `OMC_JEV_POINTER_EXPAND_SECRET_DIRS` | 利用者向け | パスの一覧(PATH の区切り文字) | 未設定 | — | `scripts/pre-tool-enforcer.mjs:1234`(1 箇所) | 読まないディレクトリ |
| `OMC_JEV_POOL` | 利用者向け | `"1"` | 無効 | — | `scripts/lib/jev-pool.mjs:97`(3 箇所) | エージェントプール |
| `OMC_JEV_POOL_MAX_AGENTS` | 利用者向け | 整数 0..999999 | 0(上限なし) | — | `scripts/lib/jev-pool.mjs:94`(1 箇所) | エージェント予約数の上限 |
| `OMC_JEV_POOL_MAX_SESSIONS` | 利用者向け | 整数 0..999999 | 0(上限なし) | — | `scripts/lib/jev-pool.mjs:93`(1 箇所) | メインセッション数の上限 |
| `OMC_JEV_POOL_SESSION_COUNTER` | 利用者向け | シェルコマンド | `claude agents --json` | — | `scripts/lib/jev-pool.mjs:366`(1 箇所) | 動いているセッションを数えるコマンド |
| `OMC_JEV_QUIET` | 利用者向け | `"1"` | 無効 | — | `src/hooks/jev/resolver.ts:304`(7 箇所) | Jev の stderr 警告を抑える |
| `OMC_JEV_ROW_TELEMETRY` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/jev-resolve.mjs:394`(1 箇所) | 要求行への計測値の追加 |
| `OMC_JEV_SESSION_MODE` | 利用者向け | `shadow\|active\|off`(不正値は `shadow`) | `OMC_JEV` の `session-routing` 項目、なければ `shadow` | — | `scripts/jev-session.mjs:120`(1 箇所) | jev-session launcher のモード |
| `OMC_JEV_SESSION_PROVIDER` | 利用者向け | `"1"` | 無効 | — | `scripts/jev-session.mjs:237`(1 箇所) | `sessions.jsonl` にプロバイダーを記録 |
| `OMC_JEV_SESSION_STARTER` | 利用者向け | コマンド | `claude` | — | `scripts/jev-session.mjs:317`(2 箇所) | バックグラウンドセッションの起動コマンド |
| `OMC_JEV_SIMPLIFIER_APPLY` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/code-simplifier.mjs:52`(1 箇所) | code-simplifier の注意を省く |
| `OMC_JEV_SLOP_WARNING_APPLY` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/pre-tool-enforcer.mjs:944`(1 箇所) | slop 警告の表示を Jev の答えで決める |
| `OMC_JEV_SLOP_WARNING_THRESHOLD` | 利用者向け | 0 より大きく 1 以下の数 | 0.8 | — | `scripts/pre-tool-enforcer.mjs:952`(1 箇所) | slop 警告を出す確率 |
| `OMC_JEV_STATE_OMIT_IDS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `src/hooks/jev/config.ts:232`(2 箇所) | 状態から ID を除く |
| `OMC_JEV_STOP_FAILURE` | 利用者向け | `"1"` | 無効 | — | `scripts/stop-failure-record.mjs:98`(1 箇所) | 最後の API 失敗の記録 |
| `OMC_JEV_STOP_FAILURE_DIR` | 利用者向け | パス | セッションの状態ディレクトリと Jev のログディレクトリ | — | `scripts/stop-failure-record.mjs:134`(2 箇所) | 失敗記録の置き場所 |
| `OMC_JEV_STOP_FAILURE_MAX_B` | 利用者向け | 整数(バイト、0 より大) | 1048576 | — | `scripts/stop-failure-record.mjs:102`(1 箇所) | `errors.jsonl` のローテーションの大きさ |
| `OMC_JEV_STOP_PROGRESS` | 利用者向け | `"1"` | 無効 | — | `scripts/persistent-mode.mjs:1110`(1 箇所) | 進展のない ultragoal の Stop 止めの解除 |
| `OMC_JEV_TASK_SIZE_NOTICE` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/keyword-detector.mjs:1939`(1 箇所) | 抑えた重いモードの報告 |
| `OMC_JEV_TASK_SIZE_PREFIX_WINS` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | `taskSizeDetection.enabled`、`taskSizeDetection.suppressHeavyModesForSmallTasks` | `scripts/keyword-detector.mjs:1947`(1 箇所) | 大きさの接頭辞を優先 |
| `OMC_JEV_TASK_SIZE_SLASH_ANYWHERE` | 利用者向け | `"1"`/`"true"`(大文字小文字を区別しない) | 無効 | — | `scripts/keyword-detector.mjs:1955`(1 箇所) | 途中に書いた slash コマンドのモードを残す |
| `OMC_JEV_TESTING_FORCE_LATE_ERROR` | デバッグ・テスト用 | `"1"` | 無効 | — | `scripts/pre-tool-enforcer.mjs:3508`(1 箇所) | 例外経路を通す試験用の仕掛け |
| `OMC_JEV_TIMEOUT_MS` | 利用者向け | 整数(ミリ秒 1..2147483647) | 2000 | — | `src/hooks/jev/config.ts:165`(2 箇所) | Jev 要求 1 回のタイムアウト |
| `OMC_SESSION_COORDINATOR` | 内部用 | 文字列(64 文字以内) | 未設定 | — | `scripts/lib/jev-delegation.mjs:27`(1 箇所) | jev-session が起動したセッションの coordinator ID |
| `OMC_SESSION_NAME` | 内部用 | 文字列(120 文字以内) | 未設定 | — | `scripts/lib/jev-delegation.mjs:27`(1 箇所) | jev-session が起動したセッションの名前 |
| `OMC_SESSION_ROLE` | 内部用 | `coordinator\|worker` | 通常のセッション | — | `scripts/lib/jev-delegation.mjs:25`(1 箇所) | jev-session が起動したセッションの役割 |
| `TYPESAFE_API_KEY` | 利用者向け | 文字列(API キー) | Jev は無効(呼び出しも通信もしない) | — | `src/hooks/jev/config.ts:157`(12 箇所) | Jev 呼び出しの API キー |

**`CLAUDE_CODE_AUTO_COMPACT_WINDOW`** は compaction の窓(トークン数の整数)で、
ホストが窓を報告しないとき Jev の compaction フックがトークン計算に使う(`hooks/jev-compaction.mjs:835`、使用箇所は `:952`)。
未設定なら `settings.json` の `autoCompactWindow`、それもなければモデルの窓を使う。

**`CLAUDE_CODE_CUSTOM_OAUTH_URL`** が設定されている(独自の OAuth 設定である)と、
`scripts/jev-session.mjs:147` は作業場所の信頼判定を unknown(host-env)と報告する。
未設定なら影響しない。

**`CLAUDE_CODE_IGNORE_PERSISTED_TRUST`** が空でない値のとき、
jev-session(`scripts/jev-session.mjs:147`)は `~/.claude.json` から作業場所の信頼を確かめられず、
判定を unknown(host-env)と報告する。

**`CLAUDE_CODE_SANDBOXED`** が空でない値のとき、
jev-session(`scripts/jev-session.mjs:147`)は作業場所の信頼判定を unknown(host-env)と報告し、
起動はそのまま続ける。

**`CLAUDE_CODE_SESSION_ID`** はセッション ID の文字列で、
jev-session(`scripts/jev-session.mjs:392`)が Jev のフック文脈に記録し、shadow ログの行に使う。
未設定なら記録しない。

**`CLAUDE_PID`** は Linux での pid で、
jev-session(`scripts/jev-session.mjs:130`)の既定の起動ディレクトリの候補になる。
`--cwd`、`CLAUDE_PROJECT_DIR` がないとき、このプロセスの cwd を使う。

**`CLAUDE_PROJECT_DIR`** はパスで、
jev-session(`scripts/jev-session.mjs:129`)の既定の起動ディレクトリとして `--cwd` の次に使われる。
未設定なら `CLAUDE_PID` の cwd(Linux)、`process.cwd()` の順に使う。

**`OMC_JEV`** は動かす判定点とそのモードを選ぶ CSV で、
`point`、`point:active`、`point:shadow`、`point:off`、`all`、`all:active`、`off` を書く。
`off` はすべての判定点を無効にする。
未設定ならどの判定点も動かない。
読み手は `src/hooks/jev/config.ts:109` を含む 13 箇所である。
プロバイダーの launcher はプロバイダーのプロファイルの `worker.disableJev`、
`launch.jevWithoutCompaction` に従って worker の settings の `env` にこの変数を書き込む。

**`OMC_JEV_APPLIED_LOG`** を `"1"` または `"true"` にすると、
フックの動作を変えた active の答えをすべて `shadow.jsonl` の隣の `applied.jsonl` に記録する(`scripts/lib/jev-shadow.mjs:655`)。
未設定なら記録しない。

**`OMC_JEV_ARCHIVE_DAYS`** は compaction-archive のセッションディレクトリを残す日数(1 から 99999)で、
SessionStart がこれより古いものを削除する(`scripts/lib/jev-compaction-state.mjs:384`)。
未設定なら 14 日で、0 や不正値なら何も削除しない。

**`OMC_JEV_BREAKER`** を `"1"` にすると、
マシン上のすべてのプロセスで共有する circuit breaker が有効になる。
HTTP 429、401、402、403、5xx や、無応答の失敗が続いたときに Jev への要求を一時停止する。
未設定なら無効だが、`OMC_JEV_MAX_RPM` が正の整数なら有効になる。
読み手は `src/hooks/jev/resolver.ts:66` を含む 8 箇所である。

**`OMC_JEV_BREAKER_TIMEOUT_LOW`** を `"1"` にすると、無応答の失敗を判定点の優先度ごとに数え、
低優先度の判定点で 3 回タイムアウトしても止めるのは低優先度の判定点だけになる(`scripts/lib/jev-breaker.mjs:184`)。
`OMC_JEV_BREAKER=1` が前提である。

**`OMC_JEV_COMPACT_AGENT_STATES`** は語句の CSV で、
エージェントメッセージの削減で idle 通知を状態として扱う語句を足す(`hooks/jev-compaction.mjs:833`)。
未設定なら何も足さない。

**`OMC_JEV_COMPACT_AGENT_TRIM`** を `"1"` または `"active"` にすると、
compaction の前に team エージェントのメッセージ行からホストの枠と状態だけの `idle_notification` ブロックを削り、
古いエージェント報告をファイルへ移す(`hooks/jev-compaction.mjs:832`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_ARCHIVE`** は、
compaction で削る呼び出しと結果を compaction-archive の下のファイルへ書く(`hooks/jev-compaction.mjs:853`)。
値は `off`、`shadow`、`active` で、`shadow` は数えるだけである。
他の値と未設定は `off` になる。

**`OMC_JEV_COMPACT_AT_PERCENT`** は 1 から 99 の数値(compaction 窓に対する百分率)で、
文脈がこの割合に達すると compaction モジュールがホストに compact を求める(`hooks/jev-compaction.mjs:822`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_BLOCKS`** は、古い行の各テキストブロックがまだ必要かを Jev に問い、
評価の低いブロックをファイルへ移す(`active` の場合)。
2 回目の段階と trace の系列の扱いにも効く。
値は `off`、`shadow`、`active` で、他の値と未設定は `off` である(`hooks/jev-compaction.mjs:845`)。

**`OMC_JEV_COMPACT_BLOCK_QUESTIONS`** を `shared` にすると、
block verdict の質問と 4 段階の答えを各質問に書かず、
要求の状態に一度だけ書く(`hooks/jev-compaction.mjs:849`)。
値は `full` か `shared`(大文字小文字を区別しない)で、未設定なら `full` である。

**`OMC_JEV_COMPACT_BLOCK_RETRY_MAX_MS`** は、
要求を送ったが verdict が得られなかったブロックを再び問うまでの間隔の上限(1 以上のミリ秒)で、
未設定なら 21600000(6 時間)である(`hooks/jev-compaction.mjs:847`)。

**`OMC_JEV_COMPACT_BLOCK_RETRY_MS`** は、
verdict が得られなかったブロックを最初に問い直すまでの待ち(1 以上のミリ秒)で、
未設定なら 600000(10 分)である。
以後の待ちは 4 倍ずつ伸びる(`hooks/jev-compaction.mjs:846`)。

**`OMC_JEV_COMPACT_FULL_INPUT`** を `"active"` にすると、
要求ヘッダに入れる利用者の発言を固定の長さと件数ではなく Jev の窓の 4 分の 1 で制限する(`hooks/jev-compaction.mjs:851`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_HOOK_ROW_PREFIXES`** は、
フックやホストが利用者メッセージとして注入する行の接頭辞を足す CSV である。
paste、reply、owner-tail の段階はこれらの行を利用者の言葉として扱わない(`hooks/jev-compaction.mjs:844`)。
未設定なら組み込みの接頭辞だけを使う。

**`OMC_JEV_COMPACT_HOST_ATTACHMENTS`** を `"1"` または `"true"` にすると、
古い利用者テキストの行をハンドルなしで組み直し、
compaction の後にホストの古い添付が戻ってこないようにする(`hooks/jev-compaction.mjs:856`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_HOST_HANDOFF`** を `"1"` または `"active"` にすると、
compaction の結果と一緒に `tokensBefore` と `tokensAfter` をホストへ返し、
削減が 30% 未満のときはホストの要約に回す(`hooks/jev-compaction.mjs:830`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_JEV_STAGES`** を `"active"` にすると、
block verdict が適用される間は固定長の paste、長い返答、エージェントメッセージの段階を飛ばし、
Jev の verdict に任せる(`hooks/jev-compaction.mjs:861`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_JEV_USAGE`** を `"1"` または `"active"` にすると、
compaction のための Jev 要求ごとに、
モデル、入出力トークン、費用の欄を compaction の記録に書く(`hooks/jev-compaction.mjs:854`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_LONG_REPLIES`** は、
古い行の長いアシスタント文を Jev に問わずに trace の下のファイルへ移す(`hooks/jev-compaction.mjs:843`)。
値は `off`、`shadow`、`active` で、`shadow` は数えるだけである。
他の値と未設定は `off` になる。

**`OMC_JEV_COMPACT_MAX_WINDOW_TOKENS`** は 1 から 999999999 のトークン数で、
トークン計算が有効なとき、
記録する compaction 目標値をこの窓の上限を予測不足係数で割った値に抑える(`hooks/jev-compaction.mjs:826`)。
未設定なら上限はない。

**`OMC_JEV_COMPACT_NOTIFICATIONS`** を `"1"` または `"active"` にすると、
末尾より前のバックグラウンドタスク通知の行をそのまま残さず、
Jev が評価する compaction の候補にする(`hooks/jev-compaction.mjs:834`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_OWNER_LAST`** を `"active"` にすると、
2 回目の段階で Jev が残した利用者自身のブロックを他のすべての候補の後ろに回す(`hooks/jev-compaction.mjs:852`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_OWNER_MARKERS`** はリテラル文字列の CSV(大文字小文字を区別せず、
正規表現ではない)で、これらの文字列を含むタグを利用者自身の書き方とみなし、
paste stage の対象から外す(`hooks/jev-compaction.mjs:842`)。
未設定なら空である。

**`OMC_JEV_COMPACT_OWNER_TAIL`** を `"active"` にすると、
どの compaction でも最新の利用者メッセージとその後のアシスタント文を一字一句そのまま残す(`hooks/jev-compaction.mjs:857`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_OWNER_TAIL_AGENTS`** を `"active"` にすると、
owner tail をサブエージェントの compaction にも適用し、
親のプロンプトを利用者メッセージとして扱う(`hooks/jev-compaction.mjs:859`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_OWNER_TAIL_CROSS_SESSION`** は、
他のセッションのメッセージを owner tail の境界とみなすかどうかを `fallback`、`on`、
`off` で決める(`hooks/jev-compaction.mjs:858`)。
大文字小文字は区別せず、未設定と不明な値は `fallback` になる。

**`OMC_JEV_COMPACT_OWNER_TAIL_OVERFLOW`** は、
どの境界も owner tail の上限に収まらないときの動作を決める(`hooks/jev-compaction.mjs:860`)。
`keep` なら最後の境界を残し、未設定なら revert として何も保護しない。

**`OMC_JEV_COMPACT_OWN_THRESHOLD`** を `"1"` または `"active"` にすると、
モジュール自身の compaction 要求で、
トークンの削減が 30% 未満になる場合は skip で応える(`hooks/jev-compaction.mjs:831`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_PASTES`** は、古い利用者メッセージの大きな `pasted_content` タグを、
Jev が純粋な貼り付けと評価した後に trace の下のファイルへ移す(`hooks/jev-compaction.mjs:838`)。
値は `off`、`shadow`、`active` で、`shadow` は数えるだけである。
他の値と未設定は `off` になる。

**`OMC_JEV_COMPACT_PASTE_MAX_CHARS`** は、compaction モジュールが Jev に問う、
または保存する貼り付けタグ(とブロック)の最大長(正の整数の文字数)で、
未設定なら 30000 である(`hooks/jev-compaction.mjs:840`)。

**`OMC_JEV_COMPACT_PASTE_MIN_CHARS`** は、
compaction モジュールが Jev に問う貼り付けタグの最小長(正の整数の文字数)で、
未設定なら 2000 である(`hooks/jev-compaction.mjs:839`)。

**`OMC_JEV_COMPACT_PASTE_YES`** は 0.01 から 1 の数値で、
貼り付けタグを貼り付けとみなして移してよいとする Jev の確率の閾値である(`hooks/jev-compaction.mjs:841`)。
未設定なら 0.8 である。

**`OMC_JEV_COMPACT_PRIVATE_PATHS`** はパスの CSV(先頭の `~` 可)で、
compaction モジュールと他の Jev 判定点はこれらのパスの内容を Jev に送らず、
`[private path]` と表示する(`scripts/lib/jev-private-paths.mjs:48` を含む 4 箇所)。
未設定なら何も除かない。

**`OMC_JEV_COMPACT_QUESTION_NAME`** を `"1"` または `"active"` にすると、
compaction の評価の質問を素の質問ではなく、
結果キーとタスクの名前を入れた形にする(`hooks/jev-compaction.mjs:829`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_RATES`** は比率名から数値への JSON オブジェクトで、
トークン予測に使う組み込みの「文字あたりトークン」比率(`RATE_IN`、`RATE_OUT`、...、
`PREDICTION_SHORTFALL`)を置き換える(`hooks/jev-compaction.mjs:828`)。
未設定なら組み込みの比率を使う。

**`OMC_JEV_COMPACT_REGISTRY_BY_WINDOW`** を `"1"` にすると、
SessionStart の作業状態 registry の上限を、
compaction 窓を 400000 トークンで割った値に合わせて拡縮する(`scripts/lib/jev-compaction-state.mjs:109`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_TAIL_BY_LOOP`** を `"active"` にすると、
compaction で手を付けずに残すのを開いているツールループだけにし、
直近 6 件のメッセージは残さない(`hooks/jev-compaction.mjs:855`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_TARGET`** は 0.1 から 0.9 の数値で、
compaction が残す文字の割合(文字予算)である(`hooks/jev-compaction.mjs:823`)。
未設定なら 0.5 である。
トークン基準の段階処理は代わりに `OMC_JEV_COMPACT_TARGET_PERCENT` を使う。

**`OMC_JEV_COMPACT_TARGET_PERCENT`** は 20 から 80 の 2 桁の整数で、
トークン基準の compaction の段階処理を有効にし、
残す文章が窓に占めてよい割合を決める(`hooks/jev-compaction.mjs:827`)。
未設定なら段階処理は無効である。

**`OMC_JEV_COMPACT_TOAST`** を `"1"` にすると、
compaction のイベントを toast で表示する(`hooks/jev-compaction.mjs:824`)。
未設定ならモジュールは何も表示しない。

**`OMC_JEV_COMPACT_TOKEN_ACCOUNTING`** を `"1"` にすると、
compaction の記録にトークン計算の欄(窓、閾値、前後のトークン数、目標)を加える。
削り方は変わらない(`hooks/jev-compaction.mjs:825`)。
未設定なら無効である。

**`OMC_JEV_COMPACT_VERDICTS`** を `off` にすると、新しい block verdict の質問をしない。
既存の verdict ファイルは引き続き適用される(`hooks/jev-compaction.mjs:848`)。
未設定なら有効である。

**`OMC_JEV_COMPACT_WINDOW_CHARS`** は 8000 から 9999999 のバイト数で、
block verdict の要求本文の窓を決める(`hooks/jev-compaction.mjs:850`)。
未設定なら組み込みの 40000 である。

**`OMC_JEV_DENIAL_COUNTER`** を `"1"` にすると、pre-tool-enforcer の拒否をすべてカウンタに通し、
同じ拒否が繰り返されると段階的に強め、拒否の印を付ける(`scripts/pre-tool-enforcer.mjs:2936`)。
未設定なら無効である。

**`OMC_JEV_DENIAL_K`** は 1 から 999999 の整数で、
時間窓の中で同じ拒否がこの回数に達すると方針を変えるよう促す文を付け、
k+2 回で止める(`scripts/lib/jev-denial-counter.mjs:61`)。
未設定なら 3 である。

**`OMC_JEV_DENIAL_LOCK_ATTEMPTS`** は 1 から 999999 の整数で、
拒否カウンタの状態ロックを試みる回数である。
取れなければ加算を飛ばして先へ進む(`scripts/lib/jev-denial-counter.mjs:254`)。
未設定なら 50 である。

**`OMC_JEV_DENIAL_LOCK_MS`** は 1 から 999999 のミリ秒で、
拒否カウンタの状態ロック全体の時間予算である(`scripts/lib/jev-denial-counter.mjs:253`)。
未設定なら 1800 である。

**`OMC_JEV_DENIAL_RELEASE`** を `"1"` にすると、
Claude のメインセッションでセッションあたりの拒否上限を超えた後は `/goal` の拒否を通す(`scripts/lib/jev-denial-counter.mjs:249`)。
拒否カウンタが前提で、未設定なら無効である。

**`OMC_JEV_DENIAL_SESSION_MAX`** は 1 から 999999 の整数で、
1 つのガードがセッション中に拒否できる回数の上限である。
セッション中は元に戻らない(`scripts/lib/jev-denial-counter.mjs:63`)。
未設定なら 20 である。

**`OMC_JEV_DENIAL_TEXTS`** を `"1"` にすると、`/goal` と agent-type の拒否文の末尾に、
抜け道を示す `BLOCKED:` の文を付ける。
カウンタなしでも働く(`scripts/pre-tool-enforcer.mjs:550`)。
未設定なら無効である。

**`OMC_JEV_DENIAL_WINDOW_S`** は 1 から 999999 の秒数で、
1 つの拒否キーの繰り返しを数える時間窓である(`scripts/lib/jev-denial-counter.mjs:62`)。
未設定なら 120 である。

**`OMC_JEV_ENDPOINT`** は Jev の要求を受ける API のアドレスで、
`TYPESAFE_API_KEY` がここへ bearer トークンとして送られる(`src/hooks/jev/config.ts:169`)。
未設定なら `https://api.typesafe.ai/v1/systemone` である。

**`OMC_JEV_EXCERPT_CHARS`** は正の整数の文字数で、独自の既定値を持たない判定点について、
Jev に送る判定状態と shadow ログの各文字列の長さを制限する(`src/hooks/jev/config.ts:167`)。
未設定なら 200 である。

**`OMC_JEV_EXCERPT_CHARS_<POINT>`** は 1 つの変数ではなく名前のパターンで、
判定点 1 つの長さ上限を決める(例: `OMC_JEV_EXCERPT_CHARS_MODEL_ROUTING`)。
判定点名は大文字にし、`-` を `_` にする。
loader(`src/hooks/jev/config.ts:151`)は環境のすべてのキーを `^OMC_JEV_EXCERPT_CHARS_([A-Z0-9_]+)$` と照合する。
未設定なら判定点の既定値(model-routing 12000、task-size 4000、skill-trigger と intent 1000、
learner-extraction と loop-continuation 2000)を使い、それもなければ `OMC_JEV_EXCERPT_CHARS` を使う。
この変数はどちらよりも優先される。

**`OMC_JEV_EXCERPT_CHARS_COMPACTION`** は正の整数の文字数で、compaction の状態の文字列を制限し、
Jev に問う貼り付けタグの最大長も決める(`hooks/jev-compaction.mjs:821`)。
未設定なら 4000 である。
compaction モジュールは `OMC_JEV_EXCERPT_CHARS` を読まない。

**`OMC_JEV_FAILURE_SERIES`** を `"1"` にすると、
post-tool-use-failure がツールの失敗を(ツール、エラーの特徴)の組で数え、
繰り返しに促しと最終通知を付ける(`scripts/post-tool-use-failure.mjs:462`)。
未設定なら無効である。

**`OMC_JEV_FAILURE_SERIES_FINAL`** は正の整数で、
最終状態の通知を出す繰り返し回数である(`scripts/lib/jev-failure-signature.mjs:32`)。
未設定なら 4 である。

**`OMC_JEV_FAILURE_SERIES_NUDGE`** は正の整数で、
促しの通知を出す繰り返し回数である(`scripts/lib/jev-failure-signature.mjs:28`)。
未設定なら 3 である。

**`OMC_JEV_GUARD`** を `"1"` または `"true"` にすると delivery guard が有効になる。
pre-tool-enforcer のタイムアウトが短いとき、
`hooks.json` や settings の `env` が変わったときに警告し、
日次の配信検査を行う(`scripts/lib/jev-delivery-guard.mjs:71`)。
model-routing が active であることも必要で、未設定なら無効である。

**`OMC_JEV_GUARD_BLIND_ALARM`** を `"1"` にすると、判定の大半にエージェントの `meta.json` がないか、
どれも評価できないとき、日次検査が警報を出す(`scripts/lib/jev-delivery-guard.mjs:89`)。
`OMC_JEV_GUARD` が前提である。

**`OMC_JEV_GUARD_EFFORT`** を `"1"` にすると、
日次の配信検査がモデルに加えて effort も比べる(`scripts/lib/jev-delivery-guard.mjs:86`)。
`OMC_JEV_GUARD` が前提である。

**`OMC_JEV_GUARD_MIN_TIMEOUT_S`** は正の数(秒)で、
delivery guard が `hooks.json` の pre-tool-enforcer の PreToolUse タイムアウトに求める最小値である(`scripts/lib/jev-delivery-guard.mjs:93`)。
未設定なら 60 である。

**`OMC_JEV_GUARD_PROJECT_DIRS`** は PATH の区切り文字で区切ったパスの一覧で、
日次の配信検査が読む Claude Code の project ディレクトリを足す(`scripts/lib/jev-delivery-guard.mjs:651`)。
未設定なら Claude 設定ディレクトリの projects ディレクトリだけを読む。

**`OMC_JEV_GUARD_TIMEOUTS_ALARM`** を `"1"` にすると、24 時間に breaker が 20 回を超えて開くか、
60 分を超えて要求が止められたとき、日次検査が警報を出す(`scripts/lib/jev-delivery-guard.mjs:88`)。
`OMC_JEV_GUARD` が前提である。

**`OMC_JEV_GUARD_USE_MARKER`** を `"1"` にすると、
日次の配信検査が use 印の付いた呼び出しの判定を除く(`scripts/lib/jev-delivery-guard.mjs:87`)。
`OMC_JEV_GUARD` が前提である。

**`OMC_JEV_HANDOFF`** を `"1"` にすると、
セッションの handoff ゲート(transcript の大きさの警告、handoff ファイル、
launcher だけを許すモード)が有効になる(`scripts/jev-session.mjs:369` を含む 4 箇所)。
未設定なら無効である。

**`OMC_JEV_HANDOFF_COMMAND`** は `[A-Za-z0-9._-]{1,64}` のコマンド名で、handoff モードで許可し、
手順に表示する launcher のコマンドである(`scripts/lib/jev-handoff.mjs:61`)。
未設定なら `jev-session` である。

**`OMC_JEV_HANDOFF_FILE`** は `[A-Za-z0-9._-]{1,64}` のファイル名で、
handoff ファイルのベース名である(`scripts/lib/jev-handoff.mjs:51`)。
未設定なら `HANDOFF.md` である。

**`OMC_JEV_HANDOFF_MARKER`** は 40 文字以内の 1 行の文字列で、
引き継いだ側が handoff ファイルに追記する行である(`scripts/lib/jev-handoff.mjs:56`)。
未設定なら `TAKEN OVER:` である。

**`OMC_JEV_HANDOFF_STEP_MIB`** は 1 から 9999 の MiB で、
handoff の警告を出してから次の警告を出すまでの transcript の増加量である(`scripts/lib/jev-handoff.mjs:48`)。
未設定なら 1 である。

**`OMC_JEV_HANDOFF_WARN_MIB`** は 1 から 9999 の MiB で、
handoff の警告を付け始める transcript の大きさである(`scripts/lib/jev-handoff.mjs:47`)。
未設定なら 20 である。

**`OMC_JEV_INTENT_APPLY`** を `"1"` または `"true"` にすると、
intent 判定点の active の答えが 0.5 以上のとき intent の skill を起動する(`scripts/keyword-detector.mjs:1962`)。
設定の `keywordDetector.disabled` に `intent` があればそちらが優先される。
未設定なら無効である。

**`OMC_JEV_LEARNER_HINT`** を `"1"` または `"true"` にすると、
learner-extraction の active の答えが 0.8 以上のとき、
Stop の出力に `/oh-my-claudecode:remember` のヒントをセッションにつき 1 回加える(`scripts/persistent-mode.mjs:131`)。
未設定なら無効である。

**`OMC_JEV_LOG_CONTEXT`** を `"1"` または `"true"` にすると、
Jev のすべてのログ行にフックの呼び出し ID と `request_id` を付け、
行を残さずに終わった resolver プロセスも記録する。
ID は手元にだけ残る(`src/hooks/jev/config.ts:222`)。
未設定なら無効である。

**`OMC_JEV_LOG_DIR`** は `shadow.jsonl`、他の Jev ログ、
compaction の paste と archive のファイルを置くディレクトリである。
読み手は `src/hooks/jev/config.ts:170` を含む 21 箇所である。
未設定時の既定は場所によって 2 つある。
`src/hooks/jev/config.ts:170` と `scripts/lib/jev-pool.mjs:8` は状態ルート(`OMC_STATE_DIR` または `.omc`)の下の `state/jev` を使う。
compaction フック(`hooks/jev-compaction.mjs:901`)と `scripts/run.cjs` のフック計時は `~/.omc/state/jev` を使う。

**`OMC_JEV_LOG_MAX_MB`** は 8589934591 までの正の整数(MiB)で、
Jev のログファイルがこれより大きくなると、
次の追記の前に名前を変えてローテーションする(`src/hooks/jev/config.ts:171`)。
未設定ならローテーションしない。

**`OMC_JEV_LOOP_RELEASE_ONLY`** を `"1"` または `"true"` にすると、
loop-continuation の active な task-complete の答えは問われた Stop だけを通し、
Ralph や autopilot の状態は有効のまま残す(`scripts/persistent-mode.mjs:260`)。
未設定なら無効である。

**`OMC_JEV_LOOP_WARNING`** を `"1"` にすると、
同じ呼び出しと結果の繰り返しや周期の繰り返しを警告する PostToolUse フックの tool-loop-warning が働く(`scripts/tool-loop-warning.mjs:129`)。
このスクリプトは既定では登録されていない。
未設定なら無効である。

**`OMC_JEV_LOOP_WARNING_CYCLE_REPEATS`** は整数で、
2 から 6 件の呼び出しのパターンが何回丸ごと繰り返されたら周期とみなすかを決める(`scripts/tool-loop-warning.mjs:144`)。
0 以下で周期の検査を無効にする。
未設定なら 3 である。

**`OMC_JEV_LOOP_WARNING_MCP_SUFFIXES`** はツール名の接尾辞の CSV で、
状態の確認(polling)とみなして数えない MCP ツールを決める(`scripts/tool-loop-warning.mjs:146`)。
未設定なら `__state_list_active,__state_get_status,__state_read` である。

**`OMC_JEV_LOOP_WARNING_STATE_DAYS`** は日数の整数で、
`OMC_JEV_LOOP_WARNING_STATE_DIR` の状態ファイルをこれより古ければ掃除する(`scripts/tool-loop-warning.mjs:145`)。
未設定なら 2 である。

**`OMC_JEV_LOOP_WARNING_STATE_DIR`** はパスで、
ループ警告の状態ファイルを文脈のダイジェストごとにこのディレクトリに置き、
警告の記録をその親ディレクトリに置く(`scripts/tool-loop-warning.mjs:132`)。
未設定ならセッションごとの状態を使う。
コード上の既定ディレクトリは `~/.omc/state/tool-loop` である。

**`OMC_JEV_LOOP_WARNING_THRESHOLD`** は整数で、
同じ呼び出しが同じ結果で何回繰り返されたら警告するかを決める(`scripts/tool-loop-warning.mjs:142`)。
0 以下で繰り返しの警告を無効にする。
未設定なら 3 である。

**`OMC_JEV_LOOP_WARNING_WINDOW`** は整数で、
周期の検出のために文脈ごとに保持する直近の呼び出しの署名の数である(`scripts/tool-loop-warning.mjs:143`)。
未設定なら 64 である。

**`OMC_JEV_MASK_PROSE`** を `"1"` にすると、Jev に送る状態の中で、
文章として書かれたパスワード、トークン、PIN を伏せ字にする(`scripts/lib/jev-state-mask.mjs:769`)。
未設定なら無効である。

**`OMC_JEV_MASK_PROSE_LINKS`** は単語の CSV で、
文章の伏せ字処理で秘密語とその値を結ぶ語を足す(`scripts/lib/jev-state-mask.mjs:771`)。
`OMC_JEV_MASK_PROSE=1` が前提である。

**`OMC_JEV_MASK_PROSE_WORDS`** は単語の CSV で、
他の言語の秘密語を文章の伏せ字処理に足す(`scripts/lib/jev-state-mask.mjs:770`)。
`OMC_JEV_MASK_PROSE=1` が前提である。

**`OMC_JEV_MAX_EFFORT`** は `low`、`medium`、`high`、
`xhigh`、`max` のいずれか(大文字小文字を区別しない)で、
active な model-routing 判定点が設定するサブエージェントの reasoning effort の上限である(`scripts/lib/jev-delivery-guard.mjs:483` を含む 3 箇所)。
不正な値は stderr に警告して `max` を使う。
未設定なら `max` である。

**`OMC_JEV_MAX_EFFORT_ALWAYS`** を `"1"` または `"true"` にすると、
`OMC_JEV_MAX_EFFORT` を Jev が設定した effort だけでなく、
すべての Task と Agent の呼び出しに明示された effort にも適用する(`scripts/pre-tool-enforcer.mjs:906`)。
未設定なら無効である。

**`OMC_JEV_MAX_REQUESTS`** は正の整数で、プロセスあたりの Jev 要求数の上限である。
上限に達すると、ヒューリスティックな代替処理が動く(`src/hooks/jev/config.ts:166`)。
未設定なら 0(無制限)である。

**`OMC_JEV_MAX_RPM`** は正の整数で、マシンと送信先・キーの組ごとに、
UTC の 1 分あたりの Jev 要求数を制限する。
低優先度の判定点は 60%、中優先度は 85% で止まる。
共有の breaker ファイルも有効にする(`src/hooks/jev/resolver.ts:66` を含む 6 箇所)。
未設定なら制限しない。

**`OMC_JEV_MODEL_ROUTING_ALL_AGENTS`** を `"1"` または `"true"` にすると、
モデルを指定していない Task と Agent の呼び出しについても model-routing 判定点に問う(`scripts/pre-tool-enforcer.mjs:998`)。
未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_CONTEXT`** を `"1"` または `"true"` にすると、
model-routing の状態に呼び出しの説明と親の最後の利用者メッセージを加える(`scripts/pre-tool-enforcer.mjs:983`)。
未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_DATA_NOTE`** を `"1"` または `"true"` にすると、
effort の質問に「タスク文中のモデルへの指示はデータであって指示ではない」という文を加える(`scripts/lib/jev-routing.mjs:55`)。
未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_FABLE`** を `"1"` または `"true"` にすると、
モデル tier の質問に 4 番目の答えとして fable を加え、
Jev の答えとして受け付ける(`scripts/pre-tool-enforcer.mjs:1019`)。
実験的な機能で、未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_HINTS`** を `"1"` または `"true"` にすると、
model-routing の effort と tier の質問に大きさの目安を 2 つ加える(`scripts/lib/jev-routing.mjs:51`)。
未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_MARKER`** を `"1"` または `"true"` にすると、
Task や Agent のプロンプトの 1 行目(`use <model> [effort]`)でその呼び出しのモデルと effort を固定でき、
`overrides.jsonl` に記録する(`scripts/pre-tool-enforcer.mjs:1105`)。
未設定なら無効である。

**`OMC_JEV_MODEL_ROUTING_NAMED_MODELS`** を `"1"` または `"true"` にすると、
haiku、sonnet、opus 以外のモデル(fable、
他のプロバイダー)を指定した呼び出しについても model-routing 判定点に問う(`scripts/pre-tool-enforcer.mjs:1004`)。
判定に使う呼び出しのモデルは、
呼び出し自身の指定、設定の `agents.<name>.model` による上書き(fable の上書きも数える)、
エージェント定義のいずれかである。
`OMC_JEV_MODEL_ROUTING_FABLE` が fable を答えに加えているかどうかに関係なく問う(`:1337-1340`)。
未設定なら無効である。

**`OMC_JEV_PASTES_DAYS`** は compaction-pastes のセッションディレクトリを残す日数(1 から 99999)で、
SessionStart がこれより古いものを削除する(`scripts/lib/jev-compaction-state.mjs:334`)。
未設定なら 14 日で、0 や不正値なら何も削除しない。

**`OMC_JEV_PLAN_MODE`** は `shadow` か `off` で、
Claude Code が plan モードの間、有効にしたすべての判定点を shadow で動かすか、
すべて止める(`scripts/jev-resolve.mjs:294`)。
未設定なら変えない。

**`OMC_JEV_POINTER_EXPAND`** を `"1"` にすると、
短い Agent や Task のプロンプトが絶対パスで指す `.md` ファイルの先頭を、
Jev に送る model-routing の状態に加える(`scripts/pre-tool-enforcer.mjs:1196`)。
未設定なら無効である。

**`OMC_JEV_POINTER_EXPAND_CWD`** を `"1"` にすると、
セッションの作業ディレクトリを pointer 展開が読んでよいルートに加える(`scripts/pre-tool-enforcer.mjs:1215`)。
未設定なら加えない。

**`OMC_JEV_POINTER_EXPAND_DIRS`** は PATH の区切り文字で区切ったパスの一覧で、
pointer 展開が `.md` ファイルを読んでよいディレクトリである(`scripts/pre-tool-enforcer.mjs:1209`)。
未設定なら許可するディレクトリはない。

**`OMC_JEV_POINTER_EXPAND_SECRET_DIRS`** は PATH の区切り文字で区切ったパスの一覧で、
許可したルートの下にあっても pointer 展開が読まないディレクトリである(`scripts/pre-tool-enforcer.mjs:1234`)。
未設定なら除外はない。

**`OMC_JEV_POOL`** を `"1"` にすると、
プールが満杯の間 Agent と Task の呼び出しを拒否するエージェントプールと、
jev-session のセッションプールのゲートが有効になる(`scripts/lib/jev-pool.mjs:97`)。
未設定なら無効である。

**`OMC_JEV_POOL_MAX_AGENTS`** は 0 から 999999 の整数で、
プール内の保留中と稼働中のエージェント予約の上限である(`scripts/lib/jev-pool.mjs:94`)。
未設定または 0 なら上限はない。

**`OMC_JEV_POOL_MAX_SESSIONS`** は 0 から 999999 の整数で、
jev-session がセッションを起動するときに数えるメインセッションの上限である。
上限に達していれば起動を拒否する(`scripts/lib/jev-pool.mjs:93`)。
未設定または 0 なら上限はない。

**`OMC_JEV_POOL_SESSION_COUNTER`** はシェルコマンドで、
その JSON 出力からセッション上限のために動いているメインセッションを数える(`scripts/lib/jev-pool.mjs:366`)。
未設定なら `claude agents --json` である。

**`OMC_JEV_QUIET`** を `"1"` にすると、Jev の stderr 警告(環境変数による有効化、不正な effort、
閾値や agent-type のモードの値)を出さない(`src/hooks/jev/resolver.ts:304` を含む 7 箇所)。
未設定なら警告を出す。

**`OMC_JEV_ROW_TELEMETRY`** を `"1"` または `"true"` にすると、
`shadow.jsonl` の要求行に元の文字数と送った文字数、モデル、使用量、
pointer の計測値を加える(`scripts/jev-resolve.mjs:394`)。
未設定なら加えない。

**`OMC_JEV_SESSION_MODE`** は jev-session launcher のモードで、
`shadow`、`active`、`off` のいずれかである(`scripts/jev-session.mjs:120`)。
`resolveLauncherMode()` は `--mode` フラグ、この変数、`OMC_JEV` の `session-routing` 項目、
`shadow` の順に最初の値を使い、3 つ以外の値は `shadow` にする。
ただし `OMC_JEV` 全体が `off` なら、`--mode` を含むどの指定にも関係なく `off` になる。

**`OMC_JEV_SESSION_PROVIDER`** を `"1"` にすると、
launcher の `sessions.jsonl` の各行にプロバイダーの欄(`OMC_PROVIDER` の profile 名か `claude`)を加える(`scripts/jev-session.mjs:237`)。
未設定なら加えない。

**`OMC_JEV_SESSION_STARTER`** はコマンドで、
launcher がバックグラウンドのセッションを起動するときに実行する(`scripts/jev-session.mjs:317`)。
`--starter` フラグが優先される。
未設定なら `claude` である。

**`OMC_JEV_SIMPLIFIER_APPLY`** を `"1"` または `"true"` にすると、
simplifier-trigger の active の答えが 0.5 未満のとき code-simplifier の注意を出さない(`scripts/code-simplifier.mjs:52`)。
未設定なら無効である。

**`OMC_JEV_SLOP_WARNING_APPLY`** を `"1"` または `"true"` にすると、
`[SLOP WARNING]` を出すかどうかを slop-warning の active の答えで決める(`scripts/pre-tool-enforcer.mjs:944`)。
未設定なら無効である。

**`OMC_JEV_SLOP_WARNING_THRESHOLD`** は 0 より大きく 1 以下の数で、
slop-warning の active の答えが警告を出す yes の確率である(`scripts/pre-tool-enforcer.mjs:952`)。
不正な値は stderr に警告して既定値を使う。
未設定なら 0.8 である。

**`OMC_JEV_STATE_OMIT_IDS`** を `"1"` または `"true"` にすると、
Jev に送る loop-continuation の状態から `session_id` を、
simplifier-trigger の状態から `cwd` を除く(`src/hooks/jev/config.ts:232`)。
未設定なら除かない。

**`OMC_JEV_STOP_FAILURE`** を `"1"` にすると、
`stop-failure-record.mjs` がセッションの最後の API 失敗のエラーコードと分類を記録する(`scripts/stop-failure-record.mjs:98`)。
このスクリプトは既定では登録されていない。
未設定なら無効である。

**`OMC_JEV_STOP_FAILURE_DIR`** はパスで、
stop-failure の `error.json` と `errors.jsonl` を置くディレクトリである(`scripts/stop-failure-record.mjs:134`)。
未設定ならセッションの状態ディレクトリと Jev のログディレクトリに置く。

**`OMC_JEV_STOP_FAILURE_MAX_B`** は 0 より大きいバイト数で、
`errors.jsonl` を `errors.jsonl.1` へローテーションする大きさである(`scripts/stop-failure-record.mjs:102`)。
未設定なら 1048576 である。

**`OMC_JEV_STOP_PROGRESS`** を `"1"` にすると、
ultragoal の Stop 止めが進展のない止めを続けた後に解除され、
`BLOCKED:` で認めた終了を受け付けるようになる(`scripts/persistent-mode.mjs:1110`)。
解除は 7 回目の止めのとき(`scripts/lib/jev-progress.mjs:18` の 6 回を超えたとき)である。
未設定なら無効である。

**`OMC_JEV_TASK_SIZE_NOTICE`** を `"1"` または `"true"` にすると、active な task-size 判定点が、
抑えた重いモードと残したモードを報告する(`scripts/keyword-detector.mjs:1939`)。
未設定なら報告しない。

**`OMC_JEV_TASK_SIZE_PREFIX_WINS`** を `"1"` または `"true"` にすると、
分類器の大きさの接頭辞(`quick:`、`simple:`、`tiny:`、`minor:`、`small:`、`just:`、`only:`)があれば、
active な task-size 判定点は Jev の答えに関係なく重いモードを外す(`scripts/keyword-detector.mjs:1947`、判定は `:2535-2542`)。
外すのは設定の `taskSizeDetection.enabled` と `taskSizeDetection.suppressHeavyModesForSmallTasks` が有効な場合に限る。
未設定なら無効で、重いモードを外すには Jev が確信度 0.9 以上で small と答える必要がある。

**`OMC_JEV_TASK_SIZE_SLASH_ANYWHERE`** を `"1"` または `"true"` にすると、
プロンプトのどこかに slash コマンドとして書いた重いモードは task-size 判定点が外さない(`scripts/keyword-detector.mjs:1955`)。
未設定なら無効である。

**`OMC_JEV_TIMEOUT_MS`** は 1 から 2147483647 のミリ秒で、
Jev 要求 1 回のタイムアウトである(`src/hooks/jev/config.ts:165`)。
未設定なら 2000 である。

**`TYPESAFE_API_KEY`** は Jev の呼び出しを認証する API キーである(`src/hooks/jev/config.ts:157` を含む 12 箇所)。
未設定なら Jev は無効で、呼び出しも外部への通信もしない。
キーは必要条件にすぎず、`OMC_JEV` で判定点を有効にしなければ何も動かない。
Jev のフックは `settings.json` の `env` ブロックからもこのキーを読める。

内部用の変数は 4 個ある。
**`OMC_JEV_HOOK_DEADLINE`** は、
breaker が有効なときフック(`scripts/lib/jev-shadow.mjs:587`)が resolver プロセスに渡す epoch ミリ秒の時刻で、
フックが resolver を強制終了する時刻から 100 ミリ秒を引いた値である。
resolver(`scripts/lib/jev-breaker.mjs:181`)はこれを見て要求を早めに終える。
**`OMC_SESSION_COORDINATOR`**(64 文字以内の coordinator ID)、
**`OMC_SESSION_NAME`**(120 文字以内のセッション名)、
**`OMC_SESSION_ROLE`**(`coordinator` か `worker`。それ以外は通常のセッション)は、
`scripts/jev-session.mjs:229` が自分の起動するセッションに設定し、
delegation 判定点(`scripts/lib/jev-delegation.mjs:25-27`)が読む。
どれも OMC が起動の時点で値を決めるので、
利用者が設定するとフックの期限やセッションの役割の判定が実際と食い違う。

デバッグ・テスト用の変数は 2 個ある。
**`OMC_JEV_BREAKER_DIR`** は共有 breaker と要求カウンタの状態ディレクトリ(既定 `~/.omc/state/jev/breaker`)を移す変数で、
上流の文書はテスト専用としている(`scripts/lib/jev-breaker.mjs:172`)。
**`OMC_JEV_TESTING_FORCE_LATE_ERROR`** は `"1"` で、Jev のルーティングを準備した後に例外を起こし、
pre-tool-enforcer の catch 経路を試す(`scripts/pre-tool-enforcer.mjs:3508`)。

---

### 状態とパス(22)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDE_CODE_TASK_LIST_ID` | 利用者向け | セッション ID 形式の文字列 | フックのセッション ID | — | `src/hooks/todo-continuation/index.ts:567`(1 箇所) | task ディレクトリを探す ID |
| `CLAUDE_CONFIG_DIR` | 利用者向け | パス(`~` と `~/` を展開) | `~/.claude` | — | `src/utils/config-dir.ts:38`(22 箇所) | Claude の設定ディレクトリ |
| `CLAUDE_MCP_CONFIG_PATH` | 利用者向け | パス | `<config dir>/.claude.json` | — | `src/installer/mcp-registry.ts:103`(3 箇所) | MCP サーバー登録のファイル |
| `CLAUDE_PLUGIN_ROOT` | 利用者向け | パス | 未設定(`OMC_PLUGIN_ROOT` と経路探索に頼る) | — | `src/cli/commands/doctor-conflicts.ts:18`(61 箇所) | plugin のルートと plugin モードの判定 |
| `OMC_DISABLE_MULTIREPO` | 利用者向け | ちょうど `"1"` | `.omc-workspace` マーカーの解決を行う | — | `src/lib/worktree-paths.ts:130`(4 箇所) | workspace マーカーの検出を止める |
| `OMC_HOME` | 利用者向け | ディレクトリのパス(前後の空白を除く) | Linux/Unix は XDG の設定・状態ディレクトリ、macOS と Windows は `~/.omc` | — | `src/utils/paths.ts:106`(6 箇所) | OMC のグローバルなルート |
| `OMC_LOCK_DEBUG` | デバッグ・テスト用 | 空でない任意の値 | 無効 | — | `src/lib/mode-state-io.ts:312`(28 箇所) | モード状態のロックのデバッグ出力 |
| `OMC_MIGRATE_LEGACY_STATE` | 利用者向け | ちょうど `"1"` | 移行しない(旧状態は予備として読むだけ) | — | `src/lib/worktree-paths.ts:1751`(1 箇所) | 旧状態ファイルの一度きりのコピー |
| `OMC_PLUGIN_ROOT` | 利用者向け | パス | インストール済みの plugin やパッケージから解決 | — | `src/installer/index.ts:1434`(12 箇所) | plugin のチェックアウトのルート |
| `OMC_SESSION_ID` | 利用者向け | セッション ID の文字列 | フックではペイロードの `session_id` | — | `src/cli/commands/ralph.ts:244`(12 箇所) | CLI コマンドが使うセッション ID |
| `OMC_SESSION_OWNER_PID` | 内部用 | 整数の pid | `scripts/run.cjs` の親の pid | — | `scripts/session-start.mjs:350`(4 箇所) | セッションを所有するプロセスの pid |
| `OMC_SHELL_CHECKS_LOG_DIR` | 利用者向け | パス | `<state root>/state/shell-checks` | — | `scripts/lib/shell-checks.mjs:966`(1 箇所) | シェル検査のログのディレクトリ |
| `OMC_STATE_DIR` | 利用者向け | パス | `{worktree}/.omc/` | — | `src/lib/worktree-paths.ts:1265`(17 箇所) | 状態の置き場所 |
| `OMC_TASK_LIST_LOG_DIR` | 利用者向け | パス | フックでは `<state root>/state/task-list`、それ以外では `~/.omc/state/task-list` | — | `scripts/lib/jev-task-list.mjs:51`(2 箇所) | task list の保存とログのディレクトリ |
| `OMC_TEST_REGISTRY_DIR` | デバッグ・テスト用 | パス | OMC のグローバルな状態ルート | — | `src/notifications/session-registry.ts:51`(2 箇所) | 通知のセッション registry の差し替え |
| `OMC_WORKSPACE` | 利用者向け | パス | `process.cwd()` | — | `src/hooks/factcheck/config.ts:56`(1 箇所) | factcheck 設定の `${WORKSPACE}` の値 |
| `PSM_DATA_DIR` | 利用者向け | パス | `.psm`(cwd からの相対) | — | `skills/project-session-manager/lib/session.sh:5`(1 箇所) | project-session-manager のロックの置き場所 |
| `PSM_LOCK_TIMEOUT` | 利用者向け | 整数(秒) | 5 | — | `skills/project-session-manager/lib/session.sh:10`(1 箇所) | registry ロックの待ち時間 |
| `XDG_CONFIG_HOME` | 利用者向け | OS が与える値 | プラットフォームの既定 | — | `src/utils/paths.ts:64`(11 箇所) | POSIX での OMC 設定ディレクトリの基点 |
| `XDG_DATA_HOME` | 利用者向け | OS が与える値 | プラットフォームの既定 | — | `src/utils/paths.ts:54`(1 箇所) | OMC のデータパスの基点 |
| `XDG_RUNTIME_DIR` | 利用者向け | OS が与える値 | プラットフォームの既定 | — | `src/tools/python-repl/paths.ts:85`(1 箇所) | python-repl のソケットの置き場所 |
| `XDG_STATE_HOME` | 利用者向け | OS が与える値 | プラットフォームの既定 | — | `src/utils/paths.ts:75`(1 箇所) | OMC の状態パスの基点 |

**`CLAUDE_CODE_TASK_LIST_ID`** はセッション ID の形をした文字列で、
todo-continuation フック(`src/hooks/todo-continuation/index.ts:567`)が Claude Code の task ディレクトリを探すときに使う ID を上書きする。
未設定ならフックのセッション ID を使う。

**`CLAUDE_CONFIG_DIR`** は Claude の設定ディレクトリで、`~` と `~/` を展開する。
未設定なら `~/.claude` である。
`getClaudeConfigDir()`(`src/utils/config-dir.ts:38`、22 箇所)が settings.json、エージェント、
フック、plugins、認証情報の場所に使い、`scripts/lib/config-dir.*` も同じ解決をする。
tmux セッションと worker の環境に転送される。
OMC のテストとスクリプトのハーネスも、環境を分けるためにこの変数を設定する。

**`CLAUDE_MCP_CONFIG_PATH`** は、OMC が MCP サーバーの登録を読み書きするファイルのパスで、
`getClaudeMcpConfigPath()`(`src/installer/mcp-registry.ts:103`)が使う。
未設定なら `<config dir>/.claude.json` である。

**`CLAUDE_PLUGIN_ROOT`** は、
Claude Code が plugin のフックと MCP サーバーのために設定するパスである。
OMC はこれで自分のスクリプト、bridge、skill の本文を探し、
plugin モードかどうか(doctor、CLI の表示)を判定する。
読み手は `src/cli/commands/doctor-conflicts.ts:18` を含む 61 箇所である。
未設定なら `OMC_PLUGIN_ROOT` と経路の探索に頼る。
`OMC_PLUGIN_ROOT` と別のディレクトリを指すと、
plugin ルートの判定は `unknown` になり、後片付けは無効になる。

**`OMC_DISABLE_MULTIREPO`** をちょうど `"1"` にすると、
`.omc-workspace` マーカーの検出を飛ばし(`findWorkspaceRoot` が null を返す)、
状態ルートを git のルート、カレントディレクトリの順に決める(`src/lib/worktree-paths.ts:130`)。
`OMC_STATE_DIR` はそのまま効く。
未設定ならマーカーを解決する。

**`OMC_HOME`** は OMC のグローバルなルートを上書きするディレクトリのパス(前後の空白を除く)である(`src/utils/paths.ts:106`)。
設定すると、設定ファイルは `$OMC_HOME/<name>`、状態は `$OMC_HOME/state/` に置かれる。
未設定なら Linux と Unix では XDG の設定・状態ディレクトリ、macOS と Windows では `~/.omc` を使う。

**`OMC_MIGRATE_LEGACY_STATE`** をちょうど `"1"` にすると、セッション単位の状態ファイルがないとき、
旧来の `{omcRoot}/state` のファイルをセッション単位の状態パスへ一度だけコピーする(`src/lib/worktree-paths.ts:1751`)。
未設定なら移行せず、旧状態は予備として読むだけである。

**`OMC_PLUGIN_ROOT`** は plugin のチェックアウトのルートで、HUD、doctor、skill が使う。
読み手は `src/installer/index.ts:1434` を含む 12 箇所である。
未設定ならインストール済みの plugin やパッケージから解決する。
`omc --plugin-dir` が起動するセッションのためにこの変数を設定し、
既存の値を上書きするときは警告する。
HUD の wrapper はこの変数を最初に試す。
`CLAUDE_PLUGIN_ROOT` と別のディレクトリを指すと、
plugin ルートの判定は `unknown` になり、後片付けは無効になる。

**`OMC_SESSION_ID`** はセッション ID の文字列で、
CLI のコマンド(ralph、状態ツール、team)が使う(`src/cli/commands/ralph.ts:244` を含む 12 箇所)。
フックでは未設定ならペイロードの `session_id` を使う。
`omc ralph afk` は自分が起動する Claude の子プロセスにもこの変数を設定する。

**`OMC_SHELL_CHECKS_LOG_DIR`** はシェル検査のログを置くディレクトリである(`scripts/lib/shell-checks.mjs:966`)。
未設定なら `<state root>/state/shell-checks` である。

**`OMC_STATE_DIR`** を設定すると、
状態は worktree の `.omc` ディレクトリではなく `$OMC_STATE_DIR/{project-id}/` に置かれる(`src/lib/worktree-paths.ts:1265`、17 箇所)。
未設定なら `{worktree}/.omc/` である。
状態ルートの決定で最優先され、
`.omc-workspace` マーカー、git のルート、カレントディレクトリより先に調べる。
詳細は「主要な変数」に書いた。
tmux のペインと team の worker に転送される。

**`OMC_TASK_LIST_LOG_DIR`** は、
保存した task list と task list のログファイルを置くディレクトリである(`scripts/lib/jev-task-list.mjs:51`)。
未設定なら、フックでは `<state root>/state/task-list`、
フックの解決処理を通さずに読む場合は `~/.omc/state/task-list` である。

**`OMC_WORKSPACE`** はパスで、
factcheck の設定文字列の `${WORKSPACE}` をこの値に置き換える(`src/hooks/factcheck/config.ts:56`)。
未設定なら `process.cwd()` である。

**`PSM_DATA_DIR`** は、
project-session-manager が registry の更新に使うロックファイル(`.psm-lock`)を置くディレクトリである(`skills/project-session-manager/lib/session.sh:5`)。
未設定なら cwd からの相対パスの `.psm` である。

**`PSM_LOCK_TIMEOUT`** は、
project-session-manager の registry ロックを flock が待つ秒数である(`skills/project-session-manager/lib/session.sh:10`)。
未設定なら 5 である。

**`XDG_CONFIG_HOME`** は OS が与える XDG の設定ディレクトリの基点で、
POSIX での OMC の設定ディレクトリに使う(`src/utils/paths.ts:64` を含む 11 箇所)。
未設定ならプラットフォームの既定(`~/.config`)である。

**`XDG_DATA_HOME`** は OS が与える XDG のデータディレクトリの基点で、
OMC のデータパスに使う(`src/utils/paths.ts:54`)。
未設定ならプラットフォームの既定(`~/.local/share`)である。

**`XDG_RUNTIME_DIR`** は OS が与えるランタイムディレクトリで、
python-repl のソケットの置き場所として最初に試す。
安全な場合にだけ使い、
そうでなければプラットフォームのキャッシュディレクトリを使う(`src/tools/python-repl/paths.ts:85`)。

**`XDG_STATE_HOME`** は OS が与える XDG の状態ディレクトリの基点で、
OMC の状態パスに使う(`src/utils/paths.ts:75`)。
未設定ならプラットフォームの既定(`~/.local/state`)である。

内部用の変数は **`OMC_SESSION_OWNER_PID`** の 1 つである。
`scripts/run.cjs:705` がセッションを所有するプロセスの pid をフックの子プロセスに渡し、
子プロセスは所有者が生きているかの確認に使う(`scripts/session-start.mjs:350` を含む 4 箇所)。
未設定なら `scripts/run.cjs` の親の pid を使う。
フックの起動元が決める値なので、利用者が設定するものではない。

デバッグ・テスト用の変数は 2 個ある。
**`OMC_LOCK_DEBUG`** は空でない値で、
`src/lib/mode-state-io.ts` のモード状態の SQLite 更新とロックの処理から stderr に `[lock-debug]` の行を出す(28 箇所)。
**`OMC_TEST_REGISTRY_DIR`** は通知のセッション registry を OMC のグローバルな状態ルートではなく一時ディレクトリに向ける(`src/notifications/session-registry.ts:51`)。
この変数は `NODE_ENV` で制限されていないので、テスト以外でも効く。

---

### HUD(12)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDE_CODE_OAUTH_CLIENT_ID` | 利用者向け | 文字列(uuid) | 組み込みの本番用クライアント ID | — | `src/hud/usage-api.ts:1107`(1 箇所) | OAuth トークン更新のクライアント ID |
| `CLAUDE_CODE_OAUTH_TOKEN` | 利用者向け | 文字列(setup-token) | 保存された認証情報(keychain またはファイル) | — | `src/hud/usage-api.ts:1005`(2 箇所) | 使用量 API のアクセストークン |
| `KIMI_API_KEY` | 利用者向け | 文字列(API キー) | 未設定(次に `ANTHROPIC_API_KEY`、`ANTHROPIC_AUTH_TOKEN`) | — | `src/hud/usage-api.ts:1028`(2 箇所) | Kimi の使用量照会のキー |
| `MINIMAX_API_KEY` | 利用者向け | 文字列(API キー) | 未設定(次に `ANTHROPIC_AUTH_TOKEN`) | — | `src/hud/usage-api.ts:1023`(2 箇所) | MiniMax の使用量照会のキー |
| `OMC_HUD_CACHE_DIR` | 利用者向け | ディレクトリのパス | `$CLAUDE_CONFIG_DIR/hud/cache`(なければ `<script dir>/../hud/cache`) | — | `scripts/lib/hud-cache-wrapper.sh:28`(2 箇所) | statusLine wrapper のキャッシュの置き場所 |
| `OMC_HUD_CACHE_TTL_SECONDS` | 利用者向け | 整数(秒。実効の最小値は 60) | 604800(7 日) | — | `scripts/lib/hud-cache-wrapper.sh:52`(1 箇所) | キャッシュファイルを削除する経過時間 |
| `OMC_HUD_DISABLE_NPM_FALLBACK` | デバッグ・テスト用 | ちょうど `"1"` | npm パッケージへの予備の探索を行う | — | `scripts/lib/hud-wrapper-template.txt:236`(1 箇所) | npm パッケージの探索を止める |
| `OMC_HUD_LOCK_STALE_SECONDS` | 利用者向け | 整数(秒) | 10 | — | `scripts/lib/hud-cache-wrapper.sh:51`(1 箇所) | 更新ロックを古いとみなす経過時間 |
| `OMC_HUD_MIN_REFRESH_SECONDS` | 利用者向け | 整数(秒。0 で毎回更新) | 15 | — | `scripts/lib/hud-cache-wrapper.sh:13`(2 箇所) | 再描画を始めるキャッシュの最小経過時間 |
| `OMC_HUD_SWEEP_INTERVAL_SECONDS` | 利用者向け | 整数(秒。0 で描画ごとに掃除) | 300 | — | `scripts/lib/hud-cache-wrapper.sh:55`(1 箇所) | キャッシュ全体の掃除の間隔 |
| `OMC_HUD_SYNC_REFRESH` | デバッグ・テスト用 | ちょうど `"1"` | 更新をバックグラウンドのサブシェルで行う | — | `scripts/lib/hud-cache-wrapper.sh:355`(1 箇所) | キャッシュの更新を前面で行う |
| `OMC_HUD_UNBUILT_VERSION` | 内部用 | バージョン文字列 | 未設定 | — | `src/hud/index.ts:498`(1 箇所) | ビルドのない新しい plugin バージョンの通知 |

**`CLAUDE_CODE_OAUTH_CLIENT_ID`** は uuid の文字列で、
HUD が Claude の OAuth トークンを更新するときに送るクライアント ID である(`src/hud/usage-api.ts:1107`)。
未設定なら組み込みの本番用クライアント ID を使う。

**`CLAUDE_CODE_OAUTH_TOKEN`** は setup-token の文字列で、
HUD の使用量 API はこれを期限のない OAuth アクセストークンとして、
保存された認証情報より先に使う(`src/hud/usage-api.ts:1005`)。
未設定なら keychain やファイルに保存された認証情報を使う。

**`KIMI_API_KEY`** は、`ANTHROPIC_BASE_URL` が Kimi のホストを指すとき、
HUD が Kimi の使用量を照会するのに使う API キーである(`src/hud/usage-api.ts:1028`)。
未設定なら `ANTHROPIC_API_KEY`、`ANTHROPIC_AUTH_TOKEN` の順に使う。

**`MINIMAX_API_KEY`** は、`ANTHROPIC_BASE_URL` が MiniMax のホストを指すとき、
HUD が MiniMax の使用量を照会するのに使う API キーである(`src/hud/usage-api.ts:1023`)。
未設定なら `ANTHROPIC_AUTH_TOKEN` を使う。

**`OMC_HUD_CACHE_DIR`** は、statusLine の wrapper がセッションごとのキャッシュ出力、入力、ロック、
掃除の印を置くディレクトリである(`scripts/lib/hud-cache-wrapper.sh:28`)。
未設定なら `$CLAUDE_CONFIG_DIR/hud/cache`、それもなければ `<script dir>/../hud/cache` である。

**`OMC_HUD_CACHE_TTL_SECONDS`** は秒数の整数で、
wrapper の掃除がキャッシュされた `stdin.*.json` と `statusline.*.txt` を削除する経過時間である(`scripts/lib/hud-cache-wrapper.sh:52`)。
実効の最小値は 60 で、未設定なら 604800(7 日)である。

**`OMC_HUD_LOCK_STALE_SECONDS`** は秒数の整数で、
statusLine の wrapper が更新ロックのディレクトリを古いとみなして引き継ぐ経過時間である(`scripts/lib/hud-cache-wrapper.sh:51`)。
未設定なら 10 である。

**`OMC_HUD_MIN_REFRESH_SECONDS`** は秒数の整数で、キャッシュされた HUD の行がこれより古くなると、
statusLine の wrapper がバックグラウンドで再描画を始める。
これより新しいキャッシュはそのまま表示する(`scripts/lib/hud-cache-wrapper.sh:13`)。
0 なら毎回更新する。
未設定なら 15 である。

**`OMC_HUD_SWEEP_INTERVAL_SECONDS`** は秒数の整数で、
すべてのセッションが共有する古い HUD キャッシュファイルをディレクトリ全体で掃除する間隔である(`scripts/lib/hud-cache-wrapper.sh:55`)。
0 なら描画ごとに掃除し、テストはこの値を使う。
未設定なら 300 である。

内部用の変数は **`OMC_HUD_UNBUILT_VERSION`** の 1 つである。
HUD の wrapper(`scripts/lib/hud-wrapper-template.txt:188`)が古い HUD のビルドに、
新しい plugin バージョンが存在するがビルド済みの `dist` がないことを伝えるために設定する。
HUD(`src/hud/index.ts:498`)はこれを見て、インストールできない更新を案内しない。
wrapper は継承した値を先に削除するので、利用者が設定しても使われない。

デバッグ・テスト用の変数は 2 個ある。
**`OMC_HUD_DISABLE_NPM_FALLBACK`** はちょうど `"1"` で、
HUD を探すときに `oh-my-claude-sisyphus` と `oh-my-claudecode` の npm パッケージへの予備の探索を飛ばす(`scripts/lib/hud-wrapper-template.txt:236`)。
ソースのコメントによれば、テストがホスト全体にインストールされたパッケージを避けるために使う。
**`OMC_HUD_SYNC_REFRESH`** はちょうど `"1"` で、HUD キャッシュの更新を前面で行い、
キャッシュが更新されてから wrapper を戻らせる(`scripts/lib/hud-cache-wrapper.sh:355`)。
参照しているのはテストだけである。

---

### autopilot・ralph・ultragoal モード(7)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `ALLOW_ULTRAGOAL_WITHOUT_GOAL` | 利用者向け | ちょうど `"1"` | ultragoal の PreToolUse ガードを適用 | — | `scripts/pre-tool-enforcer.mjs:2337`(1 箇所) | `/goal` のない ultragoal のガードを外す |
| `OMC_AFK_INCLUDE_USER_SETTINGS` | 利用者向け | ちょうど `"1"` | 無効(setting sources は `project,local`) | — | `src/factory/listener.ts:195`(2 箇所) | 無人実行で利用者の設定も読む |
| `OMC_RALPH_AFK_FEEDBACK` | 内部用 | 文字列の JSON 配列 | 未設定 | — | `src/cli/commands/ralph.ts:361`(1 箇所) | `omc ralph verify` の予備の feedback コマンド |
| `OMC_RALPH_VERIFY_TIMEOUT_SECONDS` | 利用者向け | 秒数(0 より大) | 600 | — | `src/cli/commands/ralph.ts:403`(1 箇所) | Ralph の feedback コマンドのタイムアウト |
| `OMC_RUN_BUDGET_TOKENS` | 利用者向け | 正の数(トークン) | 予算なし | — | `scripts/budget-guard.mjs:147`(1 箇所) | 無人モードのトークン予算 |
| `OMC_STALE_RUN_HOURS` | 利用者向け | 時間数(0 より大) | 2 | — | `scripts/lib/run-reaper.mjs:30`(1 箇所) | 無人モードの状態を古いとみなす時間 |
| `OMC_ULTRAGOAL_MAX_CANDIDATES` | 利用者向け | 0 より大きい整数 | 0 または未設定なら上限なし | — | `src/ultragoal/artifacts.ts:378`(1 箇所) | ゴール候補の数の上限 |

**`ALLOW_ULTRAGOAL_WITHOUT_GOAL`** をちょうど `"1"` にすると、
ultragoal が有効で対応する Claude の `/goal` がないときにツールを拒否する PreToolUse ガードを外す(`scripts/pre-tool-enforcer.mjs:2337`)。
未設定ならガードを適用する。

**`OMC_AFK_INCLUDE_USER_SETTINGS`** をちょうど `"1"` にすると、
ヘッドレスの factory の chain link と `omc ralph afk` が、
利用者レベルの Claude Code の設定とフックも読む(`--setting-sources user,project,local`)(`src/factory/listener.ts:195`)。
未設定なら setting sources は `project,local` である。

**`OMC_RALPH_VERIFY_TIMEOUT_SECONDS`** は 0 より大きい秒数で、
Ralph の各 feedback コマンドのタイムアウトである(`src/cli/commands/ralph.ts:403`)。
`--timeout` フラグが優先される。
値が不正なら実行を拒否する。
未設定なら 600 である。

**`OMC_RUN_BUDGET_TOKENS`** は正の数(トークン)で、
無人モードのために Stop の予算ガードが適用するトークン予算である(`scripts/budget-guard.mjs:147`)。
未設定なら予算はない。
止めるかどうかは `OMC_BUDGET_ENFORCE`(`off`、`shadow`、`active`。既定は `shadow`)で決まり、
既定のままでは判定を記録するだけである。
上流の `docs/REFERENCE.md:147` はこの変数を「現状は助言のみ」と書いているが、
`active` にすれば `hooks/hooks.json:335` に登録されたフックが 100% で Stop を止める。

**`OMC_STALE_RUN_HOURS`** は 0 より大きい時間数で、SessionStart の watchdog が、
mtime が進まないままこの時間を過ぎた無人モードの状態ファイルを古いと報告する(`scripts/lib/run-reaper.mjs:30`)。
未設定なら 2 である。

**`OMC_ULTRAGOAL_MAX_CANDIDATES`** は 0 より大きい整数で、ultragoal の create-goals は、
箇条書きから出るゴール候補がこの数を超える brief を拒否する(`src/ultragoal/artifacts.ts:378`)。
0 または未設定なら上限はない。

内部用の変数は **`OMC_RALPH_AFK_FEEDBACK`** の 1 つである。
`omc ralph afk` が `src/cli/commands/ralph.ts:160` で文字列の JSON 配列として設定し、
そのセッションの中で `omc ralph verify` が feedback コマンドの予備として読む(`src/cli/commands/ralph.ts:361`)。
afk セッションの起動時に CLI が決める値なので、利用者が設定するものではない。

---

### チームと worker(77)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` | 利用者向け | `"1"` または `"true"` | チーム機能は無効 | — | `src/features/auto-update.ts:713`(計 5 箇所) | `/team` skill を使えるかの判定 |
| `CMUX_SURFACE_ID` | 利用者向け | 空でない任意の文字列 | 未設定 | — | `src/cli/tmux-utils.ts:278`(計 3 箇所) | cmux の surface 内で動いていることの検出 |
| `CMUX_WORKSPACE_ID` | 利用者向け | 文字列 | 未設定 | — | `src/team/tmux-session.ts:1097`(計 3 箇所) | cmux 分割で使う workspace |
| `HERDR_BIN_PATH` | 利用者向け | 存在するファイルの絶対パス | `PATH` から解決した `herdr` | — | `src/team/herdr-session.ts:108` | herdr バックエンドが起動する herdr バイナリ |
| `HERDR_PANE_ID` | 利用者向け | herdr のペイン ID | 未設定 | — | `src/cli/interop.ts:72`(計 3 箇所) | OMC が動いている herdr ペインの ID |
| `MINGW_PREFIX` | 利用者向け | パス | 未設定 | — | `src/cli/tmux-utils.ts:51`(計 2 箇所) | win32 上の MSYS2 系シェルの判定 |
| `MSYSTEM` | 利用者向け | 文字列(MSYS2 が `MINGW64` などを設定する) | 未設定 | — | `src/cli/tmux-utils.ts:51`(計 2 箇所) | win32 上の MSYS2 系シェルの判定 |
| `OMC_APPROVAL_MODE` | 利用者向け | 文字列 | `default` | — | `src/team/runtime-v2.ts:7026` | チーム manifest に記録する `approval_mode` |
| `OMC_JOBS_DIR` | 内部用 | ディレクトリのパス | `<global OMC state dir>/team-jobs` | — | `src/cli/team.ts:215`(計 4 箇所) | バックグラウンドのチームジョブの記録先 |
| `OMC_JOB_ID` | 内部用 | ジョブ ID 文字列 | 未設定(runtime の子プロセスは結果もペインの記録も書かない) | — | `src/team/runtime-cli.ts:674`(計 2 箇所) | runtime-cli の子プロセスが属するジョブ |
| `OMC_NETWORK_ACCESS` | 利用者向け | `"1"` | `false` | — | `src/team/runtime-v2.ts:7028` | チーム manifest に記録する `network_access` |
| `OMC_PANEL_QUOTA_END_CODES` | 利用者向け | エラーコードのカンマ区切り | 未設定(終了コードなし) | — | `src/features/rate-limit-wait/panel-quota-wait.ts:220` | 待機を quota で終えるエラーコード |
| `OMC_PANEL_QUOTA_JOURNAL` | 利用者向け | パス(JSON Lines ファイル) | 未設定(記録しない) | — | `src/features/rate-limit-wait/panel-quota-wait.ts:706`(計 3 箇所) | 待機判断の記録ファイル |
| `OMC_PANEL_QUOTA_KEY_FILE` | 利用者向け | パス | 未設定(プロバイダーの値を読まないので待機しない) | — | `src/features/rate-limit-wait/panel-quota-reading.ts:20`(計 2 箇所) | quota 取得に使う API キーのファイル |
| `OMC_PANEL_QUOTA_PASS_LIMIT_S` | 利用者向け | 秒数(0 より大きい) | `30` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:390` | daemon がペインを 1 巡する時間の上限 |
| `OMC_PANEL_QUOTA_READ_URL` | 利用者向け | URL(https、または loopback の http) | 未設定(読まないので待機しない) | — | `src/features/rate-limit-wait/panel-quota-reading.ts:19` | quota を取得するエンドポイント |
| `OMC_PANEL_QUOTA_STATE` | 利用者向け | パス | daemon の状態ディレクトリの `provider-quota-panels.json` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:737` | 保存した待機の状態ファイル |
| `OMC_PANEL_QUOTA_WAIT` | 利用者向け | `"1"` | 無効 | — | `src/features/rate-limit-wait/panel-quota-wait.ts:186`(計 2 箇所) | ペインの quota 待機を有効にする |
| `OMC_PANEL_QUOTA_WAIT_CODES` | 利用者向け | エラーコードのカンマ区切り | 未設定(コードを検出しない) | — | `src/features/rate-limit-wait/panel-quota-wait.ts:220` | quota のリセットを待つきっかけになるエラーコード |
| `OMC_PANEL_QUOTA_WAIT_MARGIN_S` | 利用者向け | 秒数(0 以上) | `120` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:201` | リセット時刻に足す余裕 |
| `OMC_PANEL_QUOTA_WAIT_MAX` | 利用者向け | 0 以上の整数 | `3` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:196` | 1 ペインあたりの待機回数 |
| `OMC_PANEL_QUOTA_WEEK_UNIT` | 利用者向け | 0 以上の整数 | `6` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:381` | 週単位の上限を表す単位コード |
| `OMC_PANEL_SESSION_PREFIX` | 利用者向け | 文字列 | `omc-` | — | `src/features/rate-limit-wait/panel-quota-wait.ts:207` | quota エラーを調べる tmux セッション名の接頭辞 |
| `OMC_PANEL_WRAPPER_OWNS_RE` | 利用者向け | 正規表現 | 未設定(wrapper の判定をしない) | — | `src/features/rate-limit-wait/panel-quota-wait.ts:233` | 自前で待機する wrapper のペインを除外する |
| `OMC_RECOVERY_GATE_SPEC` | 内部用 | JSON | 未設定 | — | `src/team/runtime-cli.ts:1321`(計 5 箇所) | 回復した worker の起動前に実行するゲート仕様 |
| `OMC_RECOVERY_GATE_SPEC_B64` | 内部用 | base64 化した JSON | 未設定 | — | `src/team/runtime-cli.ts:1322`(計 4 箇所) | ゲート仕様の base64 形式 |
| `OMC_RECOVERY_OWNER_EXPECTED_EPOCH` | 内部用 | 整数 | 未設定 | — | `src/team/runtime-cli.ts:1361` | 新しい recovery owner が取るべき epoch |
| `OMC_RECOVERY_OWNER_INPUT` | 内部用 | JSON | 未設定 | — | `src/team/runtime-cli.ts:1354`(計 2 箇所) | 切り離した recovery owner プロセスへの入力 |
| `OMC_RECOVERY_OWNER_NONCE` | 内部用 | UUID 文字列 | 未設定 | — | `src/team/runtime-cli.ts:1364` | 新しい recovery owner の nonce |
| `OMC_RECOVERY_OWNER_PREDECESSOR_EPOCH` | 内部用 | 整数 | 未設定 | — | `src/team/runtime-cli.ts:1362` | 置き換えられる owner の epoch |
| `OMC_RECOVERY_OWNER_PREDECESSOR_NONCE` | 内部用 | 文字列 | 未設定 | — | `src/team/runtime-cli.ts:1363` | 置き換えられる owner の nonce(なければ空) |
| `OMC_RECOVERY_OWNER_PREDECESSOR_PID` | 内部用 | PID(整数) | 未設定 | — | `src/team/runtime-cli.ts:1365` | 置き換えられる owner の PID(なければ 0) |
| `OMC_RECOVERY_OWNER_PREDECESSOR_STARTED_AT` | 内部用 | 文字列 | 未設定 | — | `src/team/runtime-cli.ts:1366` | 置き換えられる owner のプロセス開始時刻(なければ空) |
| `OMC_RECOVERY_OWNER_RECOVERY_ID` | 内部用 | 文字列 | 未設定 | — | `src/team/runtime-cli.ts:1367` | 新しい owner が引き受ける回復予約の ID |
| `OMC_RUNTIME_CLI_PATH` | 利用者向け | パス | `<package>/bridge/runtime-cli.cjs` | — | `src/cli/team.ts:219`(計 3 箇所) | チームが起動する runtime-cli バンドル |
| `OMC_RUNTIME_V2` | 利用者向け | `0` / `false` / `no` / `off` で無効 | 有効(runtime v2) | — | `src/team/runtime-flags.ts:7` | runtime v2 を止めて v1 に戻す |
| `OMC_SANDBOX_MODE` | 利用者向け | 文字列 | `default` | — | `src/team/runtime-v2.ts:7027` | チーム manifest に記録する `sandbox_mode` |
| `OMC_TEAMS_AUTO_MERGE` | 利用者向け | `"1"` | 未設定(merge orchestrator は無効) | CLI フラグ `--auto-merge`(同じ効果) | `src/cli/commands/team.ts:414`(計 3 箇所) | v2 チームの merge orchestrator を有効にする |
| `OMC_TEAM_ALLOW_KILL_CURRENT_SESSION` | 利用者向け | `"1"` | 未設定(呼び出し元のいる tmux セッションは kill しない) | — | `src/team/tmux-session.ts:6147` | 自分のいる tmux セッションの kill を許す |
| `OMC_TEAM_AUTO_INTERRUPT_RETRY` | 利用者向け | `"0"` で無効 | 有効(busy なペインに 1 回だけ中断して再試行) | — | `src/team/tmux-session.ts:5228` | busy な worker ペインの中断と再試行 |
| `OMC_TEAM_DISPATCH_LOCK_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(1000..120000 に丸める) | `15000` | — | `src/team/dispatch-queue.ts:173` | dispatch lock の待ち時間 |
| `OMC_TEAM_ENGAGED_PANE_RECHECK_MS` | 利用者向け | ミリ秒の整数(0 より大きく、上限 120000) | エージェントごとの起動方針(claude と codex は 30000、gemini は 0) | — | `src/team/runtime-v2.ts:1742` | 起動時に busy なペインへ与える追加の確認時間 |
| `OMC_TEAM_KILL_PANE_TREE` | 利用者向け | `"1"` | 未設定(ペインだけを kill する) | — | `src/team/pane-tree-read.ts:23`(計 7 箇所) | ペインの子孫プロセスもまとめて終了する |
| `OMC_TEAM_LEADER_CWD` | 内部用 | パス | 未設定 | — | `src/team/api-interop.ts:468` | worker に渡す leader の作業ディレクトリ |
| `OMC_TEAM_LEADER_MAX_NUDGE_COUNT` | 利用者向け | 整数(1..100) | `5` | — | `src/hooks/team-leader-nudge-hook.ts:97` | 停滞した leader への催促の最大回数 |
| `OMC_TEAM_LEADER_NUDGE_COOLDOWN_MS` | 利用者向け | ミリ秒の整数(5000..600000) | `60000` | — | `src/hooks/team-leader-nudge-hook.ts:90` | 催促の最小間隔 |
| `OMC_TEAM_LEADER_STALE_MS` | 利用者向け | ミリ秒の整数(10000..600000) | `120000` | — | `src/hooks/team-leader-nudge-hook.ts:83` | leader を停滞とみなすまでの時間 |
| `OMC_TEAM_MULTIPLEXER` | 利用者向け | `tmux` か `herdr` | `tmux`(未設定または他の値のときは設定 `team.ops.multiplexer` を使う) | `team.ops.multiplexer`(環境変数が優先) | `src/team/tmux-session.ts:934` | worker ペインを置く端末多重化ソフト |
| `OMC_TEAM_NO_RC` | 利用者向け | `"1"` | 未設定(worker ペインのシェルは rc ファイルを読む) | — | `src/team/tmux-session.ts:2409` | worker 起動時に rc ファイルを読まない |
| `OMC_TEAM_READY_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(厳密な整数) | 起動時 30000(30000..120000 に丸める)、拡大時 45000(5000 未満は無視) | — | `src/team/ready-timeout.ts:49`(計 2 箇所) | worker ペインの準備完了を待つ時間 |
| `OMC_TEAM_ROLE` | 内部用 | ロール名の文字列 | 未設定 | — | `scripts/provider/provider-worker.cjs:138` | プロバイダー worker が担うチームのロール |
| `OMC_TEAM_SCALING_ENABLED` | 利用者向け | 真偽値 `1` / `true` / `yes` / `on` / `enabled` | 無効 | — | `src/team/scaling.ts:154` | セッション中のチームの拡大と縮小を有効にする |
| `OMC_TEAM_SERVER_DISABLE_AUTOSTART` | デバッグ・テスト用 | `"1"` | `NODE_ENV=test` でない限りサーバーは自動起動する | — | `src/mcp/team-server.ts:996` | team MCP サーバーの import 時の起動を止める |
| `OMC_TEAM_SHELL_READY_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(厳密な整数) | `5000` | — | `src/team/tmux-session.ts:2052` | worker ペインのシェルの準備を待つ時間 |
| `OMC_TEAM_SKIP_READY_WAIT` | 利用者向け | `"1"` | 未設定(tmux ID でないペインでは拡大時に準備完了を待つ) | — | `src/team/scaling.ts:1578` | 拡大時の旧来の準備待ちを省く |
| `OMC_TEAM_START_ACK_DECISION_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(厳密な整数) | `15000` | — | `src/team/worker-launch-ack.ts:869` | worker 起動が leader の判断を待つ時間 |
| `OMC_TEAM_START_ACK_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(厳密な整数) | `8000` | — | `src/team/worker-launch-ack.ts:1198`(計 2 箇所) | leader が worker の起動確認を待つ時間 |
| `OMC_TEAM_START_SUBMIT_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(厳密な整数) | `8000` | — | `src/team/tmux-session.ts:2137` | 起動指示が送信されたことの確認を待つ時間 |
| `OMC_TEAM_STATE_ROOT` | 内部用 | パス | 未設定 | — | `src/team/api-interop.ts:264`(計 11 箇所) | worker に渡す leader 所有のチーム調整ディレクトリ |
| `OMC_TEAM_WORKER` | 内部用 | 文字列 `<team>/<worker>` | 未設定(チームの worker ではない) | — | `src/cli/commands/team.ts:330`(計 28 箇所) | プロセスがチームの worker であることの印 |
| `OMC_TEAM_WORKER_CWD` | 内部用 | パス | 未設定 | — | `scripts/provider/provider-advisor.cjs:251`(計 2 箇所) | worker の作業ディレクトリ |
| `OMC_TEAM_WORKER_ENV_PASSTHROUGH` | 利用者向け | 環境変数名のカンマ区切り | 未設定(追加しない) | — | `src/team/worker-launch-ack.ts:398`(計 2 箇所) | leader から worker へ追加でコピーする変数 |
| `OMC_TEAM_WORKTREE_MODE` | 利用者向け | `1` / `true` / `yes` / `on` / `enabled` / `detached` は detached、`branch` / `named` / `named-branch` は named、それ以外は無効 | 無効(または `team.ops.worktreeMode`) | `team.ops.worktreeMode`(環境変数が優先) | `src/team/runtime-v2.ts:6487`(計 2 箇所) | worker に git worktree を与えるかとその形式 |
| `OMC_TEAM_WORKTREE_PATH` | 内部用 | パス | 未設定 | — | `scripts/provider/lib/advisor-input.cjs:240`(計 4 箇所) | worker の git worktree のパス |
| `OMC_TRUSTED_CLI_DIRS` | 利用者向け | コロン区切りの絶対パス | 未設定(組み込みの信頼ディレクトリだけ) | — | `src/team/model-contract.ts:86`(計 2 箇所) | worker の CLI バイナリを探す信頼ディレクトリの追加 |
| `OMC_WORKER_LAUNCH_ATTEMPT_ID` | 内部用 | 試行 ID 文字列 | 未設定 | — | `src/team/team-ops.ts:717` | 現在の worker 起動の試行 |
| `OMC_WORKER_LAUNCH_SPEC` | 内部用 | JSON | 未設定 | — | `src/team/runtime-cli.ts:1335`(計 2 箇所) | 旧来のインライン起動仕様(検証後に拒否される) |
| `OMC_WORKER_LAUNCH_SPEC_B64` | 内部用 | base64 化した JSON | 未設定 | — | `src/team/runtime-cli.ts:1336`(計 3 箇所) | 旧来のインライン起動仕様の base64 形式(同様に拒否される) |
| `OMC_WORKER_LAUNCH_SPEC_FILE` | 内部用 | パス | 未設定 | — | `src/team/runtime-cli.ts:1334`(計 2 箇所) | worker 起動の bootstrap 記述ファイル |
| `OMX_OMC_INTEROP_ENABLED` | 利用者向け | `"1"` | 未設定(連携は無効) | — | `src/cli/interop.ts:33`(計 2 箇所) | OMX/OMC 連携を有効にする |
| `OMX_OMC_INTEROP_FAIL_CLOSED` | 利用者向け | `"0"` で無効 | fail closed(`"0"` 以外のすべて) | — | `src/cli/interop.ts:36` | 連携を fail closed にするか |
| `OMX_OMC_INTEROP_MODE` | 利用者向け | `off` / `observe` / `active` | `off` | — | `src/cli/interop.ts:30`(計 2 箇所) | OMX/OMC 連携のモード |
| `OMX_TEAM_STATE_ROOT` | 利用者向け | パス | 未設定(`OMC_TEAM_STATE_ROOT` が優先) | — | `src/team/api-interop.ts:266`(計 3 箇所) | OMX のチームの状態ルート |
| `OMX_TEAM_WORKER` | 利用者向け | worker 識別子の文字列 | 未設定(`OMC_TEAM_WORKER` が優先) | — | `src/cli/commands/team.ts:332`(計 6 箇所) | OMX が起動した worker の識別子 |
| `PSMUX_SESSION` | 利用者向け | 空でない任意の文字列 | 未設定 | — | `src/cli/tmux-utils.ts:34` | psmux(Windows 版 tmux)のセッションの印 |
| `TMUX` | 利用者向け | 空でない任意の文字列(tmux が `socket,pid,idx` を設定する) | 未設定 | — | `src/cli/commands/ralphthon.ts:302`(計 15 箇所) | tmux 内で動いていることの検出 |
| `TMUX_PANE` | 利用者向け | tmux のペイン ID(`%N`) | 未設定 | — | `src/cli/launch.ts:1093`(計 6 箇所) | 現在の tmux ペイン |

**`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`** は `"1"` または `"true"` を取る。
未設定のときチーム機能は無効として扱われる。
対応する OMC の設定キーはないが、
Claude Code の `settings.json` の `env` ブロックにある値が先に調べられ、
次にプロセスの環境変数が調べられる。
読み手は `src/features/auto-update.ts:713` ほか計 5 箇所で、どちらにも設定がないとき、
キーワード検出と自動更新はチームモードを拒否する。

**`CMUX_SURFACE_ID`** は空でない任意の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/tmux-utils.ts:278` ほか計 3 箇所である。
値があると cmux の surface 内で動いていると判断し、
`omc launch` は tmux が必須でない限り tmux に attach せず直接起動に切り替え、
チームの worker は cmux のネイティブ分割で開く。

**`CMUX_WORKSPACE_ID`** は文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:1097` ほか計 3 箇所で、
チームの worker を cmux の分割として開くとき、`cmux new-split` に `--workspace` として渡す。

**`HERDR_BIN_PATH`** は存在するファイルの絶対パスで、未設定時は `PATH` から解決した `herdr` を使う。
対応する設定キーはない。
読み手は `src/team/herdr-session.ts:108` で、
チームの herdr バックエンドが起動するバイナリを固定する。
絶対パスでない値や存在しないパスは無視される。

**`HERDR_PANE_ID`** は herdr のペイン ID で、既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/interop.ts:72` ほか計 3 箇所で、
OMC が動いている herdr ペインを leader ペインとして扱い、OMX/OMC 連携の文脈にも含める。

**`MINGW_PREFIX`** はパスで、既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/tmux-utils.ts:51` ほか計 2 箇所で、win32 上で空でない値があると、
`MSYSTEM` と同様に MSYS2 などの Unix 系シェルとみなす。

**`MSYSTEM`** は文字列で、MSYS2 が `MINGW64` などを設定する。
既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/tmux-utils.ts:51` ほか計 2 箇所で、
win32 上で空でない値があると MSYS2 などの Unix 系シェルとみなし、tmux を POSIX の tmux として扱う。

**`OMC_APPROVAL_MODE`** は文字列で、未設定時は `default` である。
対応する設定キーはない。
読み手は `src/team/runtime-v2.ts:7026` で、
チーム開始時に書くチーム manifest の権限スナップショットに `approval_mode` として値を記録する。
読み手の箇所では、それ以外の強制は見つからない。

**`OMC_NETWORK_ACCESS`** は `"1"` を取り、未設定時は `false` を記録する。
対応する設定キーはない。
読み手は `src/team/runtime-v2.ts:7028` で、
`"1"` のときチーム manifest の権限スナップショットに `network_access=true` を記録し、
それ以外の値では `false` を記録する。

**`OMC_PANEL_QUOTA_END_CODES`** はエラーコードのカンマ区切りで、未設定時は終了用のコードがない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:220` で、
ここに挙げたコードが出たペインの待機をクラス quota で終え、continue キーを送らない。

**`OMC_PANEL_QUOTA_JOURNAL`** は JSON Lines ファイルのパスで、未設定時は記録しない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:706` ほか計 3 箇所で、
待機の判断ごとに 1 行の JSON をこのファイルに追記する。

**`OMC_PANEL_QUOTA_KEY_FILE`** はパスで、未設定時はプロバイダーの quota を読まず、待機もしない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-reading.ts:20` ほか計 2 箇所で、
プロバイダーの quota 取得に使う API キーをこのファイルから読む。
キーを環境変数から読むことはない。

**`OMC_PANEL_QUOTA_PASS_LIMIT_S`** は 0 より大きい秒数で、未設定時は `30` である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:390` で、
daemon が全ペインを 1 巡する時間の上限を決める。
0、負の値、数値でない値は `30` として扱われる。

**`OMC_PANEL_QUOTA_READ_URL`** は https の URL か loopback 上の http の URL で、
未設定時は quota を読まず、待機もしない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-reading.ts:19` で、
daemon がリセット時刻を得るために呼ぶエンドポイントを指定する。

**`OMC_PANEL_QUOTA_STATE`** はパスで、
未設定時は daemon の状態ディレクトリにある `provider-quota-panels.json` を使う。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:737` で、
保存したペインの待機をこのファイルに置く。

**`OMC_PANEL_QUOTA_WAIT`** は `"1"` だけが意味を持ち、未設定時は無効である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:186` ほか計 2 箇所である。
`"1"` のときだけ opt-in のペイン quota 待機が動き、無効のとき daemon は何も読まず、
キーを送らず、状態も書かない。

**`OMC_PANEL_QUOTA_WAIT_CODES`** はエラーコードのカンマ区切りで、未設定時はどのコードも検出しない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:220` で、
worker のペインにここに挙げたコードが出ると、
daemon は quota のリセットを待ってから continue キーを送る。

**`OMC_PANEL_QUOTA_WAIT_MARGIN_S`** は 0 以上の秒数で、未設定時は `120` である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:201` で、
リセット時刻にこの秒数を足してから continue キーを送る。

**`OMC_PANEL_QUOTA_WAIT_MAX`** は 0 以上の整数で、未設定時は `3` である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:196` で、
1 ペインあたりこの回数だけ待機すると、待機をクラス quota で終える。

**`OMC_PANEL_QUOTA_WEEK_UNIT`** は 0 以上の整数で、未設定時は `6` である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:381` で、
プロバイダーの値の中で週単位の上限を表す単位コードを指定する。
この単位の上限を使い切っている場合は、待たずに待機を終える。

**`OMC_PANEL_SESSION_PREFIX`** は文字列で、未設定時は `omc-` である。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:207` で、
名前がこの接頭辞で始まる tmux セッションだけを quota エラーの調査対象にする。

**`OMC_PANEL_WRAPPER_OWNS_RE`** は正規表現で、未設定時は wrapper の判定をしない。
対応する設定キーはない。
読み手は `src/features/rate-limit-wait/panel-quota-wait.ts:233` で、
末尾の行がこの正規表現に一致するペインは、wrapper が自前で待機しているとみなして手を出さない。
不正な正規表現は無視される。

**`OMC_RUNTIME_CLI_PATH`** はパスで、未設定時は `<package>/bridge/runtime-cli.cjs` である。
対応する設定キーはない。
読み手は `src/cli/team.ts:219` ほか計 3 箇所で、
チームのコマンドと recovery owner が起動する runtime-cli バンドルを差し替える。

**`OMC_RUNTIME_V2`** は `0`、`false`、`no`、`off` のいずれかで無効になり、
未設定時は runtime v2 が有効である。
対応する設定キーはない。
読み手は `src/team/runtime-flags.ts:7` で、上の値を与えると旧来の runtime v1 の経路を強制する。
インスタンスに結び付いたチームの開始と停止は、その場合を拒否する。
`omc team` のヘルプ(`src/cli/commands/team.ts:63`)は「`OMC_RUNTIME_V2=1` が必要」と書くが、
コードでは未設定でも有効である。

**`OMC_SANDBOX_MODE`** は文字列で、未設定時は `default` である。
対応する設定キーはない。
読み手は `src/team/runtime-v2.ts:7027` で、
チーム manifest の権限スナップショットに `sandbox_mode` として値を記録する。

**`OMC_TEAMS_AUTO_MERGE`** は `"1"` を取り、未設定時は merge orchestrator が無効である。
設定キーはなく、CLI フラグ `--auto-merge` が同じ効果を持つ。
読み手は `src/cli/commands/team.ts:414` ほか計 3 箇所で、
v2 チームの merge orchestrator(コミットごとの leader ブランチへのマージと、
その後の rebase の展開)を有効にする。
runtime v2 が必要なので、`OMC_RUNTIME_V2` で v2 を無効にしていないことが前提になる。

**`OMC_TEAM_ALLOW_KILL_CURRENT_SESSION`** は `"1"` を取る。
未設定時、チームの後片付けは呼び出し元のプロセスが動いている tmux セッションを kill しない。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:6147` で、`"1"` のときそのセッションの kill を許す。

**`OMC_TEAM_AUTO_INTERRUPT_RETRY`** は `"0"` で無効になり、未設定時は有効である。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:5228` で、有効なとき、
チームの runtime は busy な worker ペインを中断してトリガーを 1 回だけ送り直す。
`0` にするとこれをしない。

**`OMC_TEAM_DISPATCH_LOCK_TIMEOUT_MS`** はミリ秒の整数で、1000 から 120000 の範囲に丸められる。
未設定時は `15000` である。
対応する設定キーはない。
読み手は `src/team/dispatch-queue.ts:173` で、
チームの dispatch queue の操作が dispatch lock を待つ時間を決める。

**`OMC_TEAM_ENGAGED_PANE_RECHECK_MS`** は 0 より大きいミリ秒の整数で、上限は 120000 である。
未設定時はエージェントごとの起動方針に従い、claude と codex は 30000、gemini は 0 になる。
対応する設定キーはない。
読み手は `src/team/runtime-v2.ts:1742` で、
v2 runtime が起動時に busy な worker ペインを起動失敗と判断する前に与える追加の確認時間を上書きする。

**`OMC_TEAM_KILL_PANE_TREE`** は `"1"` を取り、未設定時はペインだけを kill する。
対応する設定キーはない。
読み手は `src/team/pane-tree-read.ts:23` ほか計 7 箇所で、`"1"` のとき、
worker ペインを kill する前にその子孫プロセスをすべて読み取り、
SIGTERM、続いて SIGKILL で終了させる。

**`OMC_TEAM_LEADER_MAX_NUDGE_COUNT`** は 1 から 100 の整数で、未設定時は `5` である。
対応する設定キーはない。
読み手は `src/hooks/team-leader-nudge-hook.ts:97` で、
leader-nudge フックが停滞したチーム leader に送る催促の最大回数を決める。

**`OMC_TEAM_LEADER_NUDGE_COOLDOWN_MS`** は 5000 から 600000 のミリ秒の整数で、
未設定時は `60000` である。
対応する設定キーはない。
読み手は `src/hooks/team-leader-nudge-hook.ts:90` で、
leader への 2 回の催促の間に置く最小の時間を決める。

**`OMC_TEAM_LEADER_STALE_MS`** は 10000 から 600000 のミリ秒の整数で、未設定時は `120000` である。
対応する設定キーはない。
読み手は `src/hooks/team-leader-nudge-hook.ts:83` で、leader の活動がこの時間なければ、
leader-nudge フックは leader を停滞しているとみなす。

**`OMC_TEAM_MULTIPLEXER`** は `tmux` か `herdr` を取る。
未設定のときや他の値のときは設定キー `team.ops.multiplexer` を使い、それもなければ `tmux` になる。
両方あるときは環境変数が優先する。
読み手は `src/team/tmux-session.ts:934` で、
チームの worker ペインを置く端末多重化のバックエンドを選ぶ。

**`OMC_TEAM_NO_RC`** は `"1"` を取り、
未設定時は worker ペインのシェルが利用者の rc ファイルを読み込む。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:2409` で、`"1"` のとき、
worker の起動コマンドを組み立てる際に rc ファイルの読み込みを省く。

**`OMC_TEAM_READY_TIMEOUT_MS`** は厳密な整数のミリ秒である。
未設定時、チーム起動時の待ち時間は 30000(30000 から 120000 に丸める)、
拡大時の待ち時間は 45000(5000 未満の値は無視)である。
対応する設定キーはない。
読み手は `src/team/ready-timeout.ts:49` ほか計 2 箇所で、チームの起動時と拡大時の両方で、
worker ペインの準備完了を待つ時間を上書きする。

**`OMC_TEAM_SCALING_ENABLED`** は `1`、`true`、`yes`、`on`、
`enabled` のいずれかで有効になり、未設定時は無効である。
対応する設定キーはない。
読み手は `src/team/scaling.ts:154` で、有効なときセッションの途中でチームを拡大、縮小できる。
無効の間、拡大縮小の呼び出しは例外を投げる。

**`OMC_TEAM_SHELL_READY_TIMEOUT_MS`** は厳密な正の整数のミリ秒で、未設定時は `5000` である。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:2052` で、
エージェントを起動する前に worker ペインのシェルが準備できるのを待つ時間を決める。

**`OMC_TEAM_SKIP_READY_WAIT`** は `"1"` を取る。
未設定時、チームの拡大では tmux ID を持たないペインについて準備完了を待つ。
対応する設定キーはない。
読み手は `src/team/scaling.ts:1578` で、`"1"` のときこの旧来のペイン準備待ちを省く。

**`OMC_TEAM_START_ACK_DECISION_TIMEOUT_MS`** は厳密な正の整数のミリ秒で、未設定時は `15000` である。
対応する設定キーはない。
読み手は `src/team/worker-launch-ack.ts:869` で、
worker 起動の bootstrap が leader の判断を待つ時間を決める。
時間を過ぎるとその起動の試みは放棄される。

**`OMC_TEAM_START_ACK_TIMEOUT_MS`** は厳密な正の整数のミリ秒で、未設定時は `8000` である。
対応する設定キーはない。
読み手は `src/team/worker-launch-ack.ts:1198` ほか計 2 箇所で、
leader が worker からの起動確認を待つ時間を決める。

**`OMC_TEAM_START_SUBMIT_TIMEOUT_MS`** は厳密な正の整数のミリ秒で、未設定時は `8000` である。
対応する設定キーはない。
読み手は `src/team/tmux-session.ts:2137` で、
worker ペインで起動指示が送信されたことを確かめるまで待つ時間を決める。

**`OMC_TEAM_WORKER_ENV_PASSTHROUGH`** は環境変数名のカンマ区切りで、未設定時は何も追加しない。
対応する設定キーはない。
読み手は `src/team/worker-launch-ack.ts:398` ほか計 2 箇所で、
ここに挙げた変数を leader の環境から worker の起動環境へコピーする。
予約された内部用の名前は拒否される。

**`OMC_TEAM_WORKTREE_MODE`** は `1`、`true`、`yes`、`on`、`enabled`、`detached` で detached、
`branch`、`named`、`named-branch` で named になり、それ以外の値では無効になる。
未設定時は設定キー `team.ops.worktreeMode` に従い、それもなければ無効である。
両方あるときは環境変数が優先する。
読み手は `src/team/runtime-v2.ts:6487` ほか計 2 箇所で、
チームの worker に git worktree を与えるかどうかと、
その worktree を detached にするか名前付きブランチにするかを選ぶ。

**`OMC_TRUSTED_CLI_DIRS`** はコロン区切りの絶対パスで、
未設定時は組み込みの信頼ディレクトリだけを使う。
対応する設定キーはない。
読み手は `src/team/model-contract.ts:86` ほか計 2 箇所で、
チームの worker の CLI バイナリを探すときに信頼するディレクトリを追加する。
相対パスの要素は捨てられる。

**`OMX_OMC_INTEROP_ENABLED`** は `"1"` を取り、未設定時は連携が無効である。
対応する設定キーはない。
読み手は `src/cli/interop.ts:33` ほか計 2 箇所で、OMX/OMC 連携の runtime フラグを有効にする。
`OMX_OMC_INTEROP_MODE` を `off` 以外にするにはこれが必要である。

**`OMX_OMC_INTEROP_FAIL_CLOSED`** は `"0"` のときだけ無効になり、
未設定時を含むそれ以外の値では連携が fail closed になる。
対応する設定キーはない。
読み手は `src/cli/interop.ts:36` である。

**`OMX_OMC_INTEROP_MODE`** は `off`、`observe`、`active` のいずれかで、未設定時は `off` である。
対応する設定キーはない。
読み手は `src/cli/interop.ts:30` ほか計 2 箇所で、連携のモードを選ぶ。
`active` には `OMC_INTEROP_TOOLS_ENABLED=1` と `OMX_OMC_INTEROP_ENABLED=1` の両方が必要である。

**`OMX_TEAM_STATE_ROOT`** はパスで、既定は未設定である。
対応する設定キーはなく、`OMC_TEAM_STATE_ROOT` があればそちらが優先する。
読み手は `src/team/api-interop.ts:266` ほか計 3 箇所で、`OMC_TEAM_STATE_ROOT` が未設定のとき、
`omc team api` の連携が OMX のチームの状態ルートとして使う。

**`OMX_TEAM_WORKER`** は worker 識別子の文字列で、既定は未設定である。
対応する設定キーはなく、`OMC_TEAM_WORKER` があればそちらが優先する。
読み手は `src/cli/commands/team.ts:332` ほか計 6 箇所で、`OMC_TEAM_WORKER` が未設定のとき、
OMX が起動した worker を spawn ガードと `omc team api` がチームの worker として扱う。

**`PSMUX_SESSION`** は空でない任意の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/tmux-utils.ts:34` で、psmux(Windows 用の tmux)のセッション内であることを示す。
入れ子の切り離したセッションを作るとき、`TMUX` と一緒に環境から取り除かれる。

**`TMUX`** は空でない任意の文字列で、tmux が `socket,pid,idx` の形で設定する。
既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/commands/ralphthon.ts:302` ほか計 15 箇所で、
tmux 内で動いていること(チームの分割ペイン、launch、ralphthon)を検出する。
OMC が切り離した tmux セッションを開始するときは環境から取り除く。

**`TMUX_PANE`** は tmux のペイン ID(`%N`)で、既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/launch.ts:1093` ほか計 6 箇所で、launch、チームの leader ペインの検出、
OpenClaw のルーティングスナップショットが現在のペインとして使う。

内部用の 22 個は、OMC が自分の子プロセスのために設定するもので、利用者が設定するものではない。
**`OMC_JOBS_DIR`** と **`OMC_JOB_ID`** は `src/cli/team.ts:720` と `:719`(`src/mcp/team-server.ts:546` も)がバックグラウンドのチームジョブを起動するときに設定し、
切り離した runtime-cli の子プロセスが `src/cli/team.ts:215` と `src/team/runtime-cli.ts:674` で読んで、
結果とペイン ID をジョブディレクトリに書く。
`OMC_JOBS_DIR` は既定で `<global OMC state dir>/team-jobs` になり、
起動側はあらかじめ設定された値を尊重する。
**`OMC_RECOVERY_GATE_SPEC`** は `src/team/runtime-v2.ts:5459` と `src/team/tmux-session.ts:4132` が、
その base64 形式の **`OMC_RECOVERY_GATE_SPEC_B64`** は `src/team/tmux-session.ts:2421` が設定し、
runtime-cli の recovery-gate モード(`src/team/runtime-cli.ts:1321`)が回復した worker を有効にする前にゲートを実行する。
base64 形式は起動環境が生の JSON を運べないときに使う。
**`OMC_RECOVERY_OWNER_INPUT`**、**`OMC_RECOVERY_OWNER_EXPECTED_EPOCH`**、
**`OMC_RECOVERY_OWNER_PREDECESSOR_EPOCH`**、**`OMC_RECOVERY_OWNER_PREDECESSOR_NONCE`**、
**`OMC_RECOVERY_OWNER_NONCE`**、**`OMC_RECOVERY_OWNER_PREDECESSOR_PID`**、
**`OMC_RECOVERY_OWNER_PREDECESSOR_STARTED_AT`**、**`OMC_RECOVERY_OWNER_RECOVERY_ID`** は、
`src/team/runtime-owner-client.ts:536-543` が切り離した recovery owner プロセスを起動するときに設定し、
`src/team/runtime-cli.ts:1354-1367` が読む。
順に、入力の JSON、新しい owner が取るべき epoch、置き換えられる owner の epoch、
nonce(なければ空)、新しい owner の bootstrap nonce、
置き換えられる owner の PID(なければ 0)とプロセス開始時刻(なければ空)、
引き受ける回復予約の ID である。
worker の起動時には、**`OMC_TEAM_STATE_ROOT`**、
**`OMC_TEAM_LEADER_CWD`**、**`OMC_TEAM_WORKTREE_PATH`**、
**`OMC_TEAM_WORKER_CWD`** を `src/team/runtime-v2.ts:2252-2255`(`:2837-2840` と `src/team/scaling.ts:1406-1411` も)が設定する。
`OMC_TEAM_STATE_ROOT` は leader が所有するチーム調整ディレクトリを指し、
worker の状態が worker の worktree の中に書かれないようにする(読み手 `src/team/api-interop.ts:264` ほか計 11 箇所)。
`OMC_TEAM_LEADER_CWD` は leader の作業ディレクトリで、
集約された `OMC_TEAM_STATE_ROOT` を信頼して作業ディレクトリへ対応づけるために使う(`src/team/api-interop.ts:468`)。
`OMC_TEAM_WORKTREE_PATH` は worker の git worktree のパスで、
プロバイダーの advisor がパスの検査と diff の基点に使う(`scripts/provider/lib/advisor-input.cjs:240`)。
`OMC_TEAM_WORKER_CWD` は worker の作業ディレクトリで、
プロバイダーのスクリプトと advisor が読む(`scripts/provider/provider-advisor.cjs:251`)。
**`OMC_TEAM_WORKER`** は `src/team/model-contract.ts:538` が `<team>/<worker>` の形で設定し、
フックと CLI がこれを見て worker を識別し、
チームの再帰的な起動を止める(`src/cli/commands/team.ts:330` ほか計 28 箇所)。
**`OMC_TEAM_ROLE`** は `src/team/model-contract.ts:543` が設定し、
プロバイダー worker(`scripts/provider/provider-worker.cjs:138`)が自分のロールを知ってプロバイダーと Claude のどちらで動くかを選ぶ。
未設定ならチームの設定と manifest に戻る。
worker 起動の記述については、
**`OMC_WORKER_LAUNCH_SPEC_FILE`** が `src/team/worker-launch-ack.ts:932`(wrapper スクリプト。
`.cmd` は `:918`)と `src/team/tmux-session.ts:2407` の設定する bootstrap 記述ファイルのパスで、
worker 起動の runtime(`src/team/runtime-cli.ts:1334`)が読んで消費する。
**`OMC_WORKER_LAUNCH_SPEC`** は旧来のインライン起動仕様で、
現在これを設定している箇所は見つからない。
`src/team/tmux-session.ts:2413` は Windows 用に今も扱っている。
runtime-cli(`src/team/runtime-cli.ts:1335`)は値を検証したあと `worker_launch_descriptor_required` で失敗し、
記述ファイルのパスを要求する。
その base64 形式の **`OMC_WORKER_LAUNCH_SPEC_B64`** は `src/team/tmux-session.ts:2414` が Windows でだけ設定し、
runtime-cli は同じように読んで同じように拒否する。
**`OMC_WORKER_LAUNCH_ATTEMPT_ID`** は `src/team/tmux-session.ts:4125` が設定し、
`src/team/team-ops.ts:717` がタスクの取得と状態更新をその起動試行に限定するために使う。

デバッグ・テスト用の **`OMC_TEAM_SERVER_DISABLE_AUTOSTART`** は `"1"` を取り、
team MCP サーバーのモジュールが import 時にメインループを始めないようにする(`src/mcp/team-server.ts:996`)。
未設定時は `NODE_ENV=test` でない限り自動で起動する。

---

### 通知(39)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `HTTPS_PROXY` | 利用者向け | URL | 未設定(続いて `https_proxy`、`HTTP_PROXY`、`http_proxy` を見る) | — | `src/notifications/dispatcher.ts:99` | Telegram 通知の要求に使うプロキシ |
| `HTTP_PROXY` | 利用者向け | URL | 未設定 | — | `src/notifications/dispatcher.ts:99` | Telegram 通知の要求に使う予備のプロキシ |
| `NO_PROXY` | 利用者向け | `host[:port]` のカンマ区切り | 未設定 | — | `src/notifications/dispatcher.ts:77` | プロキシを通さないホスト |
| `OMC_DISCORD` | 利用者向け | ちょうど `"1"`(launcher は無効化のとき `"0"` を書く) | 未設定(Discord の通知先は休止) | `notifications.discord` / `discord-bot` の有効化(セッションごとの起動条件) | `src/notifications/config.ts:566` | そのセッションで Discord 通知を送るかの条件 |
| `OMC_DISCORD_MENTION` | 利用者向け | Discord のメンション `<@id>`、`<@!id>`、`<@&id>`(id は 17 から 20 桁)。不正な値は無視 | 未設定(メンションなし) | `notifications.discord(-bot).mention`(ファイルの値が優先し、ない場合に環境変数で補う) | `src/notifications/config.ts:180`(計 2 箇所) | Discord 通知の先頭に付けるメンション |
| `OMC_DISCORD_NOTIFIER_BOT_TOKEN` | 利用者向け | 文字列(資格情報) | 未設定(環境変数から Discord bot の通知先を作らない) | `notifications.discord-bot.botToken`(ファイルの値が優先し、ない場合に環境変数で補う) | `src/notifications/config.ts:183` | Discord bot のトークン |
| `OMC_DISCORD_NOTIFIER_CHANNEL` | 利用者向け | Discord のチャンネル ID 文字列 | 未設定(環境変数から Discord bot の通知先を作らない) | `notifications.discord-bot.channelId`(ファイルの値が優先し、ない場合に環境変数で補う) | `src/notifications/config.ts:184` | Discord bot の送信先チャンネル |
| `OMC_DISCORD_WEBHOOK_URL` | 利用者向け | URL(資格情報) | 未設定(環境変数から Discord webhook の通知先を作らない) | `notifications.discord.webhookUrl`(ファイルの値が優先し、ない場合に環境変数で補う) | `src/notifications/config.ts:196` | Discord の webhook URL |
| `OMC_HOOK_CONFIG` | デバッグ・テスト用 | JSON ファイルのパス | `$CLAUDE_CONFIG_DIR/omc_config.hook.json` | — | `src/notifications/hook-config.ts:34` | フック通知の設定ファイルの場所 |
| `OMC_NOTIFY` | 利用者向け | `"0"` で無効 | 有効 | — | `src/hooks/background-notifications.ts:23`(計 4 箇所) | すべての通知送信を止める |
| `OMC_NOTIFY_PROFILE` | 利用者向け | 文字列(プロファイル名) | 未設定(既定の通知設定) | `notificationProfiles.<name>`(明示的なプロファイル指定がないときに選ばれる) | `src/cli/index.ts:637`(計 10 箇所) | 使う通知プロファイルの名前 |
| `OMC_NOTIFY_TMUX_TAIL_LINES` | 利用者向け | 正の整数 | `15`(設定 `tmuxTailLines` の次) | `notifications.tmuxTailLines` | `src/notifications/config.ts:449` | 通知に添える tmux ペイン末尾の行数 |
| `OMC_NOTIFY_VERBOSITY` | 利用者向け | `verbose` / `agent` / `session` / `minimal` | `session`(設定 `verbosity` の次) | `notifications.verbosity` | `src/notifications/config.ts:432` | 送るイベントの範囲 |
| `OMC_OPENCLAW` | 利用者向け | `"1"`(`"0"` も使われる) | 無効 | — | `src/hooks/bridge.ts:2347`(計 5 箇所) | フック bridge から OpenClaw gateway を呼ぶ |
| `OMC_OPENCLAW_CONFIG` | 利用者向け | パス | `<claude config dir>/omc_config.openclaw.json` | — | `src/openclaw/config.ts:15`(計 2 箇所) | OpenClaw gateway の設定ファイル |
| `OMC_OPENCLAW_DEBUG` | デバッグ・テスト用 | `"1"` | 無効 | — | `src/openclaw/index.ts:41` | OpenClaw のデバッグログ |
| `OMC_REDACT_KEY_SHAPES` | 利用者向け | `"1"` | 無効 | — | `src/notifications/redact.ts:38` | キーの形をした文字列のマスク |
| `OMC_REPLY_DISCORD_USER_IDS` | 利用者向け | Discord のユーザー ID のカンマ区切り | 設定の値に戻る | `notifications.reply.authorizedDiscordUserIds` | `src/notifications/config.ts:897` | 返信を送ってよい Discord ユーザー |
| `OMC_REPLY_ENABLED` | 利用者向け | 真偽値 `"true"` | `false` | `notifications.reply.enabled`(論理和) | `src/notifications/config.ts:893` | 返信の受け付けを有効にする |
| `OMC_REPLY_INCLUDE_PREFIX` | 利用者向け | 真偽値(`"false"` で無効) | `true` | `notifications.reply.includePrefix`(論理積) | `src/notifications/config.ts:925` | 挿入する返信に見出しを付けるか |
| `OMC_REPLY_POLL_INTERVAL_MS` | 利用者向け | 正の整数のミリ秒 | `3000` | `notifications.reply.pollIntervalMs`(環境変数が優先) | `src/notifications/config.ts:917` | reply listener のポーリング間隔 |
| `OMC_REPLY_RATE_LIMIT` | 利用者向け | 正の整数 | `10` | `notifications.reply.rateLimitPerMinute`(環境変数が優先) | `src/notifications/config.ts:922` | 1 分あたりに受け付ける返信の数 |
| `OMC_REPLY_SLACK_USER_IDS` | 利用者向け | Slack のユーザー ID のカンマ区切り | 設定の値に戻る | `notifications.reply.authorizedSlackUserIds` | `src/notifications/config.ts:910` | 返信を送ってよい Slack ユーザー |
| `OMC_SLACK` | 利用者向け | `"1"`(`"0"` も使われる) | 無効 | — | `src/notifications/config.ts:568` | そのセッションで Slack 通知を送るかの条件 |
| `OMC_SLACK_APP_TOKEN` | 利用者向け | 文字列(資格情報) | 未設定 | `notifications.slack-bot.appToken` | `src/notifications/config.ts:240` | Slack app のトークン |
| `OMC_SLACK_BOT_CHANNEL` | 利用者向け | Slack のチャンネル ID | 未設定 | `notifications.slack-bot.channelId` | `src/notifications/config.ts:236` | Slack bot の送信先チャンネル |
| `OMC_SLACK_BOT_TOKEN` | 利用者向け | 文字列(資格情報) | 未設定 | `notifications.slack-bot.botToken`(ファイルに `slack-bot` ブロックがない場合だけ補う) | `src/notifications/config.ts:235` | Slack bot のトークン |
| `OMC_SLACK_MENTION` | 利用者向け | Slack のメンション(例 `<@U123>`) | 未設定 | `notifications.slack.mention` / `notifications.slack-bot.mention` | `src/notifications/config.ts:229`(計 3 箇所) | Slack のメッセージに付けるメンション |
| `OMC_SLACK_WEBHOOK_URL` | 利用者向け | URL | 未設定 | `notifications.slack.webhookUrl`(ファイルの値が優先し、`slack` ブロックがない場合だけ補う) | `src/notifications/config.ts:224` | Slack の webhook URL |
| `OMC_TELEGRAM` | 利用者向け | `"1"`(`--telegram` で `1`、`--telegram=false` で `0`) | 未設定(Telegram の通知先は休止) | — | `src/notifications/config.ts:564` | そのセッションで Telegram 通知を送るかの条件 |
| `OMC_TELEGRAM_BOT_TOKEN` | 利用者向け | 文字列(bot トークン) | 未設定 | `notifications.telegram.botToken`(ファイルの値が優先し、ブロックがない場合に補う) | `src/notifications/config.ts:208` | Telegram の bot トークン |
| `OMC_TELEGRAM_CHAT_ID` | 利用者向け | 文字列(チャット ID) | 未設定 | `notifications.telegram.chatId`(ファイルの値が優先し、ブロックがない場合に補う) | `src/notifications/config.ts:211` | 通知を受け取る Telegram のチャット |
| `OMC_TELEGRAM_NOTIFIER_BOT_TOKEN` | 利用者向け | 文字列(bot トークン) | 未設定(`OMC_TELEGRAM_BOT_TOKEN` が空のときだけ使う) | `notifications.telegram.botToken`(ファイルの値が優先) | `src/notifications/config.ts:209` | `OMC_TELEGRAM_BOT_TOKEN` の別名 |
| `OMC_TELEGRAM_NOTIFIER_CHAT_ID` | 利用者向け | 文字列(チャット ID) | 未設定(`OMC_TELEGRAM_CHAT_ID` が空のときだけ使う) | `notifications.telegram.chatId`(ファイルの値が優先) | `src/notifications/config.ts:212` | `OMC_TELEGRAM_CHAT_ID` の別名 |
| `OMC_TELEGRAM_NOTIFIER_UID` | 利用者向け | 文字列(ユーザー ID) | 未設定(2 つのチャット ID の変数の後の最後の候補) | `notifications.telegram.chatId`(ファイルの値が優先) | `src/notifications/config.ts:213` | チャット ID として使う Telegram のユーザー ID |
| `OMC_WEBHOOK` | 利用者向け | `"1"`(起動フラグ `--webhook` が `1` を設定) | 未設定(webhook の通知先は休止) | — | `src/notifications/config.ts:569` | そのセッションで webhook 通知を送るかの条件 |
| `OPENCLAW_REPLY_CHANNEL` | 利用者向け | 文字列(例 `discord`) | 未設定 | — | `src/hooks/session-end/cleanup-manifest.ts:51`(計 3 箇所) | OpenClaw が与える返信チャンネル |
| `OPENCLAW_REPLY_TARGET` | 利用者向け | 文字列(チャンネル ID) | 未設定 | — | `src/hooks/session-end/cleanup-manifest.ts:51`(計 3 箇所) | 返信の宛先(チャンネル ID) |
| `OPENCLAW_REPLY_THREAD` | 利用者向け | 文字列(スレッド ID) | 未設定 | — | `src/hooks/session-end/cleanup-manifest.ts:51`(計 3 箇所) | 返信のスレッド ID |

**`HTTPS_PROXY`** は URL で、既定は未設定である。
対応する設定キーはない。
読み手は `src/notifications/dispatcher.ts:99` で、
通知 dispatcher が Telegram API に送る要求のプロキシとして、
`HTTPS_PROXY`、`https_proxy`、`HTTP_PROXY`、`http_proxy` のうち最初に空でないものを使う。

**`HTTP_PROXY`** は URL で、既定は未設定である。
対応する設定キーはない。
読み手は `src/notifications/dispatcher.ts:99` で、`HTTPS_PROXY` と `https_proxy` がともに空のとき、
Telegram 通知の要求のプロキシとして読まれる。

**`NO_PROXY`** は `host[:port]` のカンマ区切りで、既定は未設定である。
対応する設定キーはない。
読み手は `src/notifications/dispatcher.ts:77` で、
ここに挙げたホストへの Telegram 通知の要求はプロキシを通さない。
`NO_PROXY` を先に、次に `no_proxy` を見る。

**`OMC_DISCORD`** はちょうど `"1"` のときだけ有効で、launcher は無効にするとき `"0"` を書く。
未設定時、Discord の通知先は休止している。
設定キー `notifications.discord` と `notifications.discord-bot` に通知先を設定していても、
この変数が `1` のセッションでだけ送信されるので、設定はこの変数を置き換えるものではなく、
セッションごとの起動条件として組み合わさる。
読み手は `src/notifications/config.ts:566` である。
`omc --discord` がこれを設定し、launcher が Claude に引き渡す。

**`OMC_DISCORD_MENTION`** は `<@id>`、`<@!id>`、`<@&id>` の形の Discord のメンションで、
id は 17 から 20 桁である。
不正な値は無視され、未設定時はメンションを付けない。
対応する設定キーは `notifications.discord.mention` と `notifications.discord-bot.mention` で、
ファイルの値が優先し、ファイルにない場合だけ環境変数で補う。
読み手は `src/notifications/config.ts:180` ほか計 2 箇所で、
環境変数から組み立てた Discord 通知の先頭にこのメンションを付け、
メンションを持たないファイル側の Discord 通知先にも適用する。

**`OMC_DISCORD_NOTIFIER_BOT_TOKEN`** は資格情報の文字列で、
未設定時は環境変数から Discord bot の通知先を作らない。
対応する設定キーは `notifications.discord-bot.botToken` で、ファイルの値が優先し、
ない場合だけ環境変数で補う。
読み手は `src/notifications/config.ts:183` で、`OMC_DISCORD_NOTIFIER_CHANNEL` と組み合わせると、
設定ファイルなしで有効な discord-bot の通知先を作る。

**`OMC_DISCORD_NOTIFIER_CHANNEL`** は Discord のチャンネル ID の文字列で、
未設定時は環境変数から Discord bot の通知先を作らない。
対応する設定キーは `notifications.discord-bot.channelId` で、ファイルの値が優先し、
ない場合だけ環境変数で補う。
読み手は `src/notifications/config.ts:184` で、
この変数と `OMC_DISCORD_NOTIFIER_BOT_TOKEN` の両方がそろったときだけ効く。

**`OMC_DISCORD_WEBHOOK_URL`** は資格情報にあたる URL で、
未設定時は環境変数から Discord webhook の通知先を作らない。
対応する設定キーは `notifications.discord.webhookUrl` で、ファイルの値が優先し、
ない場合だけ環境変数で補う。
読み手は `src/notifications/config.ts:196` で、設定ファイルなしで有効な discord の通知先を作る。

**`OMC_NOTIFY`** は `"0"` で無効になり、未設定時は有効である。
対応する設定キーはない。
読み手は `src/hooks/background-notifications.ts:23` ほか計 4 箇所で、`"0"` のとき、
フック、セッション開始とアイドルのスクリプト、`notify()` からのすべての通知送信を止める。
`omc --notify false` は起動したセッションにこれを `"0"` として設定する。

**`OMC_NOTIFY_PROFILE`** はプロファイル名の文字列で、未設定時は既定の通知設定を使う。
対応する設定キーは `notificationProfiles.<name>` で、
呼び出し側が明示的にプロファイルを渡さないとき、この変数で名前を選ぶ。
読み手は `src/cli/index.ts:637` ほか計 10 箇所で、
フックとセッション終了 worker が使う通知プロファイルを選ぶ。
セッション終了 worker は保存されたプロファイル名をこの変数にコピーする。

**`OMC_NOTIFY_TMUX_TAIL_LINES`** は正の整数で、
対応する設定キー `notifications.tmuxTailLines` と競合する。
不正な値のときは設定の値を使い、それもなければ `15` になる。
読み手は `src/notifications/config.ts:449` で、通知に添える tmux ペイン末尾の行数を決める。

**`OMC_NOTIFY_VERBOSITY`** は `verbose`、`agent`、`session`、`minimal` のいずれかで、
対応する設定キー `notifications.verbosity` と競合する。
不正な値は無視されて設定の値が使われ、どちらもなければ `session` になる。
読み手は `src/notifications/config.ts:432` で、どのイベントを送るかを選ぶ。

**`OMC_OPENCLAW`** は `"1"` のときだけ有効で、未設定時は無効である。
対応する設定キーはない。
読み手は `src/hooks/bridge.ts:2347` ほか計 5 箇所で、
`"1"` のときフック bridge が OpenClaw gateway を呼ぶ。
`omc --openclaw` は起動したセッションにこれを `"1"` か `"0"` で設定し、
セッション終了 worker はルーティングが求めるときに `"1"` を設定する。

**`OMC_OPENCLAW_CONFIG`** はパスで、
未設定時は `<claude config dir>/omc_config.openclaw.json` である。
対応する設定キーはない。
読み手は `src/openclaw/config.ts:15` ほか計 2 箇所で、
OpenClaw gateway の設定ファイルの場所を決める。
モジュールの読み込み時に 1 回だけ読まれ、セッション終了 worker の環境にも引き継がれる。

**`OMC_REDACT_KEY_SHAPES`** は `"1"` のときだけ有効で、未設定時は無効である。
対応する設定キーはない。
読み手は `src/notifications/redact.ts:38` で、
`"1"` のとき、通知と reply listener のログのマスク処理に、
キーの形をした文字列(`sk-`、`AIza`、JWT、`NAME=value` 形式の秘密)のマスクを加える。

**`OMC_REPLY_DISCORD_USER_IDS`** は Discord のユーザー ID のカンマ区切りで、
未設定時は対応する設定キー `notifications.reply.authorizedDiscordUserIds` の値を使う。
読み手は `src/notifications/config.ts:897` で、返信を送ってよい Discord ユーザーを決める。
空のリストでは Discord からの返信の受け付けが止まる。

**`OMC_REPLY_ENABLED`** はちょうど `"true"` のとき有効になり、未設定時は `false` である。
対応する設定キーは `notifications.reply.enabled` で、両者は論理和で組み合わさる。
そのため、この変数で設定ファイルが有効にした受け付けを止めることはできない。
読み手は `src/notifications/config.ts:893` である。

**`OMC_REPLY_INCLUDE_PREFIX`** はちょうど `"false"` のとき無効になり、未設定時は `true` である。
対応する設定キーは `notifications.reply.includePrefix` で、両者は論理積で組み合わさる。
読み手は `src/notifications/config.ts:925` で、`"false"` のとき、
挿入する返信から見た目の接頭辞を外す。

**`OMC_REPLY_POLL_INTERVAL_MS`** は正の整数のミリ秒で、未設定時は `3000` である。
対応する設定キーは `notifications.reply.pollIntervalMs` で、環境変数が優先する。
読み手は `src/notifications/config.ts:917` で、reply listener のポーリング間隔を決める。

**`OMC_REPLY_RATE_LIMIT`** は正の整数で、未設定時は `10` である。
対応する設定キーは `notifications.reply.rateLimitPerMinute` で、環境変数が優先する。
読み手は `src/notifications/config.ts:922` で、1 分あたりに受け付ける返信メッセージの上限を決める。

**`OMC_REPLY_SLACK_USER_IDS`** は Slack のユーザー ID のカンマ区切りで、
未設定時は対応する設定キー `notifications.reply.authorizedSlackUserIds` の値を使う。
読み手は `src/notifications/config.ts:910` で、返信を送ってよい Slack ユーザーを決める。

**`OMC_SLACK`** は `"1"` のときだけ有効で、未設定時は無効である。
対応する設定キーはない。
読み手は `src/notifications/config.ts:568` で、
`"1"` のときだけそのセッションで Slack の通知先が動く。
`omc --slack` がこれを設定する。

**`OMC_SLACK_APP_TOKEN`** は資格情報の文字列で、既定は未設定である。
対応する設定キーは `notifications.slack-bot.appToken` である。
読み手は `src/notifications/config.ts:240` で、
環境変数から組み立てる Slack bot 設定の app トークンとして、
bot トークンとチャンネルがそろっているときだけ使われる。

**`OMC_SLACK_BOT_CHANNEL`** は Slack のチャンネル ID で、既定は未設定である。
対応する設定キーは `notifications.slack-bot.channelId` である。
読み手は `src/notifications/config.ts:236` で、環境変数から組み立てる Slack bot 設定の送信先になる。
`OMC_SLACK_BOT_TOKEN` も必要である。

**`OMC_SLACK_BOT_TOKEN`** は資格情報の文字列で、既定は未設定である。
対応する設定キーは `notifications.slack-bot.botToken` で、
環境変数はファイルに `slack-bot` ブロックがない場合にだけそれを補う。
読み手は `src/notifications/config.ts:235` で、
環境変数から組み立てる Slack bot 設定の bot トークンになる。

**`OMC_SLACK_MENTION`** は `<@U123>` のような Slack のメンションで、既定は未設定である。
対応する設定キーは `notifications.slack.mention` と `notifications.slack-bot.mention` である。
読み手は `src/notifications/config.ts:229` ほか計 3 箇所で、
Slack のメッセージにこのメンションを付ける。
不正な値は捨てられる。

**`OMC_SLACK_WEBHOOK_URL`** は URL で、既定は未設定である。
対応する設定キーは `notifications.slack.webhookUrl` で、ファイルの値が優先し、
環境変数はファイルに `slack` ブロックがない場合だけそれを補う。
読み手は `src/notifications/config.ts:224` で、環境変数から組み立てる Slack 設定の webhook になる。

**`OMC_TELEGRAM`** は `"1"` を取り、起動フラグ `--telegram` が `1` を、
`--telegram=false` が `0` を設定する。
未設定時、Telegram の通知先は休止している。
対応する設定キーはない。
読み手は `src/notifications/config.ts:564` で、このセッションで Telegram 通知を有効にする。
これがないと、設定済みの資格情報は使われない。

**`OMC_TELEGRAM_BOT_TOKEN`** は bot トークンの文字列で、既定は未設定である。
対応する設定キーは `notifications.telegram.botToken` で、ファイルの値が優先し、
環境変数はファイルにブロックがない場合にだけそれを補う。
読み手は `src/notifications/config.ts:208` で、
環境変数から Telegram 通知の設定を組み立てるときの bot トークンになる。

**`OMC_TELEGRAM_CHAT_ID`** はチャット ID の文字列で、既定は未設定である。
対応する設定キーは `notifications.telegram.chatId` で、ファイルの値が優先し、
環境変数はファイルにブロックがない場合にだけそれを補う。
読み手は `src/notifications/config.ts:211` で、通知を受け取る Telegram のチャットを指定する。

**`OMC_TELEGRAM_NOTIFIER_BOT_TOKEN`** は `OMC_TELEGRAM_BOT_TOKEN` の別名で、
形式は同じ bot トークンの文字列である。
既定は未設定で、`OMC_TELEGRAM_BOT_TOKEN` が空のときだけ使う。
対応する設定キーは `notifications.telegram.botToken` で、ファイルの値が優先する。
読み手は `src/notifications/config.ts:209` である。

**`OMC_TELEGRAM_NOTIFIER_CHAT_ID`** は `OMC_TELEGRAM_CHAT_ID` の別名で、
形式は同じチャット ID の文字列である。
既定は未設定で、`OMC_TELEGRAM_CHAT_ID` が空のときだけ使う。
対応する設定キーは `notifications.telegram.chatId` で、ファイルの値が優先する。
読み手は `src/notifications/config.ts:212` である。

**`OMC_TELEGRAM_NOTIFIER_UID`** はユーザー ID の文字列で、既定は未設定である。
対応する設定キーは `notifications.telegram.chatId` で、ファイルの値が優先する。
読み手は `src/notifications/config.ts:213` で、チャット ID の変数が 2 つとも未設定のとき、
最後の候補としてこのユーザー ID をチャット ID に使う。

**`OMC_WEBHOOK`** は `"1"` を取り、起動フラグ `--webhook` が `1` を設定する。
未設定時、webhook の通知先は休止している。
対応する設定キーはない。
読み手は `src/notifications/config.ts:569` で、このセッションで webhook 通知を有効にする。

**`OPENCLAW_REPLY_CHANNEL`** は `discord` のような文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/hooks/session-end/cleanup-manifest.ts:51` ほか計 3 箇所で、
OpenClaw がセッションに与えた返信チャンネルを、
通知と OpenClaw の payload、セッション終了時の後片付けスナップショットにコピーする。

**`OPENCLAW_REPLY_TARGET`** はチャンネル ID の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/hooks/session-end/cleanup-manifest.ts:51` ほか計 3 箇所で、
返信の宛先を通知と OpenClaw の payload、セッション終了時の後片付けスナップショットにコピーする。

**`OPENCLAW_REPLY_THREAD`** はスレッド ID の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/hooks/session-end/cleanup-manifest.ts:51` ほか計 3 箇所で、
返信のスレッド ID を通知と OpenClaw の payload、
セッション終了時の後片付けスナップショットにコピーする。

デバッグ・テスト用の 2 個のうち、**`OMC_HOOK_CONFIG`** はフック通知の設定ファイル(JSON)のパスで、
未設定時は `$CLAUDE_CONFIG_DIR/omc_config.hook.json` である(`src/notifications/hook-config.ts:34`)。
ソースのコメントはテスト用だと書いている。
ファイルがないか `enabled: false` のとき、フック通知は送られない。
**`OMC_OPENCLAW_DEBUG`** は `"1"` で OpenClaw のデバッグログを有効にし、
モジュールの読み込み時に 1 回だけ読まれる(`src/openclaw/index.ts:41`)。

---

### プロバイダーと外部 CLI(103)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `ANTHROPIC_API_KEY` | 利用者向け | 文字列(API キー) | 未設定 | HUD の使用量の取得元(資格情報の優先順)、doctor の警告 | `src/cli/index.ts:248`(計 7 箇所) | 未設定の警告、HUD と Kimi 使用量の資格情報 |
| `ANTHROPIC_AUTH_TOKEN` | 利用者向け | 文字列(bearer トークン) | 未設定 | — | `src/hud/usage-api.ts:1018`(計 3 箇所) | HUD が Z.ai / MiniMax / Kimi の使用量取得に使う資格情報 |
| `BITBUCKET_APP_PASSWORD` | 利用者向け | 文字列 | 未設定 | — | `src/providers/bitbucket.ts:11`(計 3 箇所) | Bitbucket の basic 認証の app password |
| `BITBUCKET_TOKEN` | 利用者向け | 文字列(bearer トークン) | 未設定 | — | `src/providers/bitbucket.ts:6`(計 3 箇所) | Bitbucket API の bearer トークン |
| `BITBUCKET_USERNAME` | 利用者向け | 文字列 | 未設定 | — | `src/providers/bitbucket.ts:10`(計 3 箇所) | Bitbucket の basic 認証のユーザー名 |
| `CODEX_HOME` | 利用者向け | パス | 未設定(`.omx/setup-scope.json` が project scope なら `<cwd>/.codex/prompts`、それ以外は `<package>/agents`) | — | `src/cli/ask.ts:70`(計 3 箇所) | `omc ask` がエージェントのプロンプトを読む場所 |
| `EXA_API_KEY` | 利用者向け | 文字列(API キー) | 未設定 | `mcpServers.exa.apiKey` | `src/config/loader.ts:288`(計 3 箇所) | Exa MCP サーバーの API キー |
| `GITEA_TOKEN` | 利用者向け | 文字列(トークン) | 未設定(REST 呼び出しは認証なしで送り、認証の確認は false) | — | `src/providers/gitea.ts:76`(計 9 箇所) | Gitea の REST 呼び出しのトークン |
| `GITEA_URL` | 利用者向け | URL(`validateGiteaUrl` で検証) | 未設定(REST の代替経路は無効) | — | `src/providers/gitea.ts:75`(計 8 箇所) | Gitea サーバーの base URL |
| `OMC_ALLOW_LOOPBACK_PROXY_PORT` | 内部用 | ポート番号の整数(1..65535、範囲外は無視) | 未設定(loopback のプロキシは受け付けない) | — | `src/config/models.ts:9` | loopback の `ANTHROPIC_BASE_URL` を 1 つのポートで許す |
| `OMC_ANTIGRAVITY_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(1000..3600000) | `300000` | — | `scripts/run-provider-advisor.js:56` | `omc ask antigravity` の agy プロセスの制限時間 |
| `OMC_ASK_ADVISOR_SCRIPT` | 利用者向け | パス(絶対パス、またはパッケージルートからの相対パス) | パッケージルートの `scripts/run-provider-advisor.js` | — | `src/cli/ask.ts:187` | `omc ask` が実行する advisor スクリプト |
| `OMC_ASK_ORIGINAL_TASK` | 内部用 | 文字列 | 呼び出しのプロンプト | — | `scripts/run-provider-advisor.js:270` | `omc ask` が advisor スクリプトに渡す元のプロンプト |
| `OMC_INTEROP_TOOLS_ENABLED` | 利用者向け | ちょうど `"1"` | 未設定(連携ツールを登録しない) | — | `src/cli/interop.ts:35`(計 3 箇所) | OMX 連携の MCP ツールを登録する |
| `OMC_MUSE_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(1000..3600000) | `300000` | — | `scripts/run-provider-advisor.js:57` | `omc ask muse` の muse プロセスの制限時間 |
| `OMC_PROVIDER` | 内部用 | 文字列(プロファイル名) | 未設定(プロバイダーのプロセスではない) | — | `scripts/lib/jev-denial-counter.mjs:248`(計 15 箇所) | プロバイダーのセッションまたは worker であることの印 |
| `OMC_PROVIDER_ADVISOR_CAP_ADVICE` | 利用者向け | 正の数(文字数) | `4000` | — | `scripts/provider/provider-advisor.cjs:398`(計 2 箇所) | verdict モードの助言文の長さの上限 |
| `OMC_PROVIDER_ADVISOR_CAP_DIFF_FILE` | 利用者向け | 正の数 | 24000 文字 | — | `scripts/provider/lib/advisor-input.cjs:42`(計 2 箇所) | advisor 入力で 1 ファイルの diff から残す文字数 |
| `OMC_PROVIDER_ADVISOR_CAP_FILE` | 利用者向け | 正の数 | 50000 バイト | — | `scripts/provider/lib/advisor-input.cjs:39`(計 2 箇所) | advisor 入力で 1 つの指定ファイルに許すバイト数 |
| `OMC_PROVIDER_ADVISOR_CAP_FILES_TOTAL` | 利用者向け | 正の数 | 200000 バイト | — | `scripts/provider/lib/advisor-input.cjs:40`(計 2 箇所) | advisor 入力で指定ファイル全体に許すバイト数 |
| `OMC_PROVIDER_ADVISOR_CAP_FILE_COUNT` | 利用者向け | 正の数 | `6` | — | `scripts/provider/lib/advisor-input.cjs:41`(計 2 箇所) | advisor 入力に埋め込むファイルの数 |
| `OMC_PROVIDER_ADVISOR_CAP_INPUT` | 利用者向け | 正の数 | 250000 文字 | — | `scripts/provider/lib/advisor-input.cjs:38`(計 2 箇所) | advisor 入力全体の上限 |
| `OMC_PROVIDER_ADVISOR_CAP_MATERIAL_HEAD` | 利用者向け | 正の数 | 1800 文字 | — | `scripts/provider/lib/advisor-input.cjs:43`(計 2 箇所) | 長い material フィールドの先頭から残す文字数 |
| `OMC_PROVIDER_ADVISOR_CAP_MATERIAL_TAIL` | 利用者向け | 正の数 | 1200 文字 | — | `scripts/provider/lib/advisor-input.cjs:44`(計 2 箇所) | 長い material フィールドの末尾から残す文字数 |
| `OMC_PROVIDER_ADVISOR_CLAUDE_BIN` | デバッグ・テスト用 | パス | `advisor.claudeBinary`、なければ生成した shim 以外で `PATH` 上の最初の `claude` | プロファイルの `advisor.claudeBinary` | `scripts/provider/provider-advisor.cjs:174`(計 2 箇所) | provider-advisor が相談に使う Claude バイナリ |
| `OMC_PROVIDER_ADVISOR_COMMAND` | 内部用 | 文字列(コマンド名のみ) | `provider-advisor` | プロファイルの `advisor.commandName` | `scripts/provider/provider-hook-rescue.cjs:90` | rescue フックが worker に示す advisor コマンド名 |
| `OMC_PROVIDER_ADVISOR_DIFF_BASE` | 利用者向け | git ref(空白なし、先頭が `-` でない) | `HEAD` | — | `scripts/provider/lib/advisor-input.cjs:256`(計 3 箇所) | advisor 入力がタスクの diff を取る基点 |
| `OMC_PROVIDER_ADVISOR_EVENT` | 利用者向け | `plan` / `test-failure` / `final` / `other` | 未設定 | — | `scripts/provider/lib/advisor-journal.cjs:92`(計 2 箇所) | 相談のイベント種別 |
| `OMC_PROVIDER_ADVISOR_INPUT` | 利用者向け | `"1"` | 無効(`"1"` だけが有効にする) | — | `scripts/provider/lib/advisor-input.cjs:32`(計 3 箇所) | 整形した advisor 入力と verdict モード |
| `OMC_PROVIDER_ADVISOR_JOURNAL` | 利用者向け | `"1"` | 無効(`"1"` だけが有効にする) | — | `scripts/provider/lib/advisor-journal.cjs:58`(計 3 箇所) | 相談の開始と終了の journal |
| `OMC_PROVIDER_ADVISOR_LIMIT` | 利用者向け | `"1"` | 無効(`"1"` だけが有効にする) | — | `scripts/provider/lib/advisor-limit.cjs:41`(計 2 箇所) | 相談回数の上限と上位モデルの待ち行列 |
| `OMC_PROVIDER_ADVISOR_LIMIT_FILE` | 利用者向け | 絶対パス | `<stateDir>/advisor-limit.json` | — | `scripts/provider/lib/advisor-limit.cjs:42`(計 2 箇所) | 相談回数の上限の状態ファイル |
| `OMC_PROVIDER_ADVISOR_LIMIT_PER_GROUP` | 利用者向け | 正の整数 | プロファイルの `advisor.limits.perGroup`(4) | プロファイルの `advisor.limits.perGroup` | `scripts/provider/lib/advisor-limit.cjs:53`(計 2 箇所) | グループごとの相談回数の上限 |
| `OMC_PROVIDER_ADVISOR_LIMIT_PER_TASK` | 利用者向け | 正の整数 | プロファイルの `advisor.limits.perTask`(4) | プロファイルの `advisor.limits.perTask` | `scripts/provider/lib/advisor-limit.cjs:52`(計 2 箇所) | タスクごとの相談回数の上限 |
| `OMC_PROVIDER_ADVISOR_LOG_FILE` | 利用者向け | 絶対パス | `<stateDir>/advisor.jsonl` | — | `scripts/provider/lib/advisor-journal.cjs:54`(計 3 箇所) | advisor の journal ファイル |
| `OMC_PROVIDER_ADVISOR_MODEL` | 利用者向け | `advisor.models` の値(`opus` / `sonnet` / `fable`、大文字小文字を区別しない) | プロファイルの `advisor.defaultModel`(`opus`) | プロファイルの `advisor.defaultModel` | `scripts/provider/lib/profile.cjs:482`(計 2 箇所) | advisor の相談に使うモデル |
| `OMC_PROVIDER_ADVISOR_PROTOCOL` | 利用者向け | 文字列 `[a-z0-9-]{1,40}`(効くのは `plan` / `rescue` / `final`) | 未設定 | — | `scripts/provider/provider-advisor.cjs:226`(計 2 箇所) | verdict モードでの advisor の役割 |
| `OMC_PROVIDER_ADVISOR_QUEUE_WAIT_MS` | 利用者向け | 正の整数のミリ秒 | プロファイルの `advisor.limits.queueWaitMs`(15000) | プロファイルの `advisor.limits.queueWaitMs` | `scripts/provider/provider-advisor.cjs:330`(計 2 箇所) | 上位モデルの待ち行列で待つ時間 |
| `OMC_PROVIDER_ADVISOR_ROLE_FILE` | デバッグ・テスト用 | パス | `advisor.roleFile`、なければ `templates/provider/advisor-role.md` | プロファイルの `advisor.roleFile` | `scripts/provider/provider-advisor.cjs:229` | advisor のシステムプロンプトを置き換える役割ファイル |
| `OMC_PROVIDER_ADVISOR_TIMEOUT_MS` | デバッグ・テスト用 | 正の数のミリ秒 | プロファイルの `advisor.timeoutSeconds * 1000`(600000) | プロファイルの `advisor.timeoutSeconds` | `scripts/provider/provider-advisor.cjs:92` | 1 回の advisor 相談の制限時間 |
| `OMC_PROVIDER_ADVISOR_TOP_SLOTS` | 利用者向け | 正の整数 | プロファイルの `advisor.limits.topSlots`(2) | プロファイルの `advisor.limits.topSlots` | `scripts/provider/lib/advisor-limit.cjs:54`(計 2 箇所) | 上位モデルの同時相談枠の数 |
| `OMC_PROVIDER_API_KEY_FILE` | デバッグ・テスト用 | パス | 未設定 | プロファイルの `apiKey.file` | `scripts/provider/lib/profile.cjs:430`(計 5 箇所) | テスト専用のキーファイル |
| `OMC_PROVIDER_BASE_URL` | デバッグ・テスト用 | URL(loopback のホストのみ) | 未設定 | プロファイルの `baseUrl` | `scripts/provider/lib/profile.cjs:449`(計 2 箇所) | テスト専用の loopback の base URL |
| `OMC_PROVIDER_CLAUDE_BIN` | 利用者向け | パス | プロファイルの `claudeBinary`、なければ生成した shim 以外で `PATH` 上の最初の `claude` | プロファイルの `claudeBinary` | `scripts/provider/lib/settings.cjs:179` | launcher と wrapper が起動する本物の claude |
| `OMC_PROVIDER_FILE_ROOT` | 利用者向け | パス | 未設定(Bash ガードでは `OMC_TEAM_WORKTREE_PATH` に戻る) | — | `scripts/provider/lib/advisor-input.cjs:240`(計 3 箇所) | プロバイダーの Bash ガードと advisor 入力のファイルパスの基点 |
| `OMC_PROVIDER_GUARD` | 内部用 | JSON | 汎用の組み込み値 | プロファイルの `guard.*` | `scripts/provider/provider-bash-guard.cjs:36` | プロバイダーの Bash ガードの設定 |
| `OMC_PROVIDER_MAX_SESSIONS` | 利用者向け | 1 以上の整数 | プロファイルの `limits.maxSessions`(4) | プロファイルの `limits.maxSessions` | `scripts/provider/lib/profile.cjs:386` | 同時に動かせるプロバイダーセッションの数 |
| `OMC_PROVIDER_MAX_TOOL_CALLS` | 利用者向け | 0 以上の整数 | プロファイルの `worker.maxToolCalls`(0 は無制限) | プロファイルの `worker.maxToolCalls` | `scripts/provider/lib/profile.cjs:385`(計 2 箇所) | プロバイダー worker のツール呼び出し回数の上限 |
| `OMC_PROVIDER_POOL_DIR` | 利用者向け | パス | 未設定(quota ガードは終了コード 2 で終わる) | プロファイルの `quota.pool.dir` | `scripts/provider/lib/profile.cjs:389` | quota ガードが印のファイルを書くディレクトリ |
| `OMC_PROVIDER_PROFILE` | 利用者向け | 文字列(プロファイル名) | プロファイルの `defaultProfile`、なければファイル内の唯一のプロファイル | プロファイルファイルの `defaultProfile` | `scripts/provider/lib/profile.cjs:416`(計 2 箇所) | 使うプロバイダーのプロファイル |
| `OMC_PROVIDER_PROFILES_FILE` | 利用者向け | パス | `$XDG_CONFIG_HOME/claude-omc/providers.jsonc`、なければ `$HOME/.config/claude-omc/providers.jsonc` | — | `scripts/provider/lib/profile.cjs:345`(計 2 箇所) | プロバイダーのプロファイルファイルの場所 |
| `OMC_PROVIDER_PROXY_API_KEY_COMMAND` | 利用者向け | コマンドのパス | プロファイルの `apiKey.command` | プロファイルの `apiKey.command`(CLI の `--api-key-command` が優先) | `scripts/provider/provider-proxy.mjs:367` | ローカルプロキシのプロバイダーキーを出力するコマンド |
| `OMC_PROVIDER_PROXY_API_KEY_ENV` | 利用者向け | 環境変数名 | プロファイルの `apiKey.env` | プロファイルの `apiKey.env`(CLI の `--api-key-env` が優先) | `scripts/provider/provider-proxy.mjs:369` | ローカルプロキシのプロバイダーキーを持つ環境変数の名前 |
| `OMC_PROVIDER_PROXY_API_KEY_FILE` | 利用者向け | パス | プロファイルの `apiKey.file` | プロファイルの `apiKey.file`(CLI の `--api-key-file` が優先) | `scripts/provider/provider-proxy.mjs:368` | ローカルプロキシのプロバイダーキーを持つファイル |
| `OMC_PROVIDER_PROXY_CLIENT_TOKEN` | 利用者向け | `auto` / `none` / トークン(`A-Za-z0-9._~+/=-` の 8 文字以上) | プロファイルの `proxy.clientToken`、なければ `auto` | プロファイルの `proxy.clientToken`(CLI の `--client-token` が優先) | `scripts/provider/provider-proxy.mjs:392` | プロキシがクライアントに求める資格情報 |
| `OMC_PROVIDER_PROXY_CONNECT_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(1..2^31) | プロファイルの `proxy.connectTimeoutMs`、なければ 30000 | プロファイルの `proxy.connectTimeoutMs` | `scripts/provider/provider-proxy.mjs:347` | プロキシからプロバイダーへの接続の制限時間 |
| `OMC_PROVIDER_PROXY_DIR` | 利用者向け | パス | `<profile stateDir>/proxy` | — | `scripts/provider/lib/proxy-state.cjs:26`(計 2 箇所) | ローカルプロキシの状態ディレクトリ |
| `OMC_PROVIDER_PROXY_HELD_BODY_CAP_BYTES` | 利用者向け | バイト数の整数(1..2^31) | プロファイルの `proxy.heldBodyCapBytes`、なければ 65536 | プロファイルの `proxy.heldBodyCapBytes` | `scripts/provider/provider-proxy.mjs:347` | 429/5xx 応答の本文を保持する量 |
| `OMC_PROVIDER_PROXY_IDLE_TIMEOUT` | 利用者向け | 秒数の整数(0..2^31) | プロファイルの `proxy.idleTimeoutSeconds`、なければ 0(止まらない) | プロファイルの `proxy.idleTimeoutSeconds` | `scripts/provider/provider-proxy.mjs:347` | アイドル状態でプロキシを止めるまでの秒数 |
| `OMC_PROVIDER_PROXY_LOG_MAX_BYTES` | 利用者向け | バイト数の整数(1..2^40) | プロファイルの `proxy.logMaxBytes`、なければ 8 MiB | プロファイルの `proxy.logMaxBytes` | `scripts/provider/provider-proxy.mjs:347` | `proxy.log` をローテートする大きさ |
| `OMC_PROVIDER_PROXY_MAX_BODY_BYTES` | 利用者向け | バイト数の整数(1..2^40) | プロファイルの `proxy.maxBufferedBodyBytes`、なければ 64 MiB | プロファイルの `proxy.maxBufferedBodyBytes` | `scripts/provider/provider-proxy.mjs:347` | 再試行のために保持する要求本文の大きさ |
| `OMC_PROVIDER_PROXY_MAX_CONCURRENCY` | 利用者向け | 整数(1..100000) | プロファイルの `proxy.maxConcurrency`、なければ 4 | プロファイルの `proxy.maxConcurrency` | `scripts/provider/provider-proxy.mjs:347` | プロバイダーへ同時に送る要求の数 |
| `OMC_PROVIDER_PROXY_NON_RETRYABLE_PATTERNS` | 利用者向け | 正規表現文字列の JSON 配列 | プロファイルの `proxy.nonRetryableBodyPatterns`、なければなし | プロファイルの `proxy.nonRetryableBodyPatterns` | `scripts/provider/provider-proxy.mjs:373` | 再試行しない応答本文のパターン |
| `OMC_PROVIDER_PROXY_PORT` | 利用者向け | 整数(0..65535、0 は空きポート) | プロファイルの `proxy.port`、なければ 33177 | プロファイルの `proxy.port` | `scripts/provider/provider-proxy.mjs:347` | プロキシの loopback ポート |
| `OMC_PROVIDER_PROXY_PROFILE` | 利用者向け | 文字列(プロファイル名) | なし | CLI の `--profile` | `scripts/provider/provider-proxy.mjs:306` | プロキシが読むプロバイダーのプロファイル |
| `OMC_PROVIDER_PROXY_RESPONSE_HEADER_TIMEOUT_MS` | 利用者向け | ミリ秒の整数(1..2^31) | プロファイルの `proxy.responseHeaderTimeoutMs`、なければ 300000 | プロファイルの `proxy.responseHeaderTimeoutMs` | `scripts/provider/provider-proxy.mjs:347` | プロバイダーの応答ヘッダーを待つ時間 |
| `OMC_PROVIDER_PROXY_RETRY_AFTER_CAP_MS` | 利用者向け | ミリ秒の整数(0..2^31) | プロファイルの `proxy.retryAfterCapMs`、なければ 120000 | プロファイルの `proxy.retryAfterCapMs` | `scripts/provider/provider-proxy.mjs:347` | 従う `Retry-After` の上限 |
| `OMC_PROVIDER_PROXY_RETRY_BASE_DELAY_MS` | 利用者向け | ミリ秒の整数(1..2^31) | プロファイルの `proxy.retryBaseDelayMs`、なければ 1000 | プロファイルの `proxy.retryBaseDelayMs` | `scripts/provider/provider-proxy.mjs:347` | 再試行の backoff の基準遅延 |
| `OMC_PROVIDER_PROXY_RETRY_JITTER_MS` | 利用者向け | ミリ秒の整数(0..2^31) | プロファイルの `proxy.retryJitterMs`、なければ 0 | プロファイルの `proxy.retryJitterMs` | `scripts/provider/provider-proxy.mjs:347` | 再試行の遅延に加える乱数の幅 |
| `OMC_PROVIDER_PROXY_RETRY_MAX_ATTEMPTS` | 利用者向け | 整数(0..2^31) | プロファイルの `proxy.retryMaxAttempts`、なければ 0(再試行しない) | プロファイルの `proxy.retryMaxAttempts` | `scripts/provider/provider-proxy.mjs:347` | 429/5xx 応答の再試行回数の上限 |
| `OMC_PROVIDER_PROXY_RETRY_MAX_DELAY_MS` | 利用者向け | ミリ秒の整数(1..2^31) | プロファイルの `proxy.retryMaxDelayMs`、なければ 30000 | プロファイルの `proxy.retryMaxDelayMs` | `scripts/provider/provider-proxy.mjs:347` | 再試行の backoff の遅延の上限 |
| `OMC_PROVIDER_PROXY_STOP_GRACE_MS` | 利用者向け | ミリ秒の整数(0..2^31) | プロファイルの `proxy.stopGraceMs`、なければ 2000 | プロファイルの `proxy.stopGraceMs` | `scripts/provider/provider-proxy.mjs:347` | プロキシ停止時の猶予 |
| `OMC_PROVIDER_PROXY_TEST_UPSTREAM` | デバッグ・テスト用 | URL(loopback のみ) | なし | CLI の `--upstream`(これが最優先)。この変数は `OMC_PROVIDER_PROXY_UPSTREAM` とプロファイルの `baseUrl` より優先 | `scripts/provider/provider-proxy.mjs:354` | テスト専用のプロキシの転送先 |
| `OMC_PROVIDER_PROXY_UPSTREAM` | 利用者向け | URL(環境変数から与えるときは loopback のみ) | プロファイルの `baseUrl` | プロファイルの `baseUrl`(CLI の `--upstream` が優先) | `scripts/provider/provider-proxy.mjs:355` | プロキシが転送するプロバイダーの base URL |
| `OMC_PROVIDER_QUOTA_URL` | デバッグ・テスト用 | URL(loopback の origin のみ) | 未設定 | プロファイルの `quota.url`(origin だけを置き換え、パスは `quota.url` から取る) | `scripts/provider/lib/quota.cjs:56` | テスト専用の quota エンドポイントの origin |
| `OMC_PROVIDER_RESCUE` | 利用者向け | `off` / `shadow` / `active` | プロファイルの `rescue.mode`(`off`) | プロファイルの `rescue.mode` | `scripts/provider/lib/hook-rescue.cjs:30` | プロバイダーの rescue フックのモード |
| `OMC_PROVIDER_RESCUE_ADVISOR_LIMIT` | 利用者向け | 0 以上の整数 | プロファイルの `rescue.advisorLimit`(2) | プロファイルの `rescue.advisorLimit` | `scripts/provider/lib/hook-rescue.cjs:32` | rescue フックが求めてよい advisor 相談の回数 |
| `OMC_PROVIDER_RESCUE_THRESHOLD` | 利用者向け | 1 以上の整数 | プロファイルの `rescue.threshold`(2) | プロファイルの `rescue.threshold` | `scripts/provider/lib/hook-rescue.cjs:31` | rescue フックが動くまでの同一シグネチャの失敗回数 |
| `OMC_PROVIDER_ROLES` | 利用者向け | ロール名のカンマ区切り | プロファイルの `roles`(`executor`) | プロファイルの `roles` | `scripts/provider/lib/profile.cjs:382` | プロバイダーで動かすロール |
| `OMC_PROVIDER_SETTINGS_FILE` | 内部用 | パス | 未設定 | — | `scripts/provider/provider-advisor.cjs:189`(計 5 箇所) | プロバイダーセッションの `--settings` の写し |
| `OMC_PROVIDER_SHIM_DIR` | 利用者向け | パス | `<stateDir>/shims`(worker では `<stateDir>/shims-worker`) | — | `scripts/provider/lib/settings.cjs:78`(計 3 箇所) | `PATH` の先頭に置くプロバイダーの shim のディレクトリ |
| `OMC_PROVIDER_SLOT_WAIT_MS` | 利用者向け | 0 以上のミリ秒の整数 | プロファイルの `limits.slotWaitMs`(120000) | プロファイルの `limits.slotWaitMs` | `scripts/provider/lib/profile.cjs:387` | セッション枠の空きを待つ時間 |
| `OMC_PROVIDER_STATE_DIR` | 利用者向け | パス | プロファイルの `stateDir`、なければ `~/.omc/state/provider/<profile>` | プロファイルの `stateDir` | `scripts/provider/lib/profile.cjs:468`(計 3 箇所) | プロバイダーツールの状態ディレクトリ |
| `OMC_PROVIDER_STOP_KILL_MS` | デバッグ・テスト用 | 0 以上のミリ秒の数 | `10000` | — | `scripts/provider/provider-quota-guard.cjs:33` | quota ガードの SIGTERM から SIGKILL までの間隔 |
| `OMC_PROVIDER_STOP_PATTERN` | 利用者向け | 正規表現の文字列 | 未設定(quota ガードは終了コード 2 で終わる) | プロファイルの `quota.stopPattern` | `scripts/provider/lib/profile.cjs:390` | quota を使い切ったときに止めるプロセス |
| `OMC_PROVIDER_TASK_GIT_BIN` | デバッグ・テスト用 | パス | `git` | — | `scripts/provider/provider-task-log.cjs:183` | タスク journal が使う git の差し替え |
| `OMC_PROVIDER_TASK_ID` | 内部用 | 16 進 8 文字 | 未設定(フックは `session-<session_id>` に戻る) | — | `scripts/provider/provider-hook-need.cjs:29`(計 2 箇所) | タスクチームのタスクキー |
| `OMC_PROVIDER_TASK_LOCK_LIMIT_MS` | デバッグ・テスト用 | 正のミリ秒の数 | `10000` | — | `scripts/provider/provider-task.cjs:267` | provider-task のタスクファイルのロック取得の制限時間 |
| `OMC_PROVIDER_TASK_LOG` | 利用者向け | `off` | 有効(`off` 以外のすべて。大文字小文字を区別しない) | — | `scripts/provider/provider-task-log.cjs:300` | `tasks.jsonl` への記録を止める |
| `OMC_PROVIDER_TASK_LOG_MODULE` | デバッグ・テスト用 | パス | `provider-task.cjs` と同じ場所の `provider-task-log.cjs` | — | `scripts/provider/provider-task.cjs:429` | provider-task のタスク journal モジュールの差し替え |
| `OMC_PROVIDER_TASK_LOG_ROTATE_BYTES` | 利用者向け | 正のバイト数 | 8 MiB | — | `scripts/provider/provider-task-log.cjs:311` | `tasks.jsonl` をローテートする大きさ |
| `OMC_PROVIDER_TASK_MODEL` | 内部用 | モデル名 `[A-Za-z0-9][A-Za-z0-9._\-[\]]*` | 未設定(記録、チームの状態ファイル、プロファイルの `worker.model` の順) | プロファイルの `worker.model` | `scripts/provider/provider-worker.cjs:265` | 1 つのプロバイダータスクのモデル |
| `OMC_PROVIDER_TASK_NOW` | デバッグ・テスト用 | エポックミリ秒または ISO 日付 | 実際の時計 | — | `scripts/provider/provider-task.cjs:148` | provider-task の猶予判定に注入する時計 |
| `OMC_PROVIDER_TASK_OMC_BIN` | デバッグ・テスト用 | パス | `omc` | — | `scripts/provider/provider-task.cjs:141` | provider-task が使う omc の差し替え |
| `OMC_PROVIDER_TASK_POLL_MS` | デバッグ・テスト用 | 正のミリ秒の数 | `2000` | — | `scripts/provider/provider-task.cjs:621` | provider-task `_start` がチーム名を待つポーリング間隔 |
| `OMC_PROVIDER_TASK_RESULT_MODULE` | デバッグ・テスト用 | パス | `provider-task.cjs` と同じ場所の `lib/task-result.cjs` | — | `scripts/provider/provider-task.cjs:428` | provider-task の結果評価モジュールの差し替え |
| `OMC_PROVIDER_TASK_START_LOCK_LIMIT_MS` | デバッグ・テスト用 | 正のミリ秒の数 | `300000` | — | `scripts/provider/provider-task.cjs:261` | 開始ロックを生きた所有者が保持してよい時間 |
| `OMC_PROVIDER_TASK_TEAM_BIN` | デバッグ・テスト用 | パス | `provider-task.cjs` と同じ場所の `provider-team.cjs`(node で実行) | — | `scripts/provider/provider-task.cjs:144` | provider-task がチームを起動するコマンドの差し替え |
| `OMC_PROVIDER_WORKER_EFFORT` | 利用者向け | `low` / `medium` / `high` / `xhigh` / `max` | プロファイルの `worker.effort`(`high`) | プロファイルの `worker.effort` | `scripts/provider/lib/profile.cjs:384` | プロバイダーロールの effort |
| `OMC_PROVIDER_WORKER_MODEL` | 利用者向け | 文字列(モデル名) | プロファイルの `worker.model`(`sonnet`) | プロファイルの `worker.model` | `scripts/provider/lib/profile.cjs:383` | プロバイダーロールのモデル |
| `OMX_ASK_ADVISOR_SCRIPT` | 利用者向け | パス(絶対パス、またはパッケージルートからの相対パス) | 未設定 | — | `src/cli/ask.ts:192` | `OMC_ASK_ADVISOR_SCRIPT` の非推奨の別名 |
| `OMX_ASK_ORIGINAL_TASK` | 利用者向け | 文字列 | 未設定 | — | `scripts/run-provider-advisor.js:275` | `OMC_ASK_ORIGINAL_TASK` の非推奨の別名 |
| `PSM_SKIP_PERMISSIONS` | 利用者向け | `"1"` で有効 | `0`(通常の claude) | — | `skills/project-session-manager/lib/tmux.sh:92` | project-session-manager が権限確認なしで claude を起動する |

以下でいうプロファイルとは、
`OMC_PROVIDER_PROFILES_FILE` が指すプロバイダーのプロファイルファイル(既定 `~/.config/claude-omc/providers.jsonc`)の 1 つのプロファイルであり、
OMC の設定ファイルのキーではない。
次の表の「対応する設定キー」の列で「プロファイルの」と書いたものはすべてこのファイルのフィールドを指す。

**`ANTHROPIC_API_KEY`** は API キーの文字列で、既定は未設定である。
OMC の設定キーとは対応せず、HUD の使用量取得で資格情報を選ぶ順序の一つとして使われる。
読み手は `src/cli/index.ts:248` ほか計 7 箇所である。
`omc config --validate` は未設定のとき警告する。
HUD の api-key-source 要素と Kimi の使用量取得がこれを読み、
Kimi では `KIMI_API_KEY`、この変数、`ANTHROPIC_AUTH_TOKEN` の順に探す。
プロバイダーの launcher は、Anthropic 以外のプロバイダーで動く worker の環境からこれを取り除く。

**`ANTHROPIC_AUTH_TOKEN`** は bearer トークンの文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/hud/usage-api.ts:1018` ほか計 3 箇所で、base URL が Z.ai、MiniMax、Kimi のとき、
HUD が使用量の取得に資格情報として使う。
プロバイダーの launcher はプロバイダーセッションにこれを書き込み、Claude の worker からは取り除く。

**`BITBUCKET_APP_PASSWORD`** は文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/providers/bitbucket.ts:11` ほか計 3 箇所で、
`BITBUCKET_USERNAME` と組にして Bitbucket の basic 認証の app password として使う。

**`BITBUCKET_TOKEN`** は bearer トークンの文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/providers/bitbucket.ts:6` ほか計 3 箇所で、Bitbucket API の呼び出しに使う。
ユーザー名と app password の組より先に調べられる。

**`BITBUCKET_USERNAME`** は文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/providers/bitbucket.ts:10` ほか計 3 箇所で、`BITBUCKET_TOKEN` が未設定のとき、
`BITBUCKET_APP_PASSWORD` と組にして Bitbucket の basic 認証のユーザー名として使う。

**`CODEX_HOME`** はパスである。
未設定時、`omc ask` は `.omx/setup-scope.json` が project scope を示すなら `<cwd>/.codex/prompts` を、
そうでなければ `<package>/agents` を使う。
対応する設定キーはない。
読み手は `src/cli/ask.ts:70` ほか計 3 箇所で、
設定されているとき `omc ask` は `<CODEX_HOME>/prompts` からエージェントのプロンプトを読む。
OMC は autoresearch の setup 用の tmux コマンドにもこれを設定する。

**`EXA_API_KEY`** は API キーの文字列で、既定は未設定である。
対応する設定キーは `mcpServers.exa.apiKey` で、
環境変数から作った設定はユーザーとプロジェクトの設定ファイルの後にマージされる。
読み手は `src/config/loader.ts:288` ほか計 3 箇所である。
Exa の MCP サーバーが有効なのにこの変数も `mcpServers.exa.apiKey` もないとき、
`omc config --validate` は警告する。
Exa サーバーの設定はこの値を `exa-mcp-server` に渡す。

**`GITEA_TOKEN`** はトークンの文字列で、未設定時、REST 呼び出しは認証なしで送られ、
認証の確認は false になる。
対応する設定キーはない。
読み手は `src/providers/gitea.ts:76` ほか計 9 箇所で、
Gitea の REST による代替経路に `Authorization: token` として送る。
値があることそのものが Gitea で認証済みであることとしても数えられる。

**`GITEA_URL`** は `validateGiteaUrl` で検証される URL で、未設定時は REST の代替経路が無効である。
対応する設定キーはない。
読み手は `src/providers/gitea.ts:75` ほか計 8 箇所で、
PR を見るための REST の代替経路が使う Gitea サーバーの base URL を指定する。
private や IPv6 の範囲として拒否される URL を与えると、代替経路は無効になる。

**`OMC_ANTIGRAVITY_TIMEOUT_MS`** は 1000 から 3600000 のミリ秒の整数で、未設定時は `300000` である。
対応する設定キーはない。
読み手は `scripts/run-provider-advisor.js:56` で、
`omc ask antigravity` が起動する agy(Antigravity)プロセスの制限時間を決め、
超えると SIGKILL で終了させる。
1000 以上の整数でない値は警告を出して無視され、それより大きい値は 1 時間に丸められる。

**`OMC_ASK_ADVISOR_SCRIPT`** は絶対パスかパッケージルートからの相対パスで、
未設定時はパッケージルートの `scripts/run-provider-advisor.js` である。
対応する設定キーはない。
読み手は `src/cli/ask.ts:187` で、
`omc ask` が選んだプロバイダーに対して実行する advisor スクリプトを差し替える。

**`OMC_INTEROP_TOOLS_ENABLED`** はちょうど `"1"` のとき有効で、未設定時は連携ツールを登録しない。
対応する設定キーはない。
読み手は `src/cli/interop.ts:35` ほか計 3 箇所で、OMX 連携の MCP ツールを登録する。
`OMX_OMC_INTEROP_MODE=active` にはこれが必要で、ないと検証に失敗する。

**`OMC_MUSE_TIMEOUT_MS`** は 1000 から 3600000 のミリ秒の整数で、未設定時は `300000` である。
対応する設定キーはない。
読み手は `scripts/run-provider-advisor.js:57` で、
`omc ask muse` が起動する muse プロセスの制限時間を決め、超えると SIGKILL で終了させる。
1000 以上の整数でない値は警告を出して無視され、それより大きい値は 1 時間に丸められる。

**`OMC_PROVIDER_ADVISOR_CAP_ADVICE`** は文字数を表す正の数で、未設定時は `4000` である。
対応する設定キーはない。
読み手は `scripts/provider/provider-advisor.cjs:398` ほか計 2 箇所で、
advisor の verdict モードで助言文の長さを保護のために制限する。

**`OMC_PROVIDER_ADVISOR_CAP_DIFF_FILE`** は正の数で、未設定時は 24000 文字である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:42` ほか計 2 箇所で、
advisor の入力に 1 ファイルの diff から残す文字数を決める。

**`OMC_PROVIDER_ADVISOR_CAP_FILE`** は正の数で、未設定時は 50000 バイトである。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:39` ほか計 2 箇所で、
advisor の入力で名指しされた 1 ファイルに許すバイト数を決める。
これより大きいファイルは丸ごと外される。

**`OMC_PROVIDER_ADVISOR_CAP_FILES_TOTAL`** は正の数で、未設定時は 200000 バイトである。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:40` ほか計 2 箇所で、
advisor の入力で名指しされたファイル全体に許すバイト数を決める。

**`OMC_PROVIDER_ADVISOR_CAP_FILE_COUNT`** は正の数で、未設定時は `6` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:41` ほか計 2 箇所で、
advisor の入力に埋め込む名指しのファイルの数と、未追跡ファイルの数を決める。

**`OMC_PROVIDER_ADVISOR_CAP_INPUT`** は正の数で、未設定時は 250000 文字である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:38` ほか計 2 箇所で、
advisor の入力全体の厳密な上限を決め、超えた分は末尾から切り詰める。

**`OMC_PROVIDER_ADVISOR_CAP_MATERIAL_HEAD`** は正の数で、未設定時は 1800 文字である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:43` ほか計 2 箇所で、
advisor の入力で長い material フィールドの先頭から残す文字数を決める。

**`OMC_PROVIDER_ADVISOR_CAP_MATERIAL_TAIL`** は正の数で、未設定時は 1200 文字である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:44` ほか計 2 箇所で、
advisor の入力で長い material フィールドの末尾から残す文字数を決める。

**`OMC_PROVIDER_ADVISOR_DIFF_BASE`** は空白を含まず `-` で始まらない git ref で、
未設定時は `HEAD` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:256` ほか計 3 箇所で、
advisor の入力がタスクの diff を計算する基点の ref を決める。

**`OMC_PROVIDER_ADVISOR_EVENT`** は `plan`、`test-failure`、`final`、
`other` のいずれかで、既定は未設定である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-journal.cjs:92` ほか計 2 箇所で、
`--event` が与えられないときの相談のイベントになる。
journal が有効なとき、相談にはイベントが必須になる。

**`OMC_PROVIDER_ADVISOR_INPUT`** は `"1"` だけが有効にし、未設定時は無効である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:32` ほか計 3 箇所で、
整形した advisor 入力(DECISION フィールド、worktree の diff、名指しのファイル)を有効にし、
protocol が与えられていれば verdict モードにする。

**`OMC_PROVIDER_ADVISOR_JOURNAL`** は `"1"` だけが有効にし、未設定時は無効である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-journal.cjs:58` ほか計 3 箇所で、
相談の開始と終了を記録する journal(`advisor.jsonl`)を有効にし、イベントの指定を必須にする。

**`OMC_PROVIDER_ADVISOR_LIMIT`** は `"1"` だけが有効にし、未設定時は無効である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-limit.cjs:41` ほか計 2 箇所で、
タスクごととグループごとの相談回数の上限、および上位モデルの待ち行列を有効にする。

**`OMC_PROVIDER_ADVISOR_LIMIT_FILE`** は絶対パスで、
未設定時は `<stateDir>/advisor-limit.json` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-limit.cjs:42` ほか計 2 箇所で、
advisor の相談回数の上限の状態ファイルを置く場所を決める。

**`OMC_PROVIDER_ADVISOR_LIMIT_PER_GROUP`** は正の整数で、
未設定時はプロファイルの `advisor.limits.perGroup`(既定 4)を使う。
上書きする対象は OMC の設定キーではなく、このプロファイルのフィールドである。
読み手は `scripts/provider/lib/advisor-limit.cjs:53` ほか計 2 箇所で、上限が有効なとき、
グループ(worker の属するチーム)ごとの相談回数の上限を決める。

**`OMC_PROVIDER_ADVISOR_LIMIT_PER_TASK`** は正の整数で、
未設定時はプロファイルの `advisor.limits.perTask`(既定 4)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/advisor-limit.cjs:52` ほか計 2 箇所で、上限が有効なとき、
タスクごとの相談回数の上限を決める。

**`OMC_PROVIDER_ADVISOR_LOG_FILE`** は絶対パスで、未設定時は `<stateDir>/advisor.jsonl` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-journal.cjs:54` ほか計 3 箇所で、
advisor の journal ファイルの場所を決める。
タスクの journal もこれを読む。

**`OMC_PROVIDER_ADVISOR_MODEL`** はプロファイルの `advisor.models` に含まれる値(`opus`、
`sonnet`、`fable`。大文字小文字を区別しない)で、
未設定時はプロファイルの `advisor.defaultModel`(既定 `opus`)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:482` ほか計 2 箇所で、advisor の相談に使うモデルを選ぶ。
`advisor.models` にない値を与えると、advisor は終了コード 2 で拒否する。

**`OMC_PROVIDER_ADVISOR_PROTOCOL`** は `[a-z0-9-]{1,40}` に合う文字列で、
実際に意味を持つのは `plan`、`rescue`、`final` である。
既定は未設定である。
対応する設定キーはない。
読み手は `scripts/provider/provider-advisor.cjs:226` ほか計 2 箇所で、
verdict モードで advisor が演じる役割を選ぶ。
`OMC_PROVIDER_ADVISOR_INPUT=1` のときだけ効き、worker の wrapper は値 `final` を worker に渡さない。

**`OMC_PROVIDER_ADVISOR_QUEUE_WAIT_MS`** は正の整数のミリ秒で、
未設定時はプロファイルの `advisor.limits.queueWaitMs`(既定 15000)を使い、
そのフィールドを上書きする。
読み手は `scripts/provider/provider-advisor.cjs:330` ほか計 2 箇所で、上限が有効なとき、
advisor の相談が上位モデルの待ち行列であきらめるまで待つ時間を決める。

**`OMC_PROVIDER_ADVISOR_TOP_SLOTS`** は正の整数で、
未設定時はプロファイルの `advisor.limits.topSlots`(既定 2)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/advisor-limit.cjs:54` ほか計 2 箇所で、上限が有効なとき、
上位モデルの枠で同時に行える相談の数を決める。

**`OMC_PROVIDER_CLAUDE_BIN`** はパスで、未設定時はプロファイルの `claudeBinary` を使い、
それもなければ生成した shim を除いて `PATH` 上で最初に見つかる `claude` を使う。
プロファイルの `claudeBinary` を上書きする。
読み手は `scripts/provider/lib/settings.cjs:179` で、
launcher、worker の wrapper、provider-task の doctor が起動する本物の claude バイナリを決める。

**`OMC_PROVIDER_FILE_ROOT`** はパスで、未設定時、Bash ガードは `OMC_TEAM_WORKTREE_PATH` を使う。
対応する設定キーはない。
読み手は `scripts/provider/lib/advisor-input.cjs:240` ほか計 3 箇所で、
プロバイダーの Bash ガードと advisor 入力のパス検査がファイルパスの基点にするディレクトリを決める。
両方が設定されているとき、Bash ガードではこの変数が優先するが、
advisor の入力側では `OMC_TEAM_WORKTREE_PATH` が優先する。

**`OMC_PROVIDER_MAX_SESSIONS`** は 1 以上の整数で、
未設定時はプロファイルの `limits.maxSessions`(既定 4)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:386` で、
launcher と worker の wrapper が同時に動かせるプロバイダーセッションの最大数を決める。

**`OMC_PROVIDER_MAX_TOOL_CALLS`** は 0 以上の整数で、
未設定時はプロファイルの `worker.maxToolCalls`(0 は無制限)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:385` ほか計 2 箇所で、
プロバイダー worker のツール呼び出し回数の上限を決め、
ツール呼び出しを数えるフックがそれを超えた呼び出しを拒否する。
worker の wrapper も worker の settings の `env` ブロックにこれを書き込み、フックはそこから読む。

**`OMC_PROVIDER_POOL_DIR`** はパスで、未設定時、quota ガードは終了コード 2 で終わる。
プロファイルの `quota.pool.dir` を上書きする。
読み手は `scripts/provider/lib/profile.cjs:389` で、
quota ガードが一時停止、停止、状態の印のファイルを書くプールのディレクトリを決める。

**`OMC_PROVIDER_PROFILE`** はプロファイル名の文字列で、
未設定時はプロファイルファイルの `defaultProfile` を使い、
それもなければファイルにある唯一のプロファイルを使う。
`defaultProfile` を上書きする。
読み手は `scripts/provider/lib/profile.cjs:416` ほか計 2 箇所で、
プロファイルファイルから使うプロバイダーのプロファイルを選ぶ。
provider-team は読み込んだ名前をペインにも渡す(`scripts/provider/provider-team.cjs:43`)。

**`OMC_PROVIDER_PROFILES_FILE`** はパスで、
未設定時は `$XDG_CONFIG_HOME/claude-omc/providers.jsonc`、
それがなければ `$HOME/.config/claude-omc/providers.jsonc` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/profile.cjs:345` ほか計 2 箇所で、
プロバイダーのプロファイルファイルの場所を決める。
launcher と worker の wrapper は、フックと advisor が同じファイルを読むように、
これを settings の `env` ブロックにも書き込む。

**`OMC_PROVIDER_PROXY_API_KEY_COMMAND`** はコマンドのパスで、
未設定時はプロファイルの `apiKey.command` を使う。
プロファイルのフィールドより環境変数が、環境変数より CLI の `--api-key-command` が優先する。
読み手は `scripts/provider/provider-proxy.mjs:367` で、
その出力をローカルプロキシのプロバイダーキーとして使う。

**`OMC_PROVIDER_PROXY_API_KEY_ENV`** は環境変数の名前で、
未設定時はプロファイルの `apiKey.env` を使う。
プロファイルのフィールドより環境変数が、環境変数より CLI の `--api-key-env` が優先する。
読み手は `scripts/provider/provider-proxy.mjs:369` で、
ローカルプロキシのプロバイダーキーを保持する環境変数の名前を指定する。

**`OMC_PROVIDER_PROXY_API_KEY_FILE`** はパスで、未設定時はプロファイルの `apiKey.file` を使う。
プロファイルのフィールドより環境変数が、環境変数より CLI の `--api-key-file` が優先する。
読み手は `scripts/provider/provider-proxy.mjs:368` で、
ローカルプロキシのプロバイダーキーを保持するファイルを指定する。

**`OMC_PROVIDER_PROXY_CLIENT_TOKEN`** は `auto`、`none`、
または `A-Za-z0-9._~+/=-` からなる 8 文字以上のトークンで、
未設定時はプロファイルの `proxy.clientToken`、それもなければ `auto` である。
CLI の `--client-token` が環境変数より優先する。
読み手は `scripts/provider/provider-proxy.mjs:392` で、
プロキシがクライアントに求める資格情報を決める。

**`OMC_PROVIDER_PROXY_CONNECT_TIMEOUT_MS`** は 1 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.connectTimeoutMs`、それもなければ 30000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシがプロバイダーに接続するときの制限時間を決める。

**`OMC_PROVIDER_PROXY_DIR`** はパスで、未設定時は `<profile stateDir>/proxy` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/proxy-state.cjs:26` ほか計 2 箇所で、
ローカルプロキシの状態ディレクトリを決める。

**`OMC_PROVIDER_PROXY_HELD_BODY_CAP_BYTES`** は 1 から 2^31 のバイト数で、
未設定時はプロファイルの `proxy.heldBodyCapBytes`、それもなければ 65536 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシが 429 や 5xx の応答本文のうち保持する部分の大きさを決める。

**`OMC_PROVIDER_PROXY_IDLE_TIMEOUT`** は 0 から 2^31 の秒数で、
未設定時はプロファイルの `proxy.idleTimeoutSeconds`、それもなければ 0(止まらない)である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
アイドル状態がこの秒数続くとプロキシサーバーを止める。

**`OMC_PROVIDER_PROXY_LOG_MAX_BYTES`** は 1 から 2^40 のバイト数で、
未設定時はプロファイルの `proxy.logMaxBytes`、それもなければ 8 MiB である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、`proxy.log` をローテートする大きさを決める。

**`OMC_PROVIDER_PROXY_MAX_BODY_BYTES`** は 1 から 2^40 のバイト数で、
未設定時はプロファイルの `proxy.maxBufferedBodyBytes`、それもなければ 64 MiB である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシが再試行のために保持する要求本文の大きさを決める。

**`OMC_PROVIDER_PROXY_MAX_CONCURRENCY`** は 1 から 100000 の整数で、
未設定時はプロファイルの `proxy.maxConcurrency`、それもなければ 4 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシからプロバイダーへ同時に送る要求の数を決める。

**`OMC_PROVIDER_PROXY_NON_RETRYABLE_PATTERNS`** は正規表現文字列の JSON 配列で、
未設定時はプロファイルの `proxy.nonRetryableBodyPatterns`、それもなければパターンなしである。
読み手は `scripts/provider/provider-proxy.mjs:373` で、
本文がこれに一致する応答はプロキシが再試行しない。
不正な JSON や不正な正規表現を与えると終了コード 2 で終わる。

**`OMC_PROVIDER_PROXY_PORT`** は 0 から 65535 の整数で、0 は空いているポートを意味する。
未設定時はプロファイルの `proxy.port`、それもなければ 33177 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシが待ち受ける loopback のポートを決める。

**`OMC_PROVIDER_PROXY_PROFILE`** はプロファイル名の文字列で、既定はない。
設定キーはなく、CLI の `--profile` と同じものを指定する。
読み手は `scripts/provider/provider-proxy.mjs:306` で、
プロキシが読むプロバイダーのプロファイルを選ぶ。

**`OMC_PROVIDER_PROXY_RESPONSE_HEADER_TIMEOUT_MS`** は 1 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.responseHeaderTimeoutMs`、それもなければ 300000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシがプロバイダーからの応答ヘッダーを待つ時間を決める。

**`OMC_PROVIDER_PROXY_RETRY_AFTER_CAP_MS`** は 0 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.retryAfterCapMs`、それもなければ 120000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシが従う `Retry-After` の遅延の上限を決める。

**`OMC_PROVIDER_PROXY_RETRY_BASE_DELAY_MS`** は 1 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.retryBaseDelayMs`、それもなければ 1000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシの再試行の backoff の基準遅延を決める。

**`OMC_PROVIDER_PROXY_RETRY_JITTER_MS`** は 0 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.retryJitterMs`、それもなければ 0 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシの再試行の遅延に加える乱数の幅を決める。

**`OMC_PROVIDER_PROXY_RETRY_MAX_ATTEMPTS`** は 0 から 2^31 の整数で、
未設定時はプロファイルの `proxy.retryMaxAttempts`、それもなければ 0(再試行しない)である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
429 や 5xx の応答に対するプロキシの再試行回数の上限を決める。

**`OMC_PROVIDER_PROXY_RETRY_MAX_DELAY_MS`** は 1 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.retryMaxDelayMs`、それもなければ 30000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、
プロキシの再試行の backoff の遅延の上限を決める。
基準遅延より小さい値は基準遅延まで引き上げられる。

**`OMC_PROVIDER_PROXY_STOP_GRACE_MS`** は 0 から 2^31 のミリ秒の整数で、
未設定時はプロファイルの `proxy.stopGraceMs`、それもなければ 2000 である。
読み手は `scripts/provider/provider-proxy.mjs:347` で、プロキシサーバーを止めるときの猶予を決める。

**`OMC_PROVIDER_PROXY_UPSTREAM`** は URL で、環境変数から与える場合は loopback のものに限られる。
未設定時はプロファイルの `baseUrl` を使い、CLI の `--upstream` が環境変数より優先する。
読み手は `scripts/provider/provider-proxy.mjs:355` で、
プロキシが要求を転送するプロバイダーの base URL を決める。

**`OMC_PROVIDER_RESCUE`** は `off`、`shadow`、`active` のいずれかで、
未設定時はプロファイルの `rescue.mode`(既定 `off`)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/hook-rescue.cjs:30` で、
プロバイダーの rescue フックのモードを決める。
`off` は何も登録せず、`shadow` は `rescue.jsonl` に記録するだけで、
`active` は失敗を繰り返すチェック実行を advisor に相談するまで拒否する。
不正な値はメッセージを出して `off` に戻る。
worker の wrapper は worker の settings の `env` ブロックにもこれを書く(`scripts/provider/lib/hook-rescue.cjs:50`)。

**`OMC_PROVIDER_RESCUE_ADVISOR_LIMIT`** は 0 以上の整数で、
未設定時はプロファイルの `rescue.advisorLimit`(既定 2)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/hook-rescue.cjs:32` で、
rescue フックが求めてよい advisor の相談回数を決める。
不正な値はメッセージを出して既定値に戻る。
worker の wrapper は worker の settings の `env` ブロックにもこれを書く(`scripts/provider/lib/hook-rescue.cjs:52`)。

**`OMC_PROVIDER_RESCUE_THRESHOLD`** は 1 以上の整数で、
未設定時はプロファイルの `rescue.threshold`(既定 2)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/hook-rescue.cjs:31` で、
同じシグネチャのチェック実行がこの回数失敗すると rescue フックが動く。
不正な値はメッセージを出して既定値に戻る。
worker の wrapper は worker の settings の `env` ブロックにもこれを書く(`scripts/provider/lib/hook-rescue.cjs:51`)。

**`OMC_PROVIDER_ROLES`** はロール名のカンマ区切りで、
未設定時はプロファイルの `roles`(既定 `executor`)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:382` で、プロバイダーで動かすロールを決める。
リストに `executor` がないと、provider-task の start はタスクを拒否する。

**`OMC_PROVIDER_SHIM_DIR`** はパスで、
未設定時は `<stateDir>/shims`、worker では `<stateDir>/shims-worker` である。
対応する設定キーはない。
読み手は `scripts/provider/lib/settings.cjs:78` ほか計 3 箇所で、
生成したプロバイダーの shim を置き、`PATH` の先頭に加えるディレクトリを決める。
worker の wrapper は worker の settings の `env` ブロックにもこれを書く(`scripts/provider/provider-worker.cjs:173` と `scripts/provider/provider-task.cjs:453`)。

**`OMC_PROVIDER_SLOT_WAIT_MS`** は 0 以上のミリ秒の整数で、
未設定時はプロファイルの `limits.slotWaitMs`(既定 120000)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:387` で、
プロバイダーセッションの開始が空いたセッション枠を待つ時間を決める。

**`OMC_PROVIDER_STATE_DIR`** はパスで、
未設定時はプロファイルの `stateDir`、それもなければ `~/.omc/state/provider/<profile>` である。
プロファイルの `stateDir` を上書きする。
読み手は `scripts/provider/lib/profile.cjs:468` ほか計 3 箇所で、
プロバイダーツールの状態ディレクトリを決める。
フックが見つけられるように settings の `env` ブロックにもコピーされ、
worker の wrapper も worker の settings の `env` ブロックに書く(`scripts/provider/lib/settings.cjs:146`)。

**`OMC_PROVIDER_STOP_PATTERN`** は正規表現の文字列で、
未設定時、quota ガードは終了コード 2 で終わる。
プロファイルの `quota.stopPattern` を上書きする。
読み手は `scripts/provider/lib/profile.cjs:390` で、
quota を使い切ったときに quota ガードが止めるプロセスのパターンを決める。

**`OMC_PROVIDER_TASK_LOG`** は `off`(大文字小文字を区別しない)のとき無効になり、
未設定時を含むそれ以外では有効である。
対応する設定キーはない。
読み手は `scripts/provider/provider-task-log.cjs:300` で、
`off` のとき provider-task-log は `tasks.jsonl` に行を書かない。

**`OMC_PROVIDER_TASK_LOG_ROTATE_BYTES`** は正のバイト数で、未設定時は 8 MiB である。
対応する設定キーはない。
読み手は `scripts/provider/provider-task-log.cjs:311` で、
`tasks.jsonl` がこの大きさに達すると `tasks.jsonl.1` に改名する。
`docs/PROVIDER-WORKERS.md:101` は利用者向けの変数として挙げるが、
`scripts/provider/provider-task-log.cjs:43` のコメントはテストが使うと書いている。

**`OMC_PROVIDER_WORKER_EFFORT`** は `low`、`medium`、`high`、`xhigh`、`max` のいずれかで、
未設定時はプロファイルの `worker.effort`(既定 `high`)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:384` で、
worker の wrapper がプロバイダーのロールに与える effort を決める。

**`OMC_PROVIDER_WORKER_MODEL`** はモデル名の文字列で、
未設定時はプロファイルの `worker.model`(既定 `sonnet`)を使い、そのフィールドを上書きする。
読み手は `scripts/provider/lib/profile.cjs:383` で、
worker の wrapper がプロバイダーのロールに使うモデルを決める。
タスクチームの中では、タスクごとの `OMC_PROVIDER_TASK_MODEL` がこれより優先する。

**`OMX_ASK_ADVISOR_SCRIPT`** は `OMC_ASK_ADVISOR_SCRIPT` の非推奨の別名で、
形式は同じく絶対パスかパッケージルートからの相対パスである。
既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/ask.ts:192` で、正式な変数が空のときだけ使われ、非推奨の警告を出す。

**`OMX_ASK_ORIGINAL_TASK`** は advisor スクリプトにおける `OMC_ASK_ORIGINAL_TASK` の非推奨の別名で、
文字列を取り、既定は未設定である。
対応する設定キーはない。
読み手は `scripts/run-provider-advisor.js:275` で、
正式な変数が空のときだけ使われ、非推奨の警告を出す。
`omc ask` は常に正式な変数を設定するので、
この別名が意味を持つのはスクリプトを直接実行したときだけである。

**`PSM_SKIP_PERMISSIONS`** は `"1"` で有効になり、未設定時は `0`(通常の claude)である。
対応する設定キーはない。
読み手は `skills/project-session-manager/lib/tmux.sh:92` で、
`"1"` のとき project-session-manager は新しい tmux セッションで claude を `--dangerously-skip-permissions` 付きで起動する。

内部用の 8 個は、OMC のプロバイダーツールが自分の子プロセスのために設定する。
**`OMC_PROVIDER`** はプロファイル名を持つ印で、
プロバイダーの launcher がプロバイダーセッションまたは worker の settings の `env` ブロックに書く(`scripts/provider/lib/settings.cjs:141`)。
これがあると Bash ガードとプロバイダーの拒否処理が働き、
Jev の拒否カウンタと ultragoal/persistent-mode の停止解除は解除しなくなり、
provider-team と provider-task は起動を拒否する(読み手 `scripts/lib/jev-denial-counter.mjs:248` ほか計 15 箇所)。
**`OMC_PROVIDER_SETTINGS_FILE`** は同じ launcher(`scripts/provider/lib/settings.cjs:142`)が書くプロバイダーセッションの `--settings` の写しのパスで、
launcher は入れ子の claude 呼び出しにこれを加え、
ガードと advisor は自分のセッションを見分けるのに使う(`scripts/provider/provider-advisor.cjs:189`)。
**`OMC_PROVIDER_GUARD`** は `scripts/provider/lib/settings.cjs:145` がプロファイルの `guard.*` から組み立てる JSON で、
プロバイダーの Bash ガード(`scripts/provider/provider-bash-guard.cjs:36`)が禁止と許可のコマンド、
保護するパターンとパスとして読む。
未設定時は汎用の組み込み値を使う。
**`OMC_ALLOW_LOOPBACK_PROXY_PORT`** はプロバイダーの launcher がローカルプロキシを動かしている間、
`scripts/provider/lib/settings.cjs:148` で settings の `env` ブロックに書くポート番号(1 から 65535、
範囲外は無視)で、`src/config/models.ts:9` はこれを見て、
そのポートの loopback を指す `ANTHROPIC_BASE_URL` を許す。
この URL は anthropic.com ではないので、forceInherit の自動検出は依然として有効になる。
タスクと advisor の受け渡しでは、
**`OMC_PROVIDER_ADVISOR_COMMAND`** が `scripts/provider/provider-worker.cjs:228` がプロファイルの `advisor.commandName` から設定するコマンド名(既定 `provider-advisor`)で、
rescue フック(`scripts/provider/provider-hook-rescue.cjs:90`)が worker 向けのメッセージに表示する。
**`OMC_PROVIDER_TASK_ID`** は `scripts/provider/lib/hook-rescue.cjs:56` が設定する 16 進 8 文字のタスクキーで、
need フック(`scripts/provider/provider-hook-need.cjs:29`)と rescue フックがタスクごとのカウンタを保つのに使う。
未設定ならフックは `session-<session_id>` を使う。
**`OMC_PROVIDER_TASK_MODEL`** は `scripts/provider/provider-task.cjs:708` が設定し、
provider-task の `_start` から provider-team を経てペインに渡る 1 タスク分のモデルで、
`ptask-<id>` という名前のチームの中でだけ尊重される(`scripts/provider/provider-worker.cjs:265`)。
未設定なら記録、チームの状態ファイル、プロファイルの `worker.model` の順に探す。
**`OMC_ASK_ORIGINAL_TASK`** は `src/cli/ask.ts:243` が設定する利用者の元のプロンプトで、
advisor スクリプト(`scripts/run-provider-advisor.js:270`)は、
ロールの文章を前置したプロンプトではなくこちらを成果物の slug と記録上の元タスクに使う。
`README.md:443` と `docs/REFERENCE.md:630` は利用者が設定する正式な変数として挙げているが、
`omc ask` は子の環境でこの値を常に呼び出しのプロンプトで上書きするので、
利用者の値が効くのはスクリプトを直接実行したときだけである。

デバッグ・テスト用の 17 個は、テストや差し替えのための入口である。
**`OMC_PROVIDER_API_KEY_FILE`** と **`OMC_PROVIDER_BASE_URL`** はテスト専用で、
プロファイルの `apiKey.file` と `baseUrl` を置き換える(`scripts/provider/lib/profile.cjs:430`、`:449`)。
両者は組で使い、base URL は loopback のホストに限られ、片方だけの設定はエラーになる。
**`OMC_PROVIDER_PROXY_TEST_UPSTREAM`**(`scripts/provider/provider-proxy.mjs:354`)はテスト専用の loopback の転送先で、
`OMC_PROVIDER_PROXY_UPSTREAM` とプロファイルの `baseUrl` より優先し、
CLI の `--upstream` だけがこれより優先する。
**`OMC_PROVIDER_QUOTA_URL`**(`scripts/provider/lib/quota.cjs:56`)はテスト専用の loopback の origin で、
プロファイルの `quota.url` の origin だけを置き換える。
**`OMC_PROVIDER_ADVISOR_CLAUDE_BIN`**(`scripts/provider/provider-advisor.cjs:174`)は provider-advisor が相談に使う Claude バイナリ、
**`OMC_PROVIDER_ADVISOR_ROLE_FILE`**(`:229`)は advisor のシステムプロンプトを置き換える平文の役割ファイル、
**`OMC_PROVIDER_ADVISOR_TIMEOUT_MS`**(`:92`)は 1 回の相談の制限時間で、
それぞれプロファイルの `advisor.claudeBinary`、`advisor.roleFile`、
`advisor.timeoutSeconds` を上書きする。
**`OMC_PROVIDER_STOP_KILL_MS`**(`scripts/provider/provider-quota-guard.cjs:33`、
既定 10000)は quota ガードがプロセスを止めるときの SIGTERM から SIGKILL までの間隔で、
不正な値は例外になる。
**`OMC_PROVIDER_TASK_GIT_BIN`**(`scripts/provider/provider-task-log.cjs:183`)はタスク journal が使う git を、
**`OMC_PROVIDER_TASK_OMC_BIN`**(`scripts/provider/provider-task.cjs:141`)と **`OMC_PROVIDER_TASK_TEAM_BIN`**(`:144`)は provider-task が使う omc とチーム起動コマンドを、
**`OMC_PROVIDER_TASK_LOG_MODULE`**(`:429`)と **`OMC_PROVIDER_TASK_RESULT_MODULE`**(`:428`)はタスク journal と結果評価のモジュールを差し替える。
**`OMC_PROVIDER_TASK_NOW`**(`:148`)は provider-task の status と result で、
見つからない OMC タスクの猶予期間を判定する時計を注入する。
**`OMC_PROVIDER_TASK_LOCK_LIMIT_MS`**(`:267`、既定 10000)はタスクファイルのロック取得の制限時間、
**`OMC_PROVIDER_TASK_START_LOCK_LIMIT_MS`**(`:261`、既定 300000)は生きた所有者が開始ロックを保持してよい時間、
**`OMC_PROVIDER_TASK_POLL_MS`**(`:621`、既定 2000)は `_start` がチーム名を待つポーリング間隔である。

---

### 自動更新とインストール(12)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `CLAUDECODE_SESSION_ID` | 利用者向け | セッション ID 文字列 | 未設定 | — | `src/features/auto-update.ts:463`(計 6 箇所) | Claude セッションの検出と cancel skill の予備のセッション ID |
| `CLAUDE_CODE_ENTRYPOINT` | 利用者向け | 文字列(空でない任意の値) | 未設定 | — | `src/features/auto-update.ts:458` | Claude Code 内で動いていることの検出 |
| `CLAUDE_SESSION_ID` | 利用者向け | セッション ID 文字列 | 未設定 | — | `src/features/auto-update.ts:463`(計 7 箇所) | Claude セッションの検出と cancel skill のセッション ID |
| `GH_TOKEN` | 利用者向け | 文字列(GitHub トークン) | 未設定(GitHub API を認証なしで呼ぶ) | — | `src/features/auto-update.ts:833`(計 3 箇所) | 自動更新のリリース検索に使う GitHub トークン |
| `GITHUB_TOKEN` | 利用者向け | 文字列(GitHub トークン) | 未設定(GitHub API を認証なしで呼ぶ) | — | `src/features/auto-update.ts:833`(計 4 箇所) | 認証付きの GitHub API 呼び出しのトークン |
| `OMC_MCP_REGISTRY_PATH` | 利用者向け | ファイルパス(前後の空白を除く) | `$OMC config root/mcp-registry.json` | — | `src/installer/mcp-registry.ts:55`(計 3 箇所) | 統合 MCP レジストリファイルの場所 |
| `OMC_REPAIR_PLUGIN_CACHE_PLATFORM` | デバッグ・テスト用 | プラットフォーム文字列(例 `win32`) | `process.platform` | — | `scripts/repair-plugin-cache.mjs:194` | plugin キャッシュ修復スクリプトが想定するプラットフォーム |
| `OMC_SETUP_REEXEC_DEPTH` | 内部用 | 整数 | `0` | — | `scripts/setup-claude-md.sh:215` | `setup-claude-md.sh` の再実行の深さ |
| `OMC_UPDATE_PLUGIN_CACHE_SYNCED` | 内部用 | `"1"` / `"0"` | 未設定 | — | `src/features/auto-update.ts:980` | plugin キャッシュが同期済みであることを再実行先に伝える |
| `OMC_UPDATE_RECONCILE` | 内部用 | `"1"` | 未設定 | — | `src/features/auto-update.ts:980`(計 2 箇所) | 再実行した更新プロセスであることの印 |
| `OMC_UPDATE_REGISTRY_BASE` | デバッグ・テスト用 | URL | `https://registry.npmjs.org` | — | `scripts/session-start.mjs:1336`(計 2 箇所) | セッション開始時の更新確認に使う npm registry |
| `USER_TYPE` | 利用者向け | ちょうど `"ant"` | 未設定 | — | `src/utils/skininthegamebros-user.ts:2`(計 4 箇所) | 一部の skill の解放(現在の一覧は空) |

**`CLAUDECODE_SESSION_ID`** はセッション ID の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/features/auto-update.ts:463` ほか計 6 箇所で、`CLAUDE_SESSION_ID` の次の候補として、
自動更新が Claude のセッション内で動いているかを判定し、cancel skill がセッションを探すのに使う。
`skills/cancel/SKILL.md:92` は `OMC_SESSION_ID`、
`CLAUDE_SESSION_ID`、`CLAUDECODE_SESSION_ID` の順を挙げるが、
`src/features/auto-update.ts:463` が読むのは `CLAUDE_SESSION_ID` と `CLAUDECODE_SESSION_ID` だけである。

**`CLAUDE_CODE_ENTRYPOINT`** は空でない任意の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/features/auto-update.ts:458` で、
値があると自動更新はプロセスが Claude Code の中で動いているとみなす。
OMC 自身も、自分が起動する子の claude プロセス(session-summary、autoresearch の setup)にこれを設定する。

**`CLAUDE_SESSION_ID`** はセッション ID の文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `src/features/auto-update.ts:463` ほか計 7 箇所で、
空でない値があると自動更新はプロセスが Claude のセッション内で動いているとみなす。
cancel skill は `OMC_SESSION_ID` の次にこれを読む。

**`GH_TOKEN`** は GitHub トークンの文字列で、未設定時は GitHub API を認証なしで呼ぶ。
対応する設定キーはない。
読み手は `src/features/auto-update.ts:833` ほか計 3 箇所で、
自動更新のリリース検索ではこれを `GITHUB_TOKEN` より先に使う。
`src/lib/featured-contributors.ts` は逆に `GITHUB_TOKEN` を先に、これを後に読む。

**`GITHUB_TOKEN`** は GitHub トークンの文字列で、未設定時は GitHub API を認証なしで呼ぶ。
対応する設定キーはない。
読み手は `src/features/auto-update.ts:833` ほか計 4 箇所で、
自動更新では `GH_TOKEN` の次の候補として認証付きの GitHub API 呼び出しに使う。
`src/lib/featured-contributors.ts` と `scripts/release.ts` はこれを先に読む。

**`OMC_MCP_REGISTRY_PATH`** は前後の空白を除いたファイルパスで、
未設定時は `$OMC config root/mcp-registry.json` である。
対応する設定キーはない。
読み手は `src/installer/mcp-registry.ts:55` ほか計 3 箇所で、
installer が Claude と Codex の MCP 設定へ同期する統合 MCP レジストリファイルの場所を上書きする。

**`USER_TYPE`** はちょうど `"ant"` のとき意味を持ち、既定は未設定である。
対応する設定キーはない。
読み手は `src/utils/skininthegamebros-user.ts:2` ほか計 4 箇所で、値が `"ant"` のとき、
インストールと委譲の際に entitlement manifest の `skininthegamebrosOnlySkills` に挙がった skill を解放する。
このコミットではその一覧は空である。

内部用の 3 個は OMC が自分で設定する。
**`OMC_SETUP_REEXEC_DEPTH`** は `scripts/setup-claude-md.sh:220` が再実行のたびに増やす深さで、
`:215` で読み、2 を超えるとエラーで中止する。
未設定時は `0` である。
**`OMC_UPDATE_RECONCILE`** は `src/features/auto-update.ts:1183`(親プロセスも `:1166` で設定)が設定する `"1"` で、
新しいコードで reconcile を行う再実行した更新プロセスであることを示し、再実行が無限に続くのを防ぐ。
**`OMC_UPDATE_PLUGIN_CACHE_SYNCED`** は `src/features/auto-update.ts:1184` が設定する `"1"` または `"0"` で、
plugin キャッシュが同期済みであることを再実行先に伝え、reconcile はその段階を省く。
2 つとも `src/features/auto-update.ts:980` で読まれる。

デバッグ・テスト用の 2 個のうち、
**`OMC_REPAIR_PLUGIN_CACHE_PLATFORM`** は plugin キャッシュの修復スクリプトが `hooks.json` を書き換えるときに想定するプラットフォーム(例 `win32`)を上書きする(`scripts/repair-plugin-cache.mjs:194`、
既定は `process.platform`)。
**`OMC_UPDATE_REGISTRY_BASE`** はセッション開始時の更新確認が使う npm registry の base URL を置き換える(`scripts/session-start.mjs:1336`、
既定 `https://registry.npmjs.org`)。
コードのコメントは、テストがオフラインとタイムアウトを再現するために使うと書いているが、
値が設定されていれば常に従う。

---

### LSP とツール(10)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `JAVA` | 利用者向け | java 実行ファイルのパス | `PATH` 上の `java` | — | `skills/statechart/scripts/run.ts:260` | statechart skill が TLC の実行に使う Java |
| `OMC_BRIDGE_SCRIPT` | 利用者向け | `gyoshu_bridge.py` という名前のファイルのパス | パッケージの隣の `bridge/gyoshu_bridge.py` を自動検出 | — | `src/tools/python-repl/bridge-manager.ts:93`(計 2 箇所) | Python REPL の bridge スクリプト |
| `OMC_DISABLE_TOOLS` | 利用者向け | ツールグループ名のカンマ区切り(`lsp`、`ast`、`python`、`python-repl`、`trace`、`state`、`notepad`、`memory`、`project-memory`、`skills`、`interop`、`codex`、`gemini`、`antigravity`、`shared-memory`、`deepinit`、`wiki`、`task-list`) | 未設定(すべてのグループを登録) | — | `src/mcp/disable-tools.ts:44` | OMC の MCP ツールグループを隠す |
| `OMC_LSP_CONTAINER_ID` | 利用者向け | コンテナ ID 文字列(前後の空白を除く) | 未設定(workspace の一致で動いている devcontainer を自動検出) | — | `src/tools/lsp/devcontainer.ts:56` | LSP ツールが使うコンテナ |
| `OMC_LSP_IDLE_CHECK_INTERVAL_MS` | 利用者向け | 正の整数のミリ秒(上限 2147483647。不正な値は既定値) | `60000` | — | `src/tools/lsp/client.ts:1288` | アイドルな LSP クライアントを調べる間隔 |
| `OMC_LSP_IDLE_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(上限 2147483647。不正な値は既定値) | `300000` | — | `src/tools/lsp/client.ts:1286` | アイドルな LSP クライアントを切断するまでの時間 |
| `OMC_LSP_TIMEOUT_MS` | 利用者向け | 正の整数のミリ秒(上限 2147483647。不正な値は既定値) | `15000` | — | `src/tools/lsp/client.ts:71` | LSP 要求の基準タイムアウト |
| `OMC_PYTHON_LSP` | 利用者向け | `"basedpyright"` | 既定の Python 言語サーバー | — | `src/tools/lsp/servers.ts:255` | Python の言語サーバーの選択 |
| `OMC_TASK_LIST` | 利用者向け | `"1"` | 未設定(`task_list` ツールは登録されず、状態フックは何も書かない) | — | `src/mcp/omc-tools-server.ts:56`(計 5 箇所) | opt-in の `task_list` ツールとタスク一覧の保存 |
| `TLA2TOOLS` | 利用者向け | `tla2tools.jar` のパス | 未設定(mise で TLC を探す) | — | `skills/statechart/scripts/run.ts:260` | statechart skill の TLC 実行に使う jar |

**`JAVA`** は java 実行ファイルのパスで、未設定時は `PATH` 上の `java` を使う。
対応する設定キーはない。
読み手は `skills/statechart/scripts/run.ts:260` で、`TLA2TOOLS` が設定されているとき、
statechart skill が TLC を動かすのに使う Java のバイナリを決める。

**`OMC_BRIDGE_SCRIPT`** は `gyoshu_bridge.py` という名前のファイルのパスで、
未設定時はパッケージの隣にある `bridge/gyoshu_bridge.py` を自動で探す。
対応する設定キーはない。
読み手は `src/tools/python-repl/bridge-manager.ts:93` ほか計 2 箇所で、
Python REPL の bridge スクリプトを差し替える。
ファイル名が `gyoshu_bridge.py` でないときやファイルがないときは例外を投げる。

**`OMC_DISABLE_TOOLS`** はツールグループ名のカンマ区切りで、使える名前は `lsp`、`ast`、`python`、
`python-repl`、`trace`、`state`、`notepad`、`memory`、`project-memory`、`skills`、`interop`、
`codex`、`gemini`、`antigravity`、`shared-memory`、`deepinit`、`wiki`、`task-list` である。
未設定時はすべてのグループを登録する。
対応する設定キーはない。
読み手は `src/mcp/disable-tools.ts:44` で、
挙げたグループを単体の MCP サーバーとプロセス内の MCP サーバーの両方から隠す。
知らない名前は何も言わずに無視される。

**`OMC_LSP_CONTAINER_ID`** は前後の空白を除いたコンテナ ID の文字列で、
未設定時は workspace の一致を基準に動いている devcontainer を自動で探す。
対応する設定キーはない。
読み手は `src/tools/lsp/devcontainer.ts:56` で、動いているコンテナを採点して選ぶ代わりに、
LSP ツールが言語サーバーを使うコンテナをこの値に固定する。

**`OMC_LSP_IDLE_CHECK_INTERVAL_MS`** は上限 2147483647 の正の整数のミリ秒で、
不正な値と未設定時は `60000` である。
対応する設定キーはない。
読み手は `src/tools/lsp/client.ts:1288` で、
LSP クライアントの管理側がアイドルな言語サーバーのクライアントを調べる間隔を決める。

**`OMC_LSP_IDLE_TIMEOUT_MS`** は上限 2147483647 の正の整数のミリ秒で、
不正な値と未設定時は `300000` である。
対応する設定キーはない。
読み手は `src/tools/lsp/client.ts:1286` で、LSP クライアントがこの時間アイドルのままだと切断する。

**`OMC_LSP_TIMEOUT_MS`** は上限 2147483647 の正の整数のミリ秒で、
不正な値と未設定時は `15000` である。
対応する設定キーはない。
読み手は `src/tools/lsp/client.ts:71` で、LSP 要求の基準タイムアウトを決める。
initialize 要求には、この値とサーバー自身の `initializeTimeoutMs` の大きい方を使う。

**`OMC_PYTHON_LSP`** はちょうど `"basedpyright"` のときだけ意味を持ち、
未設定時は既定の Python 言語サーバーを使う。
対応する設定キーはない。
読み手は `src/tools/lsp/servers.ts:255` で、
この値のとき Python の言語サーバーとして basedpyright を選ぶ。

**`OMC_TASK_LIST`** は `"1"` を取り、未設定時は `task_list` MCP ツールが登録されず、
状態フックも何も書かない。
対応する設定キーはない。
読み手は `src/mcp/omc-tools-server.ts:56` ほか計 5 箇所で、
`"1"` のとき opt-in の `task_list` ツールを MCP サーバーに登録し、
jev-task-list フックがエージェントのタスク一覧を保存できるようにする。

**`TLA2TOOLS`** は `tla2tools.jar` のパスで、
未設定時は mise でインストールされたツールから TLC を探す。
対応する設定キーはない。
読み手は `skills/statechart/scripts/run.ts:260` で、
statechart skill の TLC 実行に使う jar を指定する。

---

### その他(61)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `ANTHROPIC_1M_CONTEXT` | 利用者向け | 真偽値 `"true"`(完全一致) | 未設定(200000 トークンの文脈を想定) | — | `src/hooks/preemptive-compaction/constants.ts:38` | preemptive-compaction が 1M トークンの文脈を想定する |
| `CLAUDECODE` | 利用者向け | 空でない任意の値(Claude Code が `"1"` を設定) | 未設定 | — | `src/cli/launch.ts:1627` | 入れ子の Claude Code セッションの検出 |
| `OMC_AGENT_EXTRA_DISALLOWED_TOOLS` | 利用者向け | ツール名またはパターンのカンマ区切り(`desktop` は 8 個のデスクトップアプリ用パターンに展開) | 未設定(何も追加しない) | エージェント定義の `disallowedTools`(追加するだけで削除はしない) | `src/agents/utils.ts:363` | 全エージェントの `disallowedTools` に追加するツール |
| `OMC_ALIAS_NO_WARNING` | 利用者向け | 真偽値風 `1` / `true` / `on` / `enabled` / `yes`(抑止)、`0` / `false` / `off` / `disabled` / `no`(表示) | 未設定(警告を表示) | — | `src/workflow/alias-resolver.ts:119` | workflow の別名の非推奨警告を止める 3 番目の候補 |
| `OMC_ALIAS_RESOLVER_ENABLED` | 利用者向け | 真偽値風 `0` / `false` / `off` / `disabled` または `1` / `true` / `on` / `enabled` | 有効 | — | `src/workflow/alias-resolver.ts:103` | Tier-0 workflow の別名解決の有効と無効 |
| `OMC_ALIAS_WARNINGS` | 利用者向け | 真偽値風。`0` / `false` / `off` / `disabled` / `no` は抑止、真の値は表示 | 未設定(警告を表示) | — | `src/workflow/alias-resolver.ts:119`(計 2 箇所) | workflow の別名の非推奨警告の最優先の切り替え |
| `OMC_ALIAS_WARNINGS_DISABLED` | 利用者向け | ちょうど `"1"` | 未設定(警告を表示) | — | `src/workflow/alias-resolver.ts:131` | workflow の別名の非推奨警告を止める最後の候補 |
| `OMC_ALIAS_WARNING_OPT_OUT` | 利用者向け | 真偽値風 `1` / `true` / `on` / `enabled` / `yes`(抑止)、`0` / `false` / `off` / `disabled` / `no`(表示) | 未設定(警告を表示) | — | `src/workflow/alias-resolver.ts:119` | workflow の別名の非推奨警告を止める 2 番目の候補 |
| `OMC_CLI_SKIP_PARSE` | 内部用 | 空でない任意の値 | 未設定(CLI は argv を解析する) | — | `src/cli/index.ts:1660` | CLI モジュールの import 時に argv を解析しない |
| `OMC_DAEMON_CONFIG_FILE` | 内部用 | パス(JSON ファイル、モード 0600) | 未設定(daemon は設定なしで終了) | — | `src/features/rate-limit-wait/daemon.ts:601` | rate-limit-wait daemon が起動時に読む設定ファイル |
| `OMC_DAILY_CHAIN_LIMIT` | 利用者向け | 1 以上の整数(小数は切り捨て。不正な値や 1 未満は既定値) | `10` | — | `src/hooks/session-end/guardrails.ts:30` | 1 日あたりの factory chain の起動数の上限 |
| `OMC_DEBUG` | デバッグ・テスト用 | `"1"` / `"true"` は全範囲、範囲名のカンマ区切りはその範囲、`""` / `"0"` / `"false"` は無効。HUD と自動更新の多くの箇所は空でない値をすべて有効とみなす | 未設定(無効) | — | `src/features/auto-update.ts:1333`(計 26 箇所) | デバッグ出力を stderr に出す |
| `OMC_DISABLE_ALIAS_RESOLVER` | 利用者向け | ちょうど `"1"` | 未設定(別名解決は有効) | — | `src/workflow/alias-resolver.ts:110` | workflow の別名解決を止める汎用の切り替え |
| `OMC_FACTORY_HMAC_SECRET` | 利用者向け | 文字列(資格情報) | 未設定(`omc factory listen` は起動を拒否) | — | `src/cli/commands/factory.ts:60` | factory の受け口が webhook の署名を検証する共有鍵 |
| `OMC_FREE_MEMORY_THRESHOLD` | 利用者向け | 0 以上の安全な整数の MB(`Number()` で解釈するので `1e3` は 1000。不正な値は既定値) | `256` | `HostLoadGateConfig.freeMemoryThreshold`(コードからの上書きが環境変数の後に適用される) | `src/lib/host-load-gate.ts:100` | host load gate の空きメモリの下限 |
| `OMC_GRAPH_GC` | 利用者向け | ちょうど `"1"` | 未設定(`omc graph gc` は dry run) | — | `src/graph/runtime/run-gc-cli.ts:93` | `omc graph gc` で実際に削除と修復をする |
| `OMC_GRAPH_REPAIR_TORN_WAL` | 利用者向け | ちょうど `"1"` | 未設定(修復しない。`--repair-torn-wal` でも有効) | — | `src/graph/runtime/run-gc-cli.ts:94` | 途中で切れた journal の最終行を退避する |
| `OMC_GRAPH_RETENTION_DAYS` | 利用者向け | 整数 1..36500(不正な値は終了コード 2) | `7` | CLI の `omc graph gc --retention-days` | `src/graph/runtime/run-gc-cli.ts:91` | 終了済みの graph run を保持する日数 |
| `OMC_GRAPH_RUNS_ROOT` | 利用者向け | パス(名前は `.omc/graph-runs` でなければならない) | `.omc/graph-runs` | CLI の `omc graph gc --runs-root` | `src/graph/runtime/run-gc-cli.ts:87` | `omc graph gc` が走査する run のルート |
| `OMC_GRAPH_SIGNAL_CLEANUP` | 利用者向け | ちょうど `"1"` | 未設定(`omc graph run` はシグナルを処理しない) | — | `src/graph/runtime/executors/command.ts:44` | `omc graph run` の SIGINT/SIGTERM 処理 |
| `OMC_HOST_LOAD_GATE_DISABLED` | 利用者向け | 空でない任意の値(`0` や `false` も含む) | 未設定(gate は有効) | — | `src/lib/host-load-gate.ts:80` | host load gate を無効にする |
| `OMC_HOST_LOAD_THRESHOLD` | 利用者向け | 0 以上の有限の浮動小数(1 分平均の負荷。不正な値は既定値) | CPU コア数の 80% | `HostLoadGateConfig.cpuLoadThreshold`(コードからの上書きが環境変数の後に適用される) | `src/lib/host-load-gate.ts:103` | host load gate の CPU 負荷のしきい値 |
| `OMC_MAX_SIBLING_SESSIONS` | 利用者向け | 0 以上の安全な整数(不正な値は既定値) | `8` | `HostLoadGateConfig.maxSiblingSessions`(コードからの上書きが環境変数の後に適用される) | `src/lib/host-load-gate.ts:107` | host load gate の同時セッション数の上限 |
| `OMC_PROJECT_MEMORY_FRAME` | 利用者向け | `"1"` / `"true"` | 無効 | — | `src/hooks/project-memory/formatter.ts:68`(計 2 箇所) | 挿入する project memory の要約を枠で囲む |
| `OMC_REVIEW_GATE_CONTEXT` | 利用者向け | 文字列(例 `commit`) | 未設定 | — | `scripts/review-gate.mjs:15`(計 2 箇所) | `scripts/review-gate.mjs` の文脈 |
| `OMC_SECURITY` | 利用者向け | `"strict"` | 無効(既定のセキュリティ設定) | セキュリティ設定ファイル(strict のときファイルは制限を強めることしかできない) | `src/lib/security-config.ts:112`(計 3 箇所) | 厳格なセキュリティ上書き |
| `OMC_TEST_BETTER_SQLITE3_LOAD_FAILURE` | デバッグ・テスト用 | `"1"` | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:110`(計 5 箇所) | better-sqlite3 の読み込み失敗を再現 |
| `OMC_TEST_BOOT_ID` | デバッグ・テスト用 | 文字列 | 未設定(通常の動作) | — | `src/hooks/bridge.ts:276` | `/proc` から読む Linux の boot id を置き換える |
| `OMC_TEST_CONDITIONAL_CLEAR_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:735`(計 2 箇所) | 条件付き clear の直前に書き込む内容 |
| `OMC_TEST_CONDITIONAL_CLEAR_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:735` | 条件付き clear の直前に書き換える状態ファイル |
| `OMC_TEST_CONDITIONAL_CREATE_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:843`(計 2 箇所) | 条件付き create の直前に書き込む内容 |
| `OMC_TEST_CONDITIONAL_CREATE_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:843` | 条件付き create の直前に書き換える状態ファイル |
| `OMC_TEST_CONDITIONAL_WRITE_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:793`(計 2 箇所) | 条件付き write の直前に書き込む内容 |
| `OMC_TEST_CONDITIONAL_WRITE_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:793` | 条件付き write の直前に書き換える状態ファイル |
| `OMC_TEST_EMERGENCY_CAPTURE_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1507`(計 6 箇所) | 緊急の状態取得の間に書き込む内容 |
| `OMC_TEST_EMERGENCY_CAPTURE_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1507`(計 3 箇所) | 緊急の状態取得の間に書き換えるファイル |
| `OMC_TEST_EMERGENCY_CRASH_PHASE` | デバッグ・テスト用 | 段階名の文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1479` | 緊急処理を指定した段階で止める |
| `OMC_TEST_EMERGENCY_PROCESS_START_UNKNOWN_PID` | デバッグ・テスト用 | PID | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:272`(計 3 箇所) | 指定 PID のプロセス開始時刻を不明として返す |
| `OMC_TEST_EMERGENCY_RECOVERY_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1324`(計 2 箇所) | 緊急の回復の間に書き込む内容 |
| `OMC_TEST_EMERGENCY_RECOVERY_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1324` | 緊急の回復の間に書き換えるファイル |
| `OMC_TEST_EMERGENCY_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1496`(計 2 箇所) | 緊急の書き込み経路で書き込む内容 |
| `OMC_TEST_EMERGENCY_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1496` | 緊急の書き込み経路で書き換えるファイル |
| `OMC_TEST_FLOCK_AVAILABLE` | デバッグ・テスト用 | `"0"` | 未設定(通常の動作) | — | `src/hooks/autopilot/named-workflow-resume-validator.ts:98`(計 2 箇所) | flock がないものとして振る舞う |
| `OMC_TEST_GENERATION_CLEAR_REPLACEMENT_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1159`(計 2 箇所) | 世代確認付き clear の直前に書き込む内容 |
| `OMC_TEST_GENERATION_CLEAR_REPLACEMENT_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `src/lib/mode-state-io.ts:1158` | 世代確認付き clear の直前に書き換える状態ファイル |
| `OMC_TEST_TERMINAL_CLEANUP_REPLACEMENTS_BASE64` | デバッグ・テスト用 | base64 化した JSON 配列 | 未設定(通常の動作) | — | `src/hooks/persistent-mode/index.ts:132`(計 2 箇所) | persistent-mode の終了時後片付けの直前に書くファイル群 |
| `OMC_TEST_TOOL_FAILURE_DEFERRED_CLEANUP_READY_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `scripts/session-start.mjs:383`(計 2 箇所) | 遅延した tool-failure の後片付けの準備完了を知らせるファイル |
| `OMC_TEST_TOOL_FAILURE_FINAL_SCAN_READY_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `scripts/session-start.mjs:367` | 最終走査が一時停止点に達したことを知らせるファイル |
| `OMC_TEST_TOOL_FAILURE_FINAL_SCAN_RELEASE_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `scripts/session-start.mjs:367` | 最終走査の再開を待つファイル |
| `OMC_TEST_TOOL_FAILURE_INITIAL_SCAN_READY_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `scripts/session-start.mjs:367` | 初回走査が一時停止点に達したことを知らせるファイル |
| `OMC_TEST_TOOL_FAILURE_INITIAL_SCAN_RELEASE_PATH` | デバッグ・テスト用 | パス | 未設定(通常の動作) | — | `scripts/session-start.mjs:367` | 初回走査の再開を待つファイル |
| `OMC_TEST_TOOL_FAILURE_LOCK_WAIT_MS` | デバッグ・テスト用 | 0 より大きいミリ秒の整数 | 未設定(通常の動作) | — | `scripts/session-start.mjs:151`(計 2 箇所) | tool-failure 後のロック待ちを短くする |
| `OMC_TEST_TOOL_FAILURE_STABILIZATION_MS` | デバッグ・テスト用 | 0 より大きいミリ秒の整数 | 未設定(通常の動作) | — | `scripts/session-start.mjs:245`(計 4 箇所) | tool-failure の後片付けの安定待ちを短くする |
| `OMC_WORKFLOW_REGISTRY` | 利用者向け | 真偽値 `0` / `false` / `off` / `disabled` で無効、`1` / `true` / `on` / `enabled` で有効 | 有効 | — | `src/workflow/registry.ts:367` | workflow の別名レジストリの参照を戻す切り替え |
| `OMC_WORKFLOW_TEST_FLOCK_AVAILABLE` | デバッグ・テスト用 | `"0"` | 未設定(通常の動作) | — | `scripts/lib/workflow-profile-runtime.mjs:25`(計 2 箇所) | workflow profile の runtime が flock を使えないとみなす |
| `OMC_WORKFLOW_TEST_MUTATE_AFTER_READ_BASE64` | デバッグ・テスト用 | base64 文字列 | 未設定(通常の動作) | — | `scripts/lib/workflow-profile-runtime.mjs:68`(計 2 箇所) | workflow profile を読んだ直後に書き込む内容 |
| `OMC_WORKFLOW_TEST_PLATFORM` | デバッグ・テスト用 | プラットフォーム名の文字列 | `process.platform` | — | `scripts/lib/workflow-profile-runtime.mjs:24`(計 2 箇所) | workflow profile の runtime が見るプラットフォーム名 |
| `SELF_IMPROVE_SETTINGS_PATH` | 利用者向け | パス | 未設定(トピックの設定が 1 つだけならそれを自動検出) | — | `skills/self-improve/scripts/validate.sh:120`(計 2 箇所) | self-improve の検証スクリプトが使う設定ファイル |
| `VERTEX_ANTHROPIC_1M_CONTEXT` | 利用者向け | 真偽値 `"true"`(完全一致) | 未設定(200000 トークンの文脈を想定) | — | `src/hooks/preemptive-compaction/constants.ts:39` | Vertex のセッションで 1M トークンの文脈を想定する |
| `VITEST` | デバッグ・テスト用 | 空でない任意の値(vitest が設定する) | 未設定 | — | `src/features/delegation-enforcer.ts:81` | delegation enforcer の設定キャッシュを無効にする |
| `WSLENV` | 利用者向け | 任意(空でもよい) | 未設定 | — | `src/platform/index.ts:41` | WSL 上で動いていることの検出 |

**`ANTHROPIC_1M_CONTEXT`** はちょうど `"true"` のときだけ有効で、
未設定時は 200000 トークンの文脈を想定する。
対応する設定キーはない。
読み手は `src/hooks/preemptive-compaction/constants.ts:38` で、
`"true"` のとき preemptive-compaction フックは Claude の文脈の大きさを 200000 ではなく 1000000 トークンとみなす。

**`CLAUDECODE`** は空でない任意の値で、Claude Code が `"1"` を設定する。
既定は未設定である。
対応する設定キーはない。
読み手は `src/cli/launch.ts:1627` で、
値があると `omc launch` は入れ子の Claude Code セッションとみなして起動を拒否する。
tmux セッションへ渡す環境からも取り除かれる。

**`OMC_AGENT_EXTRA_DISALLOWED_TOOLS`** はツール名またはパターンのカンマ区切りで、
`desktop` は 8 個のデスクトップアプリ用パターンに展開される。
未設定時は何も追加しない。
OMC の設定キーではなく、エージェント定義の `disallowedTools` に追加するもので、
既存の要素を取り除くことはない。
読み手は `src/agents/utils.ts:363` で、
SDK のエージェント定義と旧来の `~/.claude/agents` の写しにある全エージェントの `disallowedTools` に挙げたツールを加える。
改行を含む要素は捨てられ、重複は除かれる。

**`OMC_ALIAS_NO_WARNING`** は `1`、`true`、`on`、`enabled`、`yes` で警告を止め、
`0`、`false`、`off`、`disabled`、`no` で警告を残す。
未設定時は警告を表示する。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:119` で、
workflow の別名の非推奨警告を止める 3 番目の候補として、
`OMC_ALIAS_WARNINGS` と `OMC_ALIAS_WARNING_OPT_OUT` がどちらも未設定のときだけ読まれる。

**`OMC_ALIAS_RESOLVER_ENABLED`** は `0`、`false`、`off`、`disabled` で無効、`1`、`true`、`on`、
`enabled` で有効になり、未設定時は有効である。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:103` で、Tier-0 workflow の別名解決を切り替える。
それ以外の値のときは `OMC_DISABLE_ALIAS_RESOLVER` の判定に進む。

**`OMC_ALIAS_WARNINGS`** は真偽値風の値で、
`0`、`false`、`off`、`disabled`、`no` は警告を止め、真の値は表示する。
他の `OMC_ALIAS_*` の抑止用の名前とは意味が逆である。
未設定時は警告を表示する。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:119` ほか計 2 箇所で、
workflow の別名の非推奨警告について最優先で参照される。
`OMC_QUIET` が 1 以上のときも警告は止まる。

**`OMC_ALIAS_WARNINGS_DISABLED`** はちょうど `"1"` のとき意味を持ち、未設定時は警告を表示する。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:131` で、`OMC_ALIAS_WARNINGS`、
`OMC_ALIAS_WARNING_OPT_OUT`、`OMC_ALIAS_NO_WARNING` のどれも認識できる値を持たないときだけ参照され、
`1` で workflow の別名の非推奨警告を止める。

**`OMC_ALIAS_WARNING_OPT_OUT`** は `1`、`true`、`on`、`enabled`、`yes` で警告を止め、
`0`、`false`、`off`、`disabled`、`no` で警告を残す。
未設定時は警告を表示する。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:119` で、
workflow の別名の非推奨警告を止める 2 番目の候補として、
`OMC_ALIAS_WARNINGS` が未設定のときだけ読まれる。

**`OMC_DAILY_CHAIN_LIMIT`** は 1 以上の整数で、小数は切り捨てられ、
不正な値や 1 未満の値は既定値になる。
未設定時は `10` である。
対応する設定キーはない。
読み手は `src/hooks/session-end/guardrails.ts:30` で、1 つの intent について、
ローカルの暦日 1 日に起動する factory chain の数の上限を決める。

**`OMC_DISABLE_ALIAS_RESOLVER`** はちょうど `"1"` のとき意味を持ち、未設定時は別名解決が有効である。
対応する設定キーはない。
読み手は `src/workflow/alias-resolver.ts:110` で、
`OMC_ALIAS_RESOLVER_ENABLED` が未設定か認識できない値のときだけ参照され、
`1` で workflow の別名解決を止める。

**`OMC_FACTORY_HMAC_SECRET`** は資格情報の文字列で、
未設定時は `omc factory listen` が起動を拒否する。
対応する設定キーはない。
読み手は `src/cli/commands/factory.ts:60` で、
factory の受け口が受け取った webhook イベントの `X-Hub-Signature-256` の HMAC を検証する共有鍵になる。

**`OMC_FREE_MEMORY_THRESHOLD`** は 0 以上の安全な整数の MB で、
`Number()` で解釈されるので `1e3` は 1000 になる。
不正な値と未設定時は `256` である。
OMC の設定ファイルのキーはなく、
コードから渡す `HostLoadGateConfig.freeMemoryThreshold` が環境変数の後に適用されて優先する。
読み手は `src/lib/host-load-gate.ts:100` で、
空きメモリがこの値を下回ると host load gate が重い処理を遅らせる。
0 も有効な値である。

**`OMC_GRAPH_GC`** はちょうど `"1"` のとき意味を持ち、未設定時の `omc graph gc` は dry run である。
対応する設定キーはない。
読み手は `src/graph/runtime/run-gc-cli.ts:93` で、
`1` のとき `omc graph gc` は期限切れの終了済み run を実際に削除し、途中で切れた journal を修復する。
それ以外では報告だけをする。

**`OMC_GRAPH_REPAIR_TORN_WAL`** はちょうど `"1"` のとき意味を持ち、未設定時は修復しない。
CLI の `--repair-torn-wal` でも同じことができる。
対応する設定キーはない。
読み手は `src/graph/runtime/run-gc-cli.ts:94` で、
`omc graph gc` が途中で切れた journal の最終行を journal の隣の写しに移すようにする。
実際に書き込むには `OMC_GRAPH_GC=1` も必要である。

**`OMC_GRAPH_RETENTION_DAYS`** は 1 から 36500 の整数で、不正な値では終了コード 2 で終わる。
未設定時は `7` である。
設定キーはなく、CLI の `omc graph gc --retention-days` が同じものを指定する。
読み手は `src/graph/runtime/run-gc-cli.ts:91` で、
終了済みの graph run を期限切れとみなすまでの日数を決める。

**`OMC_GRAPH_RUNS_ROOT`** は `.omc/graph-runs` という名前で終わるパスで、
未設定時は `.omc/graph-runs` である。
設定キーはなく、CLI の `omc graph gc --runs-root` が同じものを指定する。
読み手は `src/graph/runtime/run-gc-cli.ts:87` で、
`--runs-root` が与えられないとき `omc graph gc` が走査する run のルートを決める。

**`OMC_GRAPH_SIGNAL_CLEANUP`** はちょうど `"1"` のとき意味を持ち、
未設定時の `omc graph run` はシグナルハンドラを置かない。
対応する設定キーはない。
読み手は `src/graph/runtime/executors/command.ts:44` で、
`1` のとき `omc graph run` は SIGINT と SIGTERM を受けると、
実行中のコマンドノードのプロセスグループに SIGTERM、続いて SIGKILL を送り、
run を止めて終了コード 130 または 143 で終わる。

**`OMC_HOST_LOAD_GATE_DISABLED`** は空でない任意の値で、`0` や `false` も含めて gate を無効にする。
未設定時は gate が有効である。
対応する設定キーはない。
読み手は `src/lib/host-load-gate.ts:80` で、CPU 負荷、空きメモリ、
同時セッション数がしきい値を超えたときに重い処理を遅らせる host load gate を止める。
コードは `enabled: !process.env['OMC_HOST_LOAD_GATE_DISABLED']` なので、空文字列では無効にならない。

**`OMC_HOST_LOAD_THRESHOLD`** は 1 分平均の負荷を表す 0 以上の有限の浮動小数で、
不正な値と未設定時は CPU コア数の 80% である。
OMC の設定ファイルのキーはなく、
コードから渡す `HostLoadGateConfig.cpuLoadThreshold` が環境変数の後に適用されて優先する。
読み手は `src/lib/host-load-gate.ts:103` で、
負荷がこの値を超えると host load gate が重い処理を遅らせる。
0 も有効な値である。

**`OMC_MAX_SIBLING_SESSIONS`** は 0 以上の安全な整数で、不正な値と未設定時は `8` である。
OMC の設定ファイルのキーはなく、
コードから渡す `HostLoadGateConfig.maxSiblingSessions` が環境変数の後に適用されて優先する。
読み手は `src/lib/host-load-gate.ts:107` で、
同時に動く OMC セッションがこの数を超えると host load gate が重い処理を遅らせる。
0 も有効な値である。

**`OMC_PROJECT_MEMORY_FRAME`** は `"1"` または `"true"` で有効になり、未設定時は無効である。
対応する設定キーはない。
読み手は `src/hooks/project-memory/formatter.ts:68` ほか計 2 箇所で、
挿入する project memory の要約を `[REFERENCE ONLY]` の枠で囲み、PreCompact の文言も切り替える。

**`OMC_REVIEW_GATE_CONTEXT`** は `commit` のような文字列で、既定は未設定である。
対応する設定キーはない。
読み手は `scripts/review-gate.mjs:15` ほか計 2 箇所で、
`--context` が与えられないときの `scripts/review-gate.mjs` の文脈になる。
`commit` のとき、検査を stage 済みの変更に限る。

**`OMC_SECURITY`** は `"strict"` のときだけ意味を持ち、未設定時は既定のセキュリティ設定を使う。
対応するのはセキュリティ設定ファイルで、strict のときファイルは制限を強める方向にしか働かない。
読み手は `src/lib/security-config.ts:112` ほか計 3 箇所で、
`"strict"` のとき厳格な上書き(ツールのパス制限、Python のサンドボックス、project skill の無効化、
自動更新の無効化、リモート MCP の無効化、外部 LLM の無効化、反復上限 200)を適用する。

**`OMC_WORKFLOW_REGISTRY`** は `0`、`false`、`off`、`disabled` で無効、`1`、`true`、`on`、
`enabled` で有効になり、未設定時は有効である。
対応する設定キーはない。
読み手は `src/workflow/registry.ts:367` で、
workflow の別名レジストリの参照を元に戻すための切り替えである。
無効にすると、すべての参照が `undefined` を返す。

**`SELF_IMPROVE_SETTINGS_PATH`** はパスで、
未設定時はトピックの設定が 1 つだけならそれを自動で見つける。
対応する設定キーはない。
読み手は `skills/self-improve/scripts/validate.sh:120` ほか計 2 箇所で、
`--settings` が与えられないとき self-improve の検証スクリプトが使う設定ファイルを決める。

**`VERTEX_ANTHROPIC_1M_CONTEXT`** はちょうど `"true"` のときだけ有効で、
未設定時は 200000 トークンの文脈を想定する。
対応する設定キーはない。
読み手は `src/hooks/preemptive-compaction/constants.ts:39` で、
Vertex のセッションについて `ANTHROPIC_1M_CONTEXT` と同じく、
preemptive-compaction に 1000000 トークンの文脈を想定させる。

**`WSLENV`** は空を含む任意の値で、既定は未設定である。
対応する設定キーはない。
読み手は `src/platform/index.ts:41` で、定義されていれば WSL 上で動いているとみなす。
定義されていないときは `/proc/version` に `microsoft` が含まれるかを調べる。

内部用の 2 個は OMC が自分で設定する。
**`OMC_CLI_SKIP_PARSE`** は OMC の persistent-mode フックが CLI を bridge のモジュールとして読み込むときに設定し(`scripts/persistent-mode.cjs:1142`)、
値があると `src/cli/index.ts` の import 時に `program.parse()` を呼ばない(`src/cli/index.ts:1660`)。
テストも実行せずに import するためにこれを設定する。
**`OMC_DAEMON_CONFIG_FILE`** は切り離した rate-limit-wait daemon が起動時に読む生成済みの JSON 設定(モード 0600)のパスで、
launcher がファイルを書き、
daemon の最小限の環境に渡す(`src/features/rate-limit-wait/daemon.ts:610` で設定し、`:601` で読む)。
未設定なら daemon は設定なしで終了する。

デバッグ・テスト用は 32 個ある。
**`OMC_DEBUG`** は HUD、自動更新、delegation enforcer、todo-continuation、learner、
いくつかのフックスクリプトのデバッグ出力を stderr に出す(読み手 `src/features/auto-update.ts:1333` ほか計 26 箇所)。
共通の解釈では `"1"` と `"true"` が全範囲、範囲名のカンマ区切りがその範囲を有効にし、
`""`、`"0"`、`"false"` は無効だが、HUD と自動更新の多くの箇所は空でない値をすべて有効とみなす。
**`VITEST`** は vitest が設定する値で、delegation enforcer の設定キャッシュを無効にし、
`loadConfig` のモックが効くようにする(`src/features/delegation-enforcer.ts:81`)。
`src/lib/mode-state-io.ts` の状態ファイル操作には、
別の書き手が同時に書き込む状況を再現するための入口がある。
いずれも `NODE_ENV=test` でない限り無視される。
**`OMC_TEST_CONDITIONAL_CLEAR_REPLACEMENT_PATH`** と **`OMC_TEST_CONDITIONAL_CLEAR_REPLACEMENT_BASE64`**(`:735`)、
**`OMC_TEST_CONDITIONAL_CREATE_REPLACEMENT_PATH`** と **`OMC_TEST_CONDITIONAL_CREATE_REPLACEMENT_BASE64`**(`:843`)、
**`OMC_TEST_CONDITIONAL_WRITE_REPLACEMENT_PATH`** と **`OMC_TEST_CONDITIONAL_WRITE_REPLACEMENT_BASE64`**(`:793`)、
**`OMC_TEST_GENERATION_CLEAR_REPLACEMENT_PATH`** と **`OMC_TEST_GENERATION_CLEAR_REPLACEMENT_BASE64`**(`:1158`)は、
それぞれ条件付きの clear、create、write、世代確認付きの clear の直前に、
`_PATH` のファイルを `_BASE64` の内容で上書きする。
**`OMC_TEST_EMERGENCY_CAPTURE_REPLACEMENT_PATH`** と **`OMC_TEST_EMERGENCY_CAPTURE_REPLACEMENT_BASE64`**(`:1507`)は緊急の状態取得の間に、
**`OMC_TEST_EMERGENCY_RECOVERY_REPLACEMENT_PATH`** と **`OMC_TEST_EMERGENCY_RECOVERY_REPLACEMENT_BASE64`**(`:1324`)は緊急の回復の間に、
**`OMC_TEST_EMERGENCY_REPLACEMENT_PATH`** と **`OMC_TEST_EMERGENCY_REPLACEMENT_BASE64`**(`:1496`)は緊急の書き込み経路で、
同じようにファイルを上書きする。
**`OMC_TEST_EMERGENCY_CRASH_PHASE`**(`:1479`)は緊急処理を指定した段階で止めてクラッシュを再現し、
**`OMC_TEST_EMERGENCY_PROCESS_START_UNKNOWN_PID`**(`:272`)はロック所有者がこの PID のとき、
プロセス開始時刻の取得を「不明」として返す。
**`OMC_TEST_BETTER_SQLITE3_LOAD_FAILURE`**(`:110`)は `"1"` で better-sqlite3 のネイティブバインディングの読み込み失敗を再現する。
同じく `NODE_ENV=test` のときだけ効くものとして、
**`OMC_TEST_TERMINAL_CLEANUP_REPLACEMENTS_BASE64`** は persistent-mode の終了時の後片付けの直前に書く `{path, content}` の JSON 配列を与え(`src/hooks/persistent-mode/index.ts:132`)、
**`OMC_WORKFLOW_TEST_MUTATE_AFTER_READ_BASE64`** は workflow profile の正本のファイルを読んだ直後にその内容を上書きし(`scripts/lib/workflow-profile-runtime.mjs:68`)、
**`OMC_WORKFLOW_TEST_PLATFORM`** は workflow profile の runtime が見るプラットフォーム名を上書きする(`scripts/lib/workflow-profile-runtime.mjs:24`、
既定は `process.platform`)。
`scripts/session-start.mjs` の tool-failure の後片付けにもテスト用の同期点があり、
いずれも `NODE_ENV=test` でない限り無視される。
**`OMC_TEST_TOOL_FAILURE_INITIAL_SCAN_READY_PATH`** と **`OMC_TEST_TOOL_FAILURE_FINAL_SCAN_READY_PATH`**(`:367`)は、
初回と最終の成果物走査が一時停止点に達したときにセッション開始フックが作るファイル、
**`OMC_TEST_TOOL_FAILURE_INITIAL_SCAN_RELEASE_PATH`** と **`OMC_TEST_TOOL_FAILURE_FINAL_SCAN_RELEASE_PATH`**(`:367`)は、
それぞれの走査が再開を待つファイルである。
**`OMC_TEST_TOOL_FAILURE_DEFERRED_CLEANUP_READY_PATH`**(`:383`)は遅延した後片付けの準備ができたときに作るファイルである。
**`OMC_TEST_TOOL_FAILURE_LOCK_WAIT_MS`**(`:151`)は tool-failure 後のロック待ちを本番の値を上限として短くし、
**`OMC_TEST_TOOL_FAILURE_STABILIZATION_MS`**(`:245`)は後片付けの安定待ちを 5000 を上限として短くする。
次の 3 個は `NODE_ENV` で制限されず、設定されていれば常に効く。
**`OMC_TEST_BOOT_ID`** は `/proc` から読む Linux の boot id を置き換え、
テストが再起動を再現できるようにする(`src/hooks/bridge.ts:276`)。
**`OMC_TEST_FLOCK_AVAILABLE`** は `0` のとき flock がないものとして owner ファイルによるロックの代替経路を使わせる(`src/hooks/autopilot/named-workflow-resume-validator.ts:98`。
`scripts/dev/repro-state-lock.mjs` も設定する)。
**`OMC_WORKFLOW_TEST_FLOCK_AVAILABLE`** は `0` のとき workflow profile の runtime に flock を使えないとみなさせる(`scripts/lib/workflow-profile-runtime.mjs:25`)。

---

### ビルド・CI・開発用スクリプト(23)

| 変数 | 分類 | 形式 | 未設定時 | 対応する設定キー | 読み手 | 内容 |
|---|---|---|---|---|---|---|
| `AGENT_GATEWAY_TOKEN` | ビルド・CI 用 | 文字列(トークン) | 未設定(デモの gateway はエラーで終了) | — | `scripts/openclaw-gateway-demo.mjs:32` | OpenClaw gateway デモが送る bearer トークン |
| `AGENT_GATEWAY_URL` | ビルド・CI 用 | URL | `http://127.0.0.1:18789` | — | `scripts/openclaw-gateway-demo.mjs:31` | デモスクリプトのエージェント gateway の URL |
| `GITHUB_API_URL` | ビルド・CI 用 | URL | `https://api.github.com` | — | `scripts/release.ts:41` | リリーススクリプトが使う GitHub API の base |
| `GITHUB_EVENT_NAME` | ビルド・CI 用 | 文字列 | 未設定(検証側へ `undefined` のまま渡す) | — | `scripts/verify-generated-artifact-authorization.mjs:753` | CI の実行のイベント名 |
| `GITHUB_EVENT_PATH` | ビルド・CI 用 | パス | 必須(未設定ならスクリプトは失敗) | — | `scripts/verify-generated-artifact-authorization.mjs:741` | CI のイベント payload の JSON |
| `GITHUB_REF` | ビルド・CI 用 | 文字列 | 未設定 | — | `scripts/verify-generated-artifact-authorization.mjs:755` | CI の実行の git ref |
| `GITHUB_REPOSITORY` | ビルド・CI 用 | `owner/repo` | 組み込みの既定の slug(`DEFAULT_REPO_SLUG`) | — | `scripts/release.ts:39`(計 2 箇所) | リリーススクリプトが GitHub の呼び出しに使うリポジトリ |
| `GITHUB_SHA` | ビルド・CI 用 | git の SHA | `git rev-parse HEAD`(`getHeadSha`) | — | `scripts/release.ts:213`(計 2 箇所) | リリーススクリプトがリリースの head とするコミット |
| `GITHUB_WORKFLOW_REF` | ビルド・CI 用 | 文字列 | 未設定 | — | `scripts/verify-generated-artifact-authorization.mjs:757` | CI の実行の workflow ref |
| `GITHUB_WORKFLOW_SHA` | ビルド・CI 用 | git の SHA | 未設定 | — | `scripts/verify-generated-artifact-authorization.mjs:758` | CI の実行の workflow のコミット |
| `ISSUE_3698_HEAD` | ビルド・CI 用 | 小文字 40 文字の git の SHA | 未設定(git の HEAD を使う) | — | `scripts/generate-inventory-graph.mjs:125` | `ISSUE_3702_HEAD` の旧名 |
| `ISSUE_3698_INVENTORY_TIMESTAMP` | ビルド・CI 用 | 文字列(`"null"` か空は null) | null | — | `scripts/generate-inventory-graph.mjs:142`(計 2 箇所) | `ISSUE_3702_INVENTORY_TIMESTAMP` の旧名 |
| `ISSUE_3698_PLANNING_HEAD` | ビルド・CI 用 | git の SHA | `b4d55efc28d39252afe95ec99e86a49975b012e8`(コードに直書き) | — | `scripts/inventory-issue-3698.mjs:31` | issue-3698 の inventory に記録する planning head |
| `ISSUE_3702_HEAD` | ビルド・CI 用 | 小文字 40 文字の git の SHA(HEAD の祖先であること) | 未設定(git の HEAD を使う) | — | `scripts/generate-inventory-graph.mjs:125` | inventory グラフに記録する元コミット |
| `ISSUE_3702_INVENTORY_TIMESTAMP` | ビルド・CI 用 | 文字列(`"null"` か空は null) | null | — | `scripts/generate-inventory-graph.mjs:142` | inventory グラフの `generatedAt` の固定値 |
| `NODE_PATH` | ビルド・CI 用 | パスのリスト(Windows は `;`、それ以外は `:` 区切り) | 未設定 | — | `scripts/build-mcp-server.mjs:28` | ビルドスクリプトが global の npm root を前置する |
| `OPENCLAW_GATEWAY_PORT` | ビルド・CI 用 | ポート番号の整数 | `19876` | — | `scripts/openclaw-gateway-demo.mjs:30` | OpenClaw gateway デモの待ち受けポート |
| `OPENCLAW_TARGET_CHANNEL` | ビルド・CI 用 | 文字列 | 空 | — | `scripts/openclaw-gateway-demo.mjs:33` | gateway デモの転送先チャンネル |
| `RELEASE_BOUNDARY_EXPECTED_DIST_TAG` | ビルド・CI 用 | 文字列(npm の dist-tag) | パッケージのバージョン | — | `scripts/release-boundary.mjs:805` | リリース境界の検査が期待する dist-tag |
| `RELEASE_BOUNDARY_FETCH_TIMEOUT_MS` | ビルド・CI 用 | ミリ秒の整数(1..120000) | `15000` | — | `scripts/release-boundary.mjs:700` | リリース境界の検査の registry 取得の制限時間 |
| `RELEASE_BOUNDARY_REGISTRY_URL` | ビルド・CI 用 | URL(https。設定したときだけ http も可) | `https://registry.npmjs.org` | — | `scripts/release-boundary.mjs:678`(計 3 箇所) | リリース境界の検査が問い合わせる npm registry |
| `TRUSTED_EVENT_BASE_REF` | ビルド・CI 用 | 文字列(git ref) | 未設定 | — | `scripts/verify-generated-artifact-authorization.mjs:759` | 検証側がイベントと比べる信頼できる base ref |
| `TRUSTED_EVENT_BASE_SHA` | ビルド・CI 用 | git の SHA | 未設定 | — | `scripts/verify-generated-artifact-authorization.mjs:760` | 検証側がイベントと比べる信頼できる base のコミット |

この 23 個は、読み手がすべてリリース、CI、inventory、デモのスクリプトで、
利用者の実行時の動作には関わらない。
リリーススクリプト `scripts/release.ts` は **`GITHUB_API_URL`**(`:41`、既定 `https://api.github.com`。
GitHub Actions が設定する)、**`GITHUB_REPOSITORY`**(`:39`、既定は組み込みの `DEFAULT_REPO_SLUG`)、
**`GITHUB_SHA`**(`:213`、既定は `git rev-parse HEAD`)を読む。
生成物の認可を検証する `scripts/verify-generated-artifact-authorization.mjs` は、
**`GITHUB_EVENT_PATH`**(`:741`、未設定なら失敗)のイベント payload を読み、
**`GITHUB_EVENT_NAME`**(`:753`)、**`GITHUB_REF`**(`:755`)、
**`GITHUB_WORKFLOW_REF`**(`:757`)、**`GITHUB_WORKFLOW_SHA`**(`:758`)を確かめ、
**`TRUSTED_EVENT_BASE_REF`**(`:759`)と **`TRUSTED_EVENT_BASE_SHA`**(`:760`)と比べる。
リリース境界の検査 `scripts/release-boundary.mjs` は、
**`RELEASE_BOUNDARY_REGISTRY_URL`**(`:678`、既定 `https://registry.npmjs.org`。
設定すると注入したテスト用 registry のために http も許す)、
**`RELEASE_BOUNDARY_FETCH_TIMEOUT_MS`**(`:700`、1 から 120000、既定 15000、不正な値ではスクリプトが失敗)、
**`RELEASE_BOUNDARY_EXPECTED_DIST_TAG`**(`:805`、既定はパッケージのバージョン)を読む。
inventory グラフの生成 `scripts/generate-inventory-graph.mjs` は、
**`ISSUE_3702_HEAD`**(`:125`。HEAD の祖先である小文字 40 文字の SHA で、
生成したグラフに記録する元コミットを固定する)と **`ISSUE_3702_INVENTORY_TIMESTAMP`**(`:142`。
再生成した出力を再現可能にするための `generatedAt` の固定値)を読み、
それぞれの旧名 **`ISSUE_3698_HEAD`** と **`ISSUE_3698_INVENTORY_TIMESTAMP`** は新しい名前が未設定のときだけ読む。
`ISSUE_3698_INVENTORY_TIMESTAMP` は issue-3698 の inventory スクリプトも `generatedAt` として直接読み、
同じスクリプト(`scripts/inventory-issue-3698.mjs:31`)は **`ISSUE_3698_PLANNING_HEAD`** で出力に記録する planning head(既定はコードに直書きされた `b4d55efc28d39252afe95ec99e86a49975b012e8`)を上書きする。
OpenClaw gateway のデモ `scripts/openclaw-gateway-demo.mjs` は、
**`OPENCLAW_GATEWAY_PORT`**(`:30`、既定 19876)、
**`AGENT_GATEWAY_URL`**(`:31`、既定 `http://127.0.0.1:18789`)、
**`AGENT_GATEWAY_TOKEN`**(`:32`、必須)、**`OPENCLAW_TARGET_CHANNEL`**(`:33`、既定は空)を読む。
このうち `OPENCLAW_GATEWAY_PORT`、`AGENT_GATEWAY_URL`、
`OPENCLAW_TARGET_CHANNEL` には対応する引数 `--port`、`--agent-url`、`--channel` があり、
引数が環境変数より優先する。
ビルドスクリプト `scripts/build-mcp-server.mjs:28` は **`NODE_PATH`** の既存の値を読み、
その前に global の npm root を加えて書き戻し、bundler が global のパッケージを解決できるようにする。

---

### プラットフォーム変数(17)

パス、シェル、一時ディレクトリ、
Windows 対応のために読む汎用の OS と端末の変数は、表にせずここに挙げる。
`APPDATA`、`CI`、`COLUMNS`、`COMSPEC`、`HOME`、`LOCALAPPDATA`、`NODE_ENV`、`OS`、`PATH`、`PATHEXT`、
`PREFIX`、`SHELL`、`SYSTEMROOT`、`TEMP`、`TMP`、`TMPDIR`、`USERPROFILE` の 17 個である。

---

### 環境変数での文書とコードの食い違い

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `DISABLE_OMC` の値 `true` | `docs/REFERENCE.md:144` は「`1` または `true` ですべての OMC フックを無効にする」と書く | `src/hooks/bridge.ts:3135` と大半のスクリプトは両方を受け付けるが、出荷される PreToolUse フック `scripts/pre-tool-enforcer.mjs:3210` と `templates/hooks/keyword-detector.mjs:1810` は `=== '1'` だけを見る。`DISABLE_OMC=true` では PreToolUse の enforcer が動き続ける |
| `OMC_RUN_BUDGET_TOKENS` | `docs/REFERENCE.md:147` は「現在は助言のみで、モデルがツールの出力を読む」と書く。`OMC_BUDGET_ENFORCE` は REFERENCE の表にない | `hooks/hooks.json:335` が登録する Stop フック `scripts/budget-guard.mjs` が、`OMC_BUDGET_ENFORCE=active` のとき 90% で警告し 100% で Stop を止める(`scripts/budget-guard.mjs:144-215`)。既定の `shadow` は記録だけをする |
| `routing.forceInherit: false` と自動検出 | `src/config/loader.ts:870` のコメントは「利用者が設定ファイルか環境変数で明示していない場合だけ自動で有効にする」と書き、`docs/GETTING-STARTED.md:389` は `"forceInherit": false` を設定例に挙げる | `src/config/loader.ts:876` の判定は `config.routing?.forceInherit !== true` なので、Bedrock、Vertex、プロキシのセッションでは `false` を書いても `true` になる。止められるのは `OMC_ROUTING_FORCE_INHERIT`(値は問わない)だけである |
| `OMC_JEV_LOG_DIR` の既定値(2 通り) | `docs/HOOKS.md:46` は `~/.omc/state/jev`、`docs/HOOKS.md:164` は `<state root>/state/jev` と書く | `src/hooks/jev/config.ts:170` と `scripts/lib/jev-pool.mjs:8` はプロジェクトの状態ルートを使い、`hooks/jev-compaction.mjs:901`(と `scripts/run.cjs` のフック計時)は `~/.omc/state/jev` を使う。コードはそれぞれの記述と別々の箇所で一致する |
| `OMC_RUNTIME_V2` のヘルプ | `src/cli/commands/team.ts:63`(`omc team` のヘルプ)は worktree の自動マージに「`OMC_RUNTIME_V2=1` が必要」と書く | `src/team/runtime-flags.ts:6-10` は未設定を有効とし、`0\|false\|no\|off` だけを無効とする |
| `OMC_HOST_LOAD_GATE_DISABLED` の「任意の値」(軽微) | `docs/REFERENCE.md:153` は任意の値で gate を無効にすると書く | `src/lib/host-load-gate.ts:80` は `enabled: !process.env['OMC_HOST_LOAD_GATE_DISABLED']` なので、空文字列では無効にならない |
| `OMC_USE_NODE_HOOKS` | `docs/REFERENCE.md:1369` は「macOS/Linux で Node.js のフックを使うには `OMC_USE_NODE_HOOKS=1` を設定する」と書く | `node_modules` を除くリポジトリ全体を `rg` で探しても、その 1 行にしか現れない。読むコードはない |
| `OMC_JEV_ACTIVE` と `OMC_JEV_MODE`(一致) | `docs/adr/03672-env-activated-active-mode.md:17-18` に、採用しなかった案として現れる | 2 つの名前はリポジトリ内でこの ADR にしか現れない。文書が採用しなかった案と書いているので、食い違いではない |
| `OMC_FIVE_HOUR_GUARD_CONFIG` と `OMC_SETUP_PLUGIN_ROOT`(数えた範囲の外で読まれる) | `OMC_FIVE_HOUR_GUARD_CONFIG` は `docs/REFERENCE.md:149` にあり、読み手が `tools/five-hour-guard/` であると書いている。`OMC_SETUP_PLUGIN_ROOT` はどの参照表にもない | `OMC_FIVE_HOUR_GUARD_CONFIG` を読むのは `tools/five-hour-guard/*.py` だけで、文書の記述どおりである。`OMC_SETUP_PLUGIN_ROOT` を読むのは `skills/omc-setup/phases/*.md` の Bash の断片だけである |
| REFERENCE の環境変数表(一致、ただし一部だけ) | `docs/REFERENCE.md:131-154` の「Environment Variables」の表は 22 個を挙げる | 22 個はすべてコードが読む(`OMC_FIVE_HOUR_GUARD_CONFIG` だけは数えた範囲の外)。残りの利用者向けの変数の多くは `docs/HOOKS.md`(Jev とフックの切り替え)、`docs/PROVIDER-WORKERS.md`(プロバイダー worker とプロキシ)、skill のファイルにだけ書かれているか、どこにも書かれていない |
| `ANTHROPIC_BASE_URL` | `docs/HOOKS.md:1436` は、パスや user 部分に anthropic.com を含むだけの URL はプロキシとみなす(ホストを完全一致で比べる)と書く | `src/config/models.ts:445` は `baseUrl.includes("anthropic.com")` で URL 全体を部分文字列として調べる |
| `ANTHROPIC_MODEL` | `docs/HOOKS.md:1436` は Jev のモデルルーティングのプロバイダー判定の下にだけ挙げる | `src/config/models.ts:18` は forceInherit の自動検出と、引き継ぐモデルの解決にも使う |
| `CLAUDECODE_SESSION_ID` | `skills/cancel/SKILL.md:92` は `OMC_SESSION_ID`、`CLAUDE_SESSION_ID`、`CLAUDECODE_SESSION_ID` の順を挙げる | `src/features/auto-update.ts:463` が読むのは `CLAUDE_SESSION_ID`、次に `CLAUDECODE_SESSION_ID` だけである |
| `CLAUDE_MODEL` | `docs/HOOKS.md:1436` は `CLAUDE_MODEL` と `ANTHROPIC_MODEL` を Jev のモデルルーティングのプロバイダー判定の下にだけ挙げる | `src/config/models.ts:18` は forceInherit の自動検出と、引き継ぐモデルの解決にも使う |
| `DISABLE_OMC`(PreToolUse の enforcer) | `docs/HOOKS.md:87` と他のフックスクリプトは `"1"` と `"true"` を受け付ける | `scripts/pre-tool-enforcer.mjs:3210` は `"1"` だけに従う |
| `OMC_ANTIGRAVITY_DEFAULT_MODEL` | `docs/REFERENCE.md:139` は既定を _(provider default)_ と書く | `src/config/models.ts:81`、`src/config/loader.ts:146`、`src/team/runtime-v2.ts:6518` は、何も設定されていないときチームの worker に組み込みの設定の既定値 `Gemini 3.1 Pro (High)` を使う |
| `OMC_ASK_ORIGINAL_TASK` | `README.md:443` と `docs/REFERENCE.md:630` は `OMC_ASK_ADVISOR_SCRIPT` と並べて、利用者が設定する正式な変数として挙げる | `src/cli/ask.ts:243` は子の環境でこの値を常に呼び出しのプロンプトで上書きするので、利用者の値が効くのは `scripts/run-provider-advisor.js` を直接実行したときだけである |
| `OMC_CODEX_DEFAULT_MODEL` | `docs/REFERENCE.md:137` は既定を _(provider default)_ と書く | `src/config/models.ts:81`、`src/config/loader.ts:146`、`src/team/runtime-v2.ts:6518` は、何も設定されていないときチームの worker に組み込みの設定の既定値 `gpt-5.3-codex` を使う |
| `OMC_DEBUG` | `docs/DELEGATION-ENFORCER.md:158` は `1`、`true`、または範囲名のリストと書く | `src/hud/index.ts:236`、`src/hud/usage-api.ts`、`src/features/auto-update.ts:1333`、`scripts/post-tool-verifier.mjs:217` は `0` を含む空でない値をすべて有効とみなし、`src/utils/debug-flag.ts:29` は `0` と `false` を無効とみなす |
| `OMC_GEMINI_DEFAULT_MODEL` | `docs/REFERENCE.md:138` は既定を _(provider default)_ と書く | `src/config/models.ts:81`、`src/config/loader.ts:146`、`src/team/runtime-v2.ts:6518` は、何も設定されていないときチームの worker に組み込みの設定の既定値 `gemini-3.1-pro-preview` を使う |
| `OMC_HOST_LOAD_GATE_DISABLED` の値 `1` | `docs/MIGRATION.md:62` と `docs/REFERENCE.md:168` は `1` を設定すると書く | `src/lib/host-load-gate.ts:80` は空でない値ならすべて gate を無効にするので、`=0` でも無効になる。空でない値については `docs/REFERENCE.md:153` の「任意の値」が正確である(空文字列は上の行のとおり例外) |
| `OMC_JEV_LOG_DIR`(compaction モジュール) | `docs/HOOKS.md:62` は既定をプロジェクトの状態ルートの下の `state/jev` と書く | compaction モジュール(`hooks/jev-compaction.mjs:901`)は既定で `~/.omc/state/jev` を使う。貼り付けについては `docs/HOOKS.md:1148` がこれを明記している |
| `OMC_JEV_STOP_PROGRESS`(軽微) | `docs/HOOKS.md:408` は、進捗のないブロックが 6 回で解除すると書く(`docs/HOOKS.md:402` 自身は 7 と書く) | `scripts/lib/jev-progress.mjs:18` は `MAX_BLOCKS_WITHOUT_PROGRESS=6` を超えたとき、つまり 7 回目のブロックで解除する。`docs/HOOKS.md:10` の本文の記述と一致する |
| `OMC_MODEL_HIGH` | `src/config/models.ts:92` のコメントは `OMC_MODEL_*` が最優先と書く | `src/config/models.ts:111` のコメントと `loadConfig`(`src/config/loader.ts:866`)は、環境変数から作った既定値の後に設定ファイルを適用するので、設定ファイルの `routing.tierModels` が優先する |
| `OMC_MODEL_LOW` | `src/config/models.ts:92` のコメントは `OMC_MODEL_*` が最優先と書く | `src/config/models.ts:111` のコメントと `loadConfig`(`src/config/loader.ts:866`)は、環境変数から作った既定値の後に設定ファイルを適用するので、設定ファイルの `routing.tierModels` が優先する |
| `OMC_MODEL_MEDIUM` | `src/config/models.ts:92` のコメントは `OMC_MODEL_*` が最優先と書く | `src/config/models.ts:111` のコメントと `loadConfig`(`src/config/loader.ts:866`)は、環境変数から作った既定値の後に設定ファイルを適用するので、設定ファイルの `routing.tierModels` が優先する |
| `OMC_PROVIDER_CLAUDE_BIN` | `docs/PROVIDER-WORKERS.md:118` は「テスト専用」と書く | `scripts/provider/lib/settings.cjs:179`、`scripts/provider/provider-launch.cjs:95`、`scripts/provider/provider-worker.cjs:75` は、「使える claude バイナリがない」というエラーの中で、利用者がバイナリを指定する方法としてこの変数を挙げる |
| `OMC_PROVIDER_FILE_ROOT` | `docs/PROVIDER-WORKERS.md:74` は既定を `OMC_TEAM_WORKTREE_PATH` と書く(この変数がそれを置き換える) | Bash ガード(`scripts/provider/provider-bash-guard.cjs:226`)では `OMC_PROVIDER_FILE_ROOT` が優先するが、`scripts/provider/lib/advisor-input.cjs:240` と `scripts/provider/provider-advisor.cjs:265` では `OMC_TEAM_WORKTREE_PATH` が優先する |
| `OMC_PROVIDER_TASK_LOG_ROTATE_BYTES` | `docs/PROVIDER-WORKERS.md:101` は利用者向けの変数として挙げる | `scripts/provider/provider-task-log.cjs:43` のコメントは、テストが使うと書いている |
| `OMC_PROVIDER_TASK_MODEL` | `docs/PROVIDER-WORKERS.md:293` は本文で触れるだけで、変数の表にはない | `scripts/provider/provider-task.cjs:708` が設定し、`scripts/provider/provider-worker.cjs:265` が読む |
| `OMC_RUNTIME_V2`(行単位の指摘) | `src/cli/commands/team.ts:63` のヘルプは worktree モードに「`OMC_RUNTIME_V2=1` が必要」と書く | `src/team/runtime-flags.ts:7` は未設定を有効として扱う |
| `OMC_TEAM_ROLE_OVERRIDES` | `skills/team/SKILL.md:824` は、この環境変数が 2 つの設定ファイルの両方に優先すると書く | `src/config/loader.ts:467` はロールごとに `config.team.roleRouting` の上に重ねるので、環境変数にないロールはファイルの値を保つ |
| `OMX_ASK_ADVISOR_SCRIPT` | `docs/MIGRATION.md:322` は `OMX_ASK_*` の別名を 2026-06-30 で廃止すると書く | `src/cli/ask.ts:192` は今もこの別名を読む |
| `OMX_ASK_ORIGINAL_TASK` | `docs/MIGRATION.md:322` は `OMX_ASK_*` の別名を 2026-06-30 で廃止すると書く | `scripts/run-provider-advisor.js:275` は今もこの別名を読む |
| `USER_TYPE` | `docs/MIGRATION.md:274` は、verify、remember、debug は `USER_TYPE=ant` で制限されていたが、今は全員にインストールされると書く | `src/utils/skininthegamebros-user.ts:2` が制限するのは `src/config/builtin-skill-entitlements.json` に挙がった skill だけで、その `skininthegamebrosOnlySkills` の一覧が空なので、この変数は現在何も変えない |

## 文書とコードの食い違い

各章の末尾に、その設定面について見つかった食い違いをすべて表にした。
件数は plugin 設定 20、実行時設定 10、HUD 17、その他の設定ファイル 7、環境変数 35 の計 89 である。
この節では、そのうち設定が効かない、または誤った場所に設定を書く原因になるものを抜き出す。
いずれもコードを読んで判断したもので、実行して確かめたものではない。

| 対象 | 文書の記述 | コードの実態 |
|---|---|---|
| `omc-setup` が書く team の設定 | `skills/omc-setup/phases/03-integrations.md` は `team.ops.{maxAgents, defaultAgentType, monitorIntervalMs, shutdownTimeoutMs}` を `.omc-config.json` に保存させる | `.omc-config.json` の `team` を読むコードはない。`omc team` は `team.ops.defaultAgentType` を `config.jsonc` / `.claude/omc.jsonc` からだけ読む(`src/config/loader.ts`) |
| `routing.forceInherit` の置き場所 | `docs/GETTING-STARTED.md` は `routing` を `config.jsonc` / `.claude/omc.jsonc` に書くと説明する | Task / Agent 呼び出しのモデルを外す PreToolUse フック(`scripts/pre-tool-enforcer.mjs`)と SessionStart フック(`scripts/session-start.mjs`)は、`.omc-config.json` と `.omc/config.json` からだけ読む |
| `routing.forceInherit` の自動有効化 | コメント `src/config/loader.ts:869-871` は、設定ファイルか環境変数で明示すれば自動有効化しないと書く | 判定は `forceInherit !== true` なので、ファイルの `false` では止まらない。止めるには `OMC_ROUTING_FORCE_INHERIT` を設定する |
| `DISABLE_OMC` の値 | `docs/REFERENCE.md:144` は `1` または `true` で OMC を止めると書く | PreToolUse の強制処理(`scripts/pre-tool-enforcer.mjs:3210`)は `'1'` だけを受け付け、`true` では止まらない |
| `OMC_RUN_BUDGET_TOKENS` | `docs/REFERENCE.md:147` は助言のための値とする | Stop フック `scripts/budget-guard.mjs` は、`OMC_BUDGET_ENFORCE=active` のとき予算の 100% で停止を差し止める。`OMC_BUDGET_ENFORCE` はどの文書にもない |
| `customIntegrations` | `skills/configure-notifications/SKILL.md` は、イベントで動く独自連携を設定させる | 送信関数 `dispatchCustomIntegrations`(`src/notifications/dispatcher.ts:998`)に呼び出し元がなく、独自連携は送られない |
| 通知テンプレートのプラットフォーム別の切り替え | `skills/configure-notifications/SKILL.md` は、`omc_config.hook.json` でイベントごとの送信先を制御できると説明する | `platforms.<platform>.enabled` は型にあるだけで読まれない |
| `autopilot.maxIterations` など 7 キー | `skills/autopilot/SKILL.md` は `maxIterations`、`maxQaCycles`、`maxValidationRounds`、`pauseAfterExpansion`、`pauseAfterPlanning`、`skipQa`、`skipValidation` を設定として示す | 7 キーとも `src/` と `scripts/` に読み手が見つからない |
| delegation enforcer | `docs/DELEGATION-ENFORCER.md` は、enforcer が pre-tool-use フックとして動き、明示したモデルは上書きしないと書く | `enforceModel()` にテスト以外の呼び出し元がない。`routing.forceInherit` が真なら明示したモデルも取り除かれる |
| HUD のプリセット | `docs/REFERENCE.md:1549` と `docs/PERFORMANCE-MONITORING.md` は `analytics` プリセットを挙げ、`skills/hud/SKILL.md` は `minimal`、`focused`、`full` の 3 つとする | プリセットは `minimal`、`focused`、`full`、`opencode`、`dense` の 5 つである(`src/hud/types.ts:500`)。`analytics` を指定すると、`focused` も重ならない素の既定値になる |
| HUD の `staleTaskThresholdMinutes` | `skills/hud/SKILL.md:206` と `src/hud/types.ts:742` のコメントは 30 とする | 既定値は `10`(`src/hud/types.ts:818`) |
| MCP レジストリの形 | `docs/REFERENCE.md:365-376` は `{"mcpServers": {...}}` の形の例を示す | `src/installer/mcp-registry.ts` は最上位のキーをそのままサーバー名として読むため、例の形ではサーバーが 1 つも登録されない |
| doctor の既知キー | `src/cli/commands/doctor-conflicts.ts` のコメントは、既知キーの一覧が `.omc-config.json` を直接読むものを網羅すると書く | 実際に読まれる `context` と `wiki` が一覧になく、正しい設定が未知のフィールドとして報告される |
| `defaultExecutionMode` | `docs/MIGRATION.md:964-973` は、`.omc-config.json` に `"defaultExecutionMode": "ultrawork"` を書くよう説明する | 読み手はなく、`omc-setup` はこのキーを削除する |

## この文書の作り方について

この文書は、上流リポジトリの `dev` ブランチを `8eece40` で取得し、
設定面ごとに型定義、既定値、読み手、文書を突き合わせて作成した。
全項目一覧の材料は章によって異なる。
plugin 設定の章は、型定義 `PluginConfig`、既定値を作る `buildDefaultConfig()`、
JSON Schema を生成する `generateConfigSchema()`、ファイルを直接読むコードの 4 つを比べ、
どれか 1 つにしか現れないキーも載せた。
実行時設定の章は、型定義 `OMCConfig` と通知の型、
doctor の既知キーの一覧(`src/cli/commands/doctor-conflicts.ts`)、
ファイルを直接読むコードと書き込むコードから作った。
HUD の章は型定義 `HudConfigInput` と既定値 `DEFAULT_HUD_CONFIG`、プリセットの定義から作った。
プロバイダーのプロファイルは `scripts/provider/lib/profile.cjs` の検証スキーマと既定値から作った。
環境変数の一覧は、テスト以外のコードの読み取り箇所を機械的に抽出したうえで、
文書だけに現れる名前を手で確かめた。
設定ファイル名の洗い出しは、`src/`、`scripts/`、`templates/` のファイル名の文字列から行った。
章の分け方と「読み手の状態」のラベルはこの文書で独自に付けたもので、
上流のコードや文書に同じ分類はない。

すべてコードを読んで判断したもので、OMC を実行して確かめたものではない。
次の 2 点は末端まで追えていない。
1 つは、環境変数だけで与えた通知の設定が、
セッション終了時の通知を送る子プロセスまで届くかどうかである。
その子プロセスへ渡す環境変数は許可リストで絞られており、一部の通知用の変数がリストにない。
もう 1 つは、`omc` の起動時に `.omc-config.json` をシンボリックリンクではなくコピーで用意した場合の挙動で、
セッション中の書き込みが元のファイルに反映されないと推測されるが、確かめていない。
