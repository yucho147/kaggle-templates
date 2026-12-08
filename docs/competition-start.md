# 新しい Kaggle コンペの始め方

コンペごとのリポジトリでは、最初に「同じ条件で再評価できるベースライン」を1つ作る。人間が仮説と採用条件を決め、調査・実装・レビューは必要に応じてエージェントに渡す。

## コンペを理解する

```bash
uv run --locked kaggle-project init <コンペURL> --repo <owner/repo>
uv run --locked --no-default-groups --extra kaggle kaggle-project research
uv run --locked kaggle-project check --require-ready
```

`init` が作る `competition.json` に、予測対象と予測単位、入力データ、評価指標、検証方法、提出形式を記録する。Codex または Claude Code に公式資料を渡し、各項目を平易な日本語で要約させる。出典の `finding` に確認した事実を書き、各項目から出典の ID を参照する。解法索引は候補を探すために使い、解法を採用する場合は元の資料を確認する。`questions` には、後から調べる点を残せる。

コンペ独自の列名や概念は `usage: "competition"`、プロジェクト独自の用語は `usage: "custom"` で登録する。一般的な機械学習用語はボードに組み込まれている。[Titanic の記入例](../examples/titanic.json)

用語を1件だけ調べるには `uv run --locked kaggle-project glossary OOF` を使う。標準用語はボードと同じ定義を返す。コンペ固有の用語を参照する場合は、対象リポジトリから実行するか、`--brief <path>` を `glossary` の前に指定する。

記入したファイルを Git で管理すると各 worktree が同じ定義を参照する。`kaggle-train` は現在のディレクトリに `competition.json` がある場合、必須項目と出典を検査してから学習する。別の場所から実行する場合は `--brief <path>` を渡す。

## Kaggle MCP のセットアップ

```bash
uv sync --locked --extra mcp --extra kaggle
uv run --locked --no-default-groups --extra kaggle kaggle --version
uv run --locked --no-default-groups --extra kaggle kaggle-intake https://www.kaggle.com/competitions/titanic
```

