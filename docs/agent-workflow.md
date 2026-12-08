# エージェント連携とタスクボードの運用

GitHub Issue に実験の条件、結果、採否を記録する。ボードは今の進行状況と、人間に確認してほしい内容を確認するために使う。共有するカードは D1 に保存する。Codex と Claude Code は共通の `AGENTS.md` と実験スキルを参照する。

## Issue とレビューの引き継ぎ

Issue の本文が必要なときは `gh` で対象を1件に絞る。進捗や次の作業を知りたいときは、ボードの `board_issue` または `board_summary` を使う。

```bash
gh issue view 36 --repo owner/repo --json number,title,body,url
```

1つの Issue に worktree を1つ用意し、編集担当を1人にする。Codex または Claude Code のどちらが実装してもよい。小さな設定変更は担当者1人とテストで完結させる。分割、指標、提出処理を変更する場合は、必要に応じてもう一方に独立レビューを渡す。利用する役割は Codex の `experiment_reviewer` または Claude Code の `experiment-reviewer` の1つでよい。[Claude Code のサブエージェント](https://code.claude.com/docs/en/sub-agents)

引き継ぎには次の項目を使い、確認すべき証拠へ直接たどれる参照を添える。

```text
issue: owner/repo#36
worktree: <absolute path>
base: <comparison base commit SHA>
head: <reviewed commit SHA>
scope: <確認してほしい変更と評価条件>
evidence: <テスト結果や run ID、必要ならファイルパス>
request: <判断してほしい点と返却物>
```

コミット後に `kaggle-handoff` を使うと、base、現在の HEAD、worktree を Git から取得した JSON にできる。Issue 本文、長いログ、データ本体の代わりに、担当者とレビュー担当が同じ参照を使う。親はログや diff の全文を渡す必要がある場合だけ追加する。

```bash
uv run --locked --no-default-groups kaggle-handoff --issue 'owner/repo#36' \
  --base origin/main --scope '検証データの分割と評価指標の変更をレビュー' \
  --evidence '.local/runs/issue36-a/metrics.json' --evidence 'pytest: passed'
```

Claude Code が実装した変更を Codex CLI に渡す場合は、対象の worktree で、`HEAD` が引き継いだ SHA であることを確認してからレビューする。Codex が実装した場合は同じ一式を Claude Code の `experiment-reviewer` に渡せる。修正で `head` が変わったときは、元のレビュー対象 SHA と再確認する範囲を記録する。

```bash
git rev-parse HEAD
codex review --base "$BASE_SHA"
```

### レビュー項目

- データキー、チェックサム、split、seed、指標が Issue の比較条件と一致するか。
- グループ・時系列・重複サンプル、fold をまたぐ前処理、テストラベル参照で評価にリークがないか。
- 学習が指定のデータを読み、run 固有の出力先に書くか。再試行や別 worktree の作業が実行結果を壊さないか。
- 成果物の回収と学習の成功を個別に判定できるか。問題は重要度、`file:line`、実験への影響、確認した証拠と一緒に返す。

最初に対象コミット間の変更ファイルを確認し、指標・分割・成果物に関係する差分とテストだけを開く。返すのは修正が必要な指摘、検証できた項目、未確認の項目。レビューで見つけた修正は編集担当に戻す。

## 状態の保存と HTML 出力

共有ボードを更新するには、各 worktree に同じ `KAGGLE_BOARD_URL` と認証情報を渡し、`--remote` を指定する。同じ Issue はカード1枚で、`set` はカード全体を置き換える。run ID を保持したい場合は更新時にも指定する。共有中のカードは `--remote render` で単一 HTML に書き出せる。[接続と認証](cloudflare.md)

カードを読んでから実装や学習を進めた場合は、読み取り時に返った `revision` を `--expected-revision` に渡す。新規作成の期待値は `0`。旧形式のローカルカードは `1` として扱う。競合したらカードを再取得し、最新の進行状況と次の作業を確認してから更新する。即時更新で番号を省略した場合、CLI は更新直前の版を使う。

```bash
uv run --locked kaggle-board --remote set 'owner/repo#36' \
  --title '集約方法を比較する' --stage waiting_human \
  --next-action 'CV 改善と推論時間を見て提出するか決める' --run-id issue36-b
uv run --locked kaggle-board --remote render --output outputs/task-board.html
```

オフライン用途では `--state <path>` または `KAGGLE_BOARD_STATE` で JSON ファイルを指定し、`--remote` を省く。初回の `set` で状態ファイルを作る。複数 worktree で共有する場合は作業ツリー外に置く。

### ボードのインターフェイス

| 入出力 | 契約 |
| --- | --- |
| JSON | `schema_version: 1`、`title`、`cards`、任意の `competitions`。カードは `issue`、`title`、`stage`、`next_action`、任意の `run_id` と `revision`。サンプルは `examples/board.json`。 |
| コンペ情報 | `competition.json` が予測対象、評価指標、用語集、出典の元データ。 `kaggle-project publish` は `brief` と確認が必要な項目 `gaps` を共有ボードに送る。コンペを選んだとき、タスクは `brief.repository` と一致する Issue を表示する。 |
| 状態 | `planned`（未着手）、`in_progress`（進行中）、`waiting_human`（自分の対応待ち）、`done`（完了）。完了時の `next_action` には結果の要旨を書く。 |
| HTML | 入力は `title`、`updated_at`（出力時刻）、`columns`。各列は `key`、`label`、`cards` を受け取る。`issue_url` は Issue 番号から組み立てる。属性・本文は Jinja の自動エスケープを適用する。 |
| MCP | `board_summary(limit=5)` は状態別件数と確認待ち最大10件を返す。`board_issue(issue)` は `card` に1件を返し、未登録なら `null`。`KAGGLE_BOARD_URL` が設定されていれば Worker の絞り込み済み API を使う。 |

HTML の雛形は `src/kaggle_template/task_board.html.j2`。配色、カードの表示順、文言はここで調整できる。状態や保存項目を追加するときは、Python の `Stage` または `Card` と表示を合わせて変更する。任意項目を追加すれば既存 JSON を読み続けられる。必須項目を変更する場合は既存データの移行方法を用意する。複数 run の履歴は Issue に記録し、カードには現在注目している run を表示する。

## MCP の起動

`KAGGLE_BOARD_URL` と Cloudflare Access の認証情報を設定したシェルから、リポジトリのルートで Codex または Claude Code を起動する。ローカル JSON を読む場合は URL の代わりに `KAGGLE_BOARD_STATE` を指定する。両クライアントのプロジェクト設定は `uv run --locked --no-default-groups --extra mcp kaggle-board-mcp` で読み取り専用の stdio サーバーを起動する。[Codex の MCP 設定](https://learn.chatgpt.com/docs/config-file/config-reference) · [Claude Code の MCP 設定](https://code.claude.com/docs/en/mcp)

Kaggle の調査には同梱の読み取り専用 MCP を使う。起動と認証は [新しいコンペの始め方](competition-start.md#kaggle-mcp-のセットアップ) を参照。データを取得するときは [Vast.ai の実行設計](design.md#データを準備する処理) で定めた作業ツリー外の配置を使う。

## Python のチェック

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q
```

Python 3.12 を既定とし、ライブラリ変更時は `pyproject.toml` と `uv.lock` を一緒に更新する。リモート学習環境には必要な依存関係だけを同期する。MCP は uv のオプション依存に分ける。[uv のロックと同期](https://docs.astral.sh/uv/concepts/projects/sync/)
