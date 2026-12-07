# Kaggle と Vast.ai の実行設計

この文書では自動 GPU 実行のインターフェイスを定義する。実装済みの CPU ベースラインと [Vast.ai の手動実行コマンド](vast-ai.md) は [README](../README.md) から参照できる。

ローカル GPU がない環境で、Kaggle の実験を起案し、コードとデータを固定して Vast.ai で学習し、採用判断に必要な成果物を手元に戻すための設計案。初版は **Mac と、手動で借りる Vast.ai の GPU インスタンス1台**を使う。Issue ごとにコードを分け、Vast.ai では1台につき1 run を実行する。データは各マシンの作業ツリー外に置き、同じマシン上の run で使い回す。

## 記事の構成と図版

記事の主題は、課題設定と採用判断を人間が担い、実装・学習・記録を Agent に委ねる運用。もともとの課題は、相談と実装と学習が同じ会話で順番待ちになること、学習中のソースが次の編集で変わること、GPU の空きや CV の対応関係を人間が追う必要があることだった。著者は Issue、worktree、Slurm、実験記録を接続し、実装方針の合意と提出・採用の段階で判断している。[Qiita 原文](https://qiita.com/yuitomo/items/8d19970914996b62ea80)

| 図版 | 図で確認できること |
| --- | --- |
| 全体ワークフロー | 人間・Agent・計算資源の3層。ボードに戻った CV と学習状況から提出候補を選び、LB を確認して採用した実験を PR で `main` に入れる。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/9d454a77-b98b-40fd-a351-64394592236a.png) |
| dots での検討 | 手書きや音声で課題を伝え、複数案と清書図を見ながら修正する。決定時に図と Why・What・How を Issue に残す。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/0b553487-a428-43b4-9141-972d6005cca7.png) |
| コンペ中のモデル案 | 第1段階の24窓で学習した backbone と SAP を固定し、第2段階で窓の特徴を位置ごとに集約する。対応が確かな series を融合し、領域トークンを neck/head に渡して12所見を予測する。図は未検証の設計案で、窓を増やしたときの画像読み込みと encoder のコストも記している。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/9712f71f-f127-4f87-9e7b-6bd3eb0aefa0.png) |
| Issue と worktree とセッション | 例では3つの Issue がそれぞれ別の worktree とセッションに対応し、学習中・実装中・方針確認待ちが共存する。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/69d5bc8b-3f01-410a-af87-8297413c0ffb.png) |
| 1 Issue の実装フロー | 方針合意後に実装、Codex レビュー、指摘対応、テストを経て `sbatch` で投入する。進捗は段階ごとに MCP 経由でボードへ記録する。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/9dd876e8-aacc-4f00-921e-628ab6324985.png) |
| Slurm クラスタ | 自宅マシンが `slurmctld` と計算ノードを兼ね、Vast.ai はレンタル中だけ Tailscale 経由で参加する。図は構成の概念図で、本文の GPU 数や `State=FUTURE` の設定は例として示されている。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/64bd4d2b-026b-4241-bbc7-e0089e55f1c3.png) |
| 学習後の処理 | Vast.ai の結果は自宅に回収してから、待機していたセッションが結果を読み、記録する。次のジョブがあれば実行し、待ちがなければインスタンスを停止する。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/656cc7d8-b1b2-4654-8d15-ee507cbfa8d7.png) |
| タスクボード | 体験モードの例。進行中、本人対応待ち、Agent 待ち、未着手、保留、完了を一覧できる。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/c9b0d9f0-6cf9-47ca-890e-fa14fb7931c1.png) |
| Agent ツリー | 体験モードの例。親子タスクの呼び出し関係と、どの結果を待っているかを表示する。[図](https://qiita-image-store.s3.ap-northeast-1.amazonaws.com/0/350454/fe9c38e2-6239-4ea4-a9b9-32670fc27b9a.png) |

記事は運用と構成の紹介で、リモートへのコード転送、データの配置・版管理、回収の検証、停止時の競合処理の実装は公開本文からは特定できない。以下では、モデルの種類を問わず実験を再現できるよう、その接続を定義する。

## Vast.ai での実行方式

**初版は SSH と `tmux`。** Vast.ai コンソールで SSH 対応インスタンスを借り、発行された接続情報を Mac の SSH 設定のホスト別名に登録する。実行側は1つの GPU を排他利用し、`tmux` 内で起動した学習は Mac 側の SSH が切れても継続する。Vast.ai の再起動やホスト障害が起きればこの保証はなく、後述の状態確認で扱う。オファー選択、起動、停止、破棄は初版ではコンソールから人間が行う。[Vast.ai のインスタンス管理](https://github.com/vast-ai/docs/blob/main/guides/instances/manage-instances.mdx)

Slurm のコントローラー自体には GPU が不要なので、GPU がすべて Vast.ai 上でも構成できる。1台だけを使う段階では、常時到達可能なコントローラー、ワーカーの参加・離脱、認証、資源設定を保守する負担が大きい。複数 run を夜間に流したくなったら、同じ1台で順番に実行するキューを先に検討する。複数台や複数人で、GPU 型・台数・優先度を条件に自動割り当てする運用が継続するなら Slurm が候補になる。その段階でも、データ準備、成果物回収、レンタル制御は別の処理として接続する。[Slurm の構成と役割](https://slurm.schedmd.com/overview.html)

Stop ではインスタンスのデータを残せるが、ストレージ料金が続き、再開時に GPU の空きが必要になる。Destroy はインスタンス内のデータを消す。次回も同じ物理マシンを選べる見込みがあれば Vast.ai のローカル Volume が候補になる。別ホストでも大きいデータを繰り返し使う段階では、コンペ規約で許される保存先に置き、各ワーカーにキャッシュする方式を検討する。[インスタンス管理](https://github.com/vast-ai/docs/blob/main/guides/instances/manage-instances.mdx) · [Vast.ai Volumes](https://github.com/vast-ai/docs/blob/main/guides/instances/storage/volumes.mdx)

## worktree とデータの配置

| 保存場所 | 内容と扱い |
| --- | --- |
| Git と各 worktree | コード、依存関係のロック、学習設定、データマニフェスト。Issue と作業ブランチを対応させる。1 Issue で複数 run を比較できる。 |
| Mac の `$KAGGLE_DATA_ROOT` | 必要に応じてローカル確認に使うデータ。複数 worktree に同じ絶対パスを渡す。空のままでも Vast.ai だけで学習できる。 |
| Vast.ai の `$KAGGLE_DATA_ROOT` | インスタンス上の共有キャッシュ。例えば `/workspace/kaggle-data/`。データは識別子ごとのディレクトリから読み、run の出力先は別にする。 |
| Vast.ai の `$KAGGLE_RUN_ROOT/<run_id>/` | run 専用のコード展開先 `source/`、実行仕様、状態、成果物。実行開始後は `source/` を固定する。 |
| Mac の `$KAGGLE_RUN_ROOT/<run_id>/` | 実行仕様、投入したコードのアーカイブ、検証済みの回収物。各 worktree の外に置く。採用したコードは Issue ブランチからマージする。 |

worktree は Git の履歴を共有する一方、**Git が追跡するファイルは各 worktree に展開する**。大きなデータを Git に入れると作業ファイルとして展開される。Git 管理外のデータを既存 worktree 内に手置きした場合、新しい worktree には自動で現れない。`.gitignore` は Git の追跡を防ぐために使い、データの共有は外部パスで行う。通常の `rsync` でディレクトリ全体を送ると ignored ファイルも対象になり得るため、コード転送は対象コミットから `git archive` で作ったアーカイブに限定する。初版の実行用コード・設定・ロックは通常の Git 管理ファイルに揃える。[git-worktree](https://git-scm.com/docs/git-worktree) · [git-archive](https://git-scm.com/docs/git-archive)

### データを準備する処理

1. `data/<dataset_key>.toml` に入手元と期待するファイルを記録する。Kaggle Dataset は `owner/slug/version-number` を指定する。Competition は CLI のダウンロード引数にバージョン指定がないため、コンペ名と、学習に使う各展開済みファイルの相対パスおよび SHA-256 で内容を固定する。Dataset も同じ形式で内容を検証する。初回は正規の入手元から取得したファイルを照合し、ハッシュを確定してマニフェストをコミットする。更新時は新しいキーを作る。[Kaggle Dataset CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets.md#kaggle-datasets-download) · [Kaggle Competition CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md#kaggle-competitions-download)
2. 各マシンで `dataset_key` を `$KAGGLE_DATA_ROOT/<dataset_key>/` に解決する。キャッシュがない場合は同じ親ディレクトリの一時領域に取得・展開する。期待する全ファイルと SHA-256 を検証し、マニフェストの SHA-256 を含む準備済みマーカーを書いてから、ディレクトリをアトミックに確定する。キー単位のロックで同時準備を直列化する。確定済みキャッシュは読み取り専用として扱い、既存キーとマニフェストが食い違えば準備エラーにする。
3. 取得は、利用条件が許す場合に Vast.ai 上から Kaggle CLI で直接行う。認証情報をリモートに持たせたくない場合は、同じ条件の範囲で Mac から転送し、受信先で同じ検証を行う。認証情報はコードアーカイブ、run 仕様、ログに含めない。コンペごとの参加条件、外部ホスト上での処理、データや成果物の保存・共有条件は取得前に確認する。[Kaggle CLI の認証](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md)

初版のキャッシュは **同一インスタンス内で1版につき1コピー**。Mac に同じ版を置く場合は Mac にも1コピーあり、Vast.ai のホストを替えれば新しいキャッシュが必要になる。前処理で生成するファイルは run の出力先に置く。前処理の共有が必要になった時点で、元データの識別子・前処理コード・設定にひも付けた別の不変キャッシュとして扱う。

## リポジトリの構成案

```text
README.md                    セットアップと実験フロー
.gitignore                   ローカルの出力、認証情報、一時ファイル
.github/ISSUE_TEMPLATE/experiment.yml
data/                        データマニフェストの TOML
configs/                     学習と評価の設定の TOML
pyproject.toml / uv.lock      Python の依存宣言とロック
src/kaggle_template/train.py 学習と評価のエントリーポイント
scripts/experiment.py        prepare / submit / status / fetch
scripts/remote_run.py         リモートでの排他実行、状態と成果物の確定
```

初版は1コンペにつき1リポジトリを想定する。CPU の表形式ベースラインは `kaggle-train` に実装済み。モデルと設定をコンペ固有のものに差し替え、同じ引数と出力の契約で起動する。GPU 向けのモデルは CUDA 動作確認のあと、小さなデータで同じ契約を検証してから実データに広げる。

## 機能間のインターフェイス

```mermaid
flowchart LR
    A[Issue と評価条件] --> B[worktree の確定コミット]
    B --> C[実行仕様とコードアーカイブ]
    D[検証済みデータキャッシュ] --> E[Vast.ai 上の学習]
    C --> E
    E --> F[終了状態と成果物一覧]
    F --> G[Mac に回収して検証]
    G --> H[Issue に結果を記録]
    H --> I[人間が提出と採用を判断]
```

| 渡すもの | 作る側 → 受け取る側 | 必須の内容 |
| --- | --- | --- |
| Issue | 起案者 → 実装担当 | 背景と仮説、変更範囲、比較対象 run、データキー、分割と seed、指標名と改善方向、採用条件。GPU 実行の範囲も記載する。 |
| `data/<dataset_key>.toml` | データ準備担当 → `prepare` | `schema_version`、`dataset_key`、`source_kind`（`kaggle_dataset` または `kaggle_competition`）、`source_ref`、`files`（相対パスと SHA-256 の配列）。 |
| `run.json` と `source.tar` | `submit` → リモート実行 | `schema_version`、`run_id`、Issue 識別子、完全な commit SHA、アーカイブ SHA-256、コミット内の設定・データマニフェスト・依存ロックの各相対パスと SHA-256、`dataset_key`、seed、イメージの digest 付き参照、`device`、実行上限秒数、回収する追加ファイルの相対パス。 |
| 学習 CLI | リモート実行 → `kaggle-train` | `--config`、`--data-dir`、`--output-dir`、`--seed`、`--device`。実行側が `dataset_key` を実パスに変換し、展開済みのレシピを読み込んで起動する。学習は渡されたデータを読み、指定の出力先に書く。成功で終了コード0、失敗で非0。 |
| `output/metrics.json` | 学習 → 実行・集計側 | `schema_version`、評価指標名と値、分割ごとの値、実際に使用した split の SHA-256。CV の比較はデータと split、指標定義が一致する run 間で行う。 |
| `status.json` と `artifacts.json` | リモート実行 → `status`・`fetch` | `status.json` に run ID、状態、UTC の開始・終了時刻、判明した終了コードと失敗理由。`artifacts.json` に相対パス、サイズ、SHA-256。`runtime.json` に実際の Python・主要ライブラリ・GPU・ドライバーの情報を記録する。 |
| 実験結果 | 回収担当 → Issue・人間 | `run_id`、commit、データキー、split と指標、比較対象、CV 差分、成果物の参照先。提出したときは Kaggle 提出 ID・LB と、採否の理由を追記する。 |

`run_id` は1回の実行を識別し、同一条件の再実行にも新しい ID を振る。`configs/*.toml` の `[run]` に `seed`、`image`、`device`、`timeout_seconds`、`required_outputs` を置き、`submit` が `run.json` に転記する。Vast.ai では `device = "cuda:0"` とし、CPU での動作確認には `--device cpu` を学習 CLI に渡す。`required_outputs` は `output/` からの相対パスで、学習側が書く追加の必須ファイルを指定する。評価指標や分割方式など、学習自体に必要な値も同じ設定ファイルに置く。

SSH 別名、Vast.ai インスタンス ID、リモートのルートパスは配送先情報として Mac 側に記録する。これにより、同じ実験条件を別のホストで再構築できる。起動時にコンソールで選んだイメージを設定の参照と照合し、リモートの Python 環境は依存ロックから準備する。GPU やドライバーの違いは `runtime.json` から確認できる。

### コマンドと状態管理

以下は実装予定の CLI。例では `vast-01` を SSH 設定に登録済みとする。

```bash
uv run --locked python scripts/experiment.py prepare --host vast-01 --manifest data/competition-v1.toml
uv run --locked python scripts/experiment.py submit --host vast-01 --instance-id 12345 --run-id issue36-a --issue 'owner/repo#36' \
  --config configs/baseline.toml --manifest data/competition-v1.toml
uv run --locked python scripts/experiment.py status issue36-a
uv run --locked python scripts/experiment.py fetch issue36-a
```

- `prepare` は指定ホストのキャッシュを検証し、学習が読む絶対パスを返す。`submit` は同じコミット内のデータマニフェストで検証済みのキャッシュがあることをリモート側でも確認する。macOS 上での検証と Vast.ai 上での検証はそれぞれのキャッシュに対して行う。
- `submit` は設定とマニフェストが確定コミットに含まれることを確認し、作業中の未コミット変更を検出したら投入を止める。Mac で仕様とアーカイブを保存してから転送し、リモートで照合する。リモート側で run ID 単位の登録とインスタンス単位の GPU 排他を行い、空いていれば `tmux` で実行する。GPU 使用中なら実行を開始せず busy を返す。同じ ID と仕様の再送は既存の登録・実行結果を返し、同じ ID で仕様が異なる場合は衝突として扱う。
- リモートの状態は `starting → running → succeeded / failed / interrupted`。状態ファイルは原子的に更新する。実行側は終了コードを取得し、成功時の必須成果物を検証して成果物一覧を確定したあと、終端状態を書く。失敗時も得られたログと成果物を一覧化する。実行上限を超えた場合は学習プロセスを終了させ、タイムアウト理由を記録する。
- `status` は保存済みの配送先から状態を読む。SSH に到達できないときは `unreachable` と表示し、最後に確認したリモート状態と区別する。接続できて、実行のロック・セッション・プロセスが失われたと確認できた場合に `interrupted` へ確定する。実行側は残ったログを回収の対象にできる。投入時に SSH が切れた場合は新しい ID を作る前に同じ ID で状態を照会する。起動前だったと確認できれば同じ ID で投入をやり直せる。
- `fetch` は終端状態の成果物だけを一時領域へ取得し、一覧のサイズと SHA-256 がすべて一致した時点で Mac 側の `collected/` に確定する。転送中断や不一致は同じ ID で再試行できる。`succeeded` は学習側の状態、`collected/` の確定は回収側の状態として扱う。

`collected/` には実行仕様、状態、成果物一覧、実行環境情報、標準出力・標準エラーを残す。学習が成功した run は評価結果とコードから期待される成果物を含める。checkpoint や `submission.csv` は実験設定で必要な場合に必須とし、成果物一覧には許可したファイルだけを載せる。長時間の run で途中から再開したい場合は、追加段階で checkpoint の中間退避と `resume_from` の契約を定義する。

## 1回の運用と初版の受け入れ条件

1. 人間が Issue に比較条件を記入し、実装担当が Issue 用 worktree を作る。実装をレビューして CPU で短い動作確認を行い、投入するコミットを確定する。
2. Vast.ai を1台起動して SSH 接続する。GPU、空き容量、固定イメージと依存関係を確認し、`prepare` でデータを準備する。`submit` で学習を開始し、別の worktree で次の修正を進める。
3. `status` と `fetch` で結果を回収し、Issue に CV と比較結果を記録する。続けて実験するときは同じキャッシュを利用する。利用を終えるときは実行中の run がなく、必要な成果物を手元に回収済みであることを確認してから Stop または Destroy を選ぶ。
4. 人間が提出候補を選び、コンペが指定する方式で Kaggle に提出する。提出結果を確認して採用するブランチを PR から `main` に取り込む。

| 確認項目 | 合格条件 |
| --- | --- |
| コードとデータの独立性 | 2つの worktree が1つのローカルキャッシュを参照できる。実行が参照するのは送信済みの `source/` で、worktree を編集しても変わらない。 |
| キャッシュの再利用 | 同じ Vast.ai インスタンスの2 run が同じキャッシュを使う。途中で中断した取得は準備済みにならず、準備時に期待内容と異なるファイルがあれば学習を開始しない。 |
| 実行の重複防止 | 投入後に SSH を切っても再接続して同じ run を追える。同じ ID の再送で二重起動せず、異なる ID は使用中の GPU で同時に起動しない。 |
| 回収の再試行 | 成功・異常終了の両方で状態とログを確認できる。転送中断時は回収済みにならず、再試行でチェックサムが一致すれば利用できる。 |
| 再現と採用 | 結果からコミット、設定、データの版と内容、seed、split、環境をたどれ、比較対象と採否を同じ Issue で確認できる。 |

記事の夜間運用に近づける第2段階は、同一インスタンス内の FIFO と、Mac がオフラインでも参照できる許可済みの回収先。自動停止を足す場合は、キューが空であること、実行中の run がないこと、必要な成果物がインスタンス外で検証済みであることを、投入受付と排他して判定する。GitHub Issue は判断履歴、実行 CLI の `status` はジョブの状態、[タスクボード](cloudflare.md) は Issue ごとの次の作業と判断待ちを示す。