Kaggle CLI は既存のログイン、`KAGGLE_API_TOKEN`、または Kaggle の資格情報ファイルを使う。実際のコンペに必要な参加手続きは Kaggle 上で行う。バージョン表示と API へのアクセスは別々に確認し、API が拒否した場合はコンペへの参加状態と、有効な Kaggle 認証を確認する。[Kaggle CLI の認証](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md#api-credentials)

Codex と Claude Code のプロジェクト設定に `kaggle` サーバーを登録済み。リポジトリを開き直し、`/mcp` で接続を確認する。Claude Code の初回起動でプロジェクト MCP の許可が表示されたら `kaggle` を許可する。サーバーは `--no-default-groups` で起動し、学習ライブラリを読み込まずに検索できる。dots のクラウド環境への接続は別に設定する。

CA バンドルを `REQUESTS_CA_BUNDLE`、`CURL_CA_BUNDLE`、`SSL_CERT_FILE` で設定している場合は、その環境変数を引き継いでエージェントを起動する。macOS で LightGBM の読み込みに `libomp` が必要な場合は `brew install libomp` で用意する。

| ツール | 取得するもの |
| --- | --- |
| `kaggle_competition_intake` | 公式の概要・評価・規約へのリンクと、コンペファイルの1ページ分の一覧。規約や評価の本文はリンクから確認する。 |
| `kaggle_competitions_search` | コンペ候補の1ページ分の検索結果。 |
| `kaggle_notebooks_search` | 対象コンペで公開されている Notebook の参照。 |
| `kaggle_competition_discussions` | 話題の一覧、または指定した話題の内容とコメント。 |
| `kaggle_datasets_search` | データセット候補の1ページ分の検索結果。採用前に版とライセンスを確認する。 |
| `kaggle_solutions_search` | Kaggle Solutions の索引からコンペ名・slug・指標で検索し、最大3コンペと各5件の解法リンクを返す。 |

取得結果は `status`、`source_url`、出力、切り詰めの有無を返す。Kaggle CLI がページトークンを返した場合は `next_page_token` を使う。データ取得は入手条件を確認してから、展開先として Git 作業ツリー外の永続パスを明示し、公式 CLI で行う。共有キャッシュの自動作成は実行設計の範囲。[Kaggle CLI の取得仕様](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md#kaggle-competitions-download) · [データ配置](design.md#データを準備する処理)

```bash
export KAGGLE_DATA_ROOT="$HOME/.local/share/kaggle-data"
competition=titanic
mkdir -p "$KAGGLE_DATA_ROOT/$competition"
uv run --locked --no-default-groups --extra kaggle kaggle competitions download "$competition" \
  --path "$KAGGLE_DATA_ROOT/$competition" --unzip
```

## 解法の調査と提出

規約と評価指標はコンペの公式ページで確認する。過去の解法は [Kaggle Solutions](https://kaggle.farid.one/) から同じデータ形式や指標のコンペを選び、元の Write-up、Discussion、Notebook を読む。索引の順位は候補選びに使い、比較した分割・指標・使用データと引用元を Issue に残す。実装を再利用する場合は元のコードのライセンスと対象コンペの規約を確認する。[索引のデータソース](https://github.com/faridrashidi/kaggle-solutions#usage)

```bash
# 同じシェルで、学習依存を読み込まない短縮コマンドを用意する
kops() { uv run --locked --no-default-groups --extra kaggle kaggle-ops "$@"; }
kops discussion titanic
kops discussion titanic --topic-id 163366
kops code titanic --query baseline
kops solutions 'credit card fraud'
kops pull owner/notebook/2 --output-dir .local/references/notebook-v2
kops submissions titanic
```

`pull` は新しいディレクトリにコードとメタデータを保存する。提出はまず内容を表示し、提出先・ファイル・メッセージを確認して同じコマンドに `--execute` を追加する。接続が切れた場合は `submissions` で受付状況を照合してから再試行する。[Kaggle CLI の提出仕様](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md#kaggle-competitions-submit)

```bash
kops submit titanic --file .local/runs/baseline-v1/submission.csv --message baseline-v1
kops submit my-code-competition --kernel owner/notebook --version 2 \
  --file submission.csv --message baseline-v1
```

## CPU ベースライン

[設定例](../configs/tabular-baseline.toml) をコンペ用にコピーし、ID・目的変数・評価指標・ファイル名を合わせる。一例として Titanic では `id_column = "PassengerId"`、`target_column = "Survived"`、`metric = "accuracy"`、`sample_submission_file = "gender_submission.csv"`。実装は [train.py](../src/kaggle_template/train.py) と [model.py](../src/kaggle_template/model.py) にある。グループや時系列での分割が必要なコンペは、実行前に分割処理を差し替える。

```bash
uv run --locked kaggle-train --config configs/tabular-baseline.toml \
  --data-dir "$KAGGLE_DATA_ROOT/$competition" --output-dir .local/runs/baseline-v1
```

`submission.csv`、`split.csv`、`config.json`、`runtime.json`、`metrics.json` を新規の出力先に書く。評価には fold ごとのスコアと入力・分割の SHA-256 が入り、サンプル提出が指定されていれば ID と列と順序を照合する。確定コミットから実行する場合は `--code-sha "$(git rev-parse HEAD)"` を追加し、結果にコミットを記録できる。

## dots から実装への受け渡し

1. **dots にコンペ URL を渡す。** 評価方法、検証分割、データと外部ホストの制限、提出形式を一次資料から調べ、初回の実験案を [Issue フォーム](../.github/ISSUE_TEMPLATE/experiment.yml) の形で出してもらう。
2. **人間が比較条件を確認し、コンペ用リポジトリに Issue を作る。** 以降は `owner/repo#番号` を引き継ぎに使う。実装前の判断は Issue に残す。記事の運用でも dots が案を Issue にし、Claude Code のセッションには Issue 番号を渡している。[Qiita 原文](https://qiita.com/yuitomo/items/8d19970914996b62ea80)
3. **Claude Code に `/kaggle-experiment owner/repo#番号` を渡す。** 1つの worktree で、CPU の短いテスト、交差検証（CV）、コンペに合った提出物の生成までを実装する。独立レビューには対象コミットとテスト結果を渡す。[レビューの引き継ぎ](agent-workflow.md#issue-とレビューの引き継ぎ)
4. **評価結果を Issue に戻し、次の仮説を dots と選ぶ。** ボードは、担当者や人間が次にすることの把握に使う。提出や長時間 GPU 実験を判断する際は、同じ分割・指標で比較した run を参照する。

dots の標準のタスク委任先として公式資料に載っているのは ChatGPT Work と Codex。Claude Code まで自動でつなぐ場合は、Issue の対象・承認・重複起動を確認して、対象のローカル worktree で Claude Code の CLI を起動する実行役を追加する。その場合も、作業終了の記録を Issue に戻せるようにする。[dots のタスク委任](https://learn.chatgpt.com/docs/dots?nav=overview#tasks-and-conversations) · [Claude Code の非対話 CLI](https://code.claude.com/docs/en/headless)

## 現在の実行範囲

| 工程 | 用意済みの入口 | 残っている作業 |
| --- | --- | --- |
| コンペ調査 | Kaggle MCP、`kaggle-intake`、公式ページへのリンク | ルールと比較条件を確認する |
| 実装・レビュー | Issue フォーム、共通スキル、worktree とレビューの手順 | 各コンペのベースラインを実装する |
| データ取得と CPU 実験 | 公式 Kaggle CLI、表形式ベースライン、提出プレビュー | コンペに合わせた設定と分割、チェックサム付き共有キャッシュの自動準備 |
| Vast.ai の有料実験 | 検索、接続、コミットの転送、成果物の回収コマンド | GPU 学習実装、ジョブ投入と障害復旧の自動化 |
| 進捗と採用判断 | Issue、ローカルで動作するボード、CLI と読み取り MCP | 学習結果からの自動更新と、必要なら Cloudflare 本番配置 |

最初の試走は `kaggle-smoke` で学習から成果物生成まで確認し、同じ入口でコンペデータに差し替える。GPU が必要になったら [Vast.ai のコマンド](vast-ai.md) を使う。
