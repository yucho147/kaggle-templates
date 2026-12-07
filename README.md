# Kaggle 実験テンプレート

GitHub Issue で比較条件を定義し、Codex と Claude Code で実装・レビューを分担するためのテンプレートです。タスクボードは Cloudflare Workers で表示し、カードを D1 に保存します。サンプルと実験結果のスナップショットは単一 HTML にも出力できます。

## サンプルのタスクボードを開く

```bash
uv sync --locked
uv run --locked kaggle-board --state examples/board.json render --output outputs/task-board.html
open outputs/task-board.html
```

[HTML の雛形](src/kaggle_template/task_board.html.j2) にカードと列の配置、CSS をまとめています。Worker も同じ雛形を使います。別の表示を作るには雛形をコピーし、`render --template <path>` で指定できます。

[Cloudflare Workers と D1 の起動手順](docs/cloudflare.md) に、ローカルでの動作確認、GitHub ログイン、Cloudflare への配置手順があります。

## 実験を始める

1. [Issue フォーム](.github/ISSUE_TEMPLATE/experiment.yml) で仮説と比較条件を定義する。
2. Issue 用の worktree で実装する。Codex では `$kaggle-experiment`、Claude Code では `/kaggle-experiment` で開始する。
3. コミットを確定してレビューへ渡し、状態が変わったら `kaggle-board set` でカードを更新する。

[エージェント連携とボードの運用](docs/agent-workflow.md) に、カード更新の実例、MCP 設定、レビューの受け渡し、表示の拡張方法があります。[Kaggle と Vast.ai の実行設計](docs/design.md) に、記事の図版9点の読み解きと GPU 実行・データ管理の契約があります。Vast.ai の runner と Kaggle のデータ取得処理は今後の実装範囲です。
