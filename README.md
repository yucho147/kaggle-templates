# Kaggle 実験テンプレート

GitHub Issue で比較条件を定義し、Codex と Claude Code で実装・レビューを分担するためのテンプレートです。タスクボードは Cloudflare Workers で表示し、カードを D1 に保存します。サンプルと実験結果のスナップショットは単一 HTML にも出力できます。

## 最初のローカル実行

```bash
uv sync --locked --extra mcp --extra kaggle
uv run --locked kaggle-smoke --output-dir ".local/smoke-$(date +%s)"
```

`uv sync` は NumPy、pandas、Polars、LightGBM、CatBoost、PyTorch、Pillow、Hugging Face Hub・Transformers・Datasets、scikit-learn を揃えます。上のコマンドは合成データで学習、交差検証、予測ファイルの生成を通します。実データでの設定と操作コマンドは [新しいコンペの始め方](docs/competition-start.md) を参照してください。

## サンプルのタスクボードを開く

```bash
uv run --locked --no-default-groups kaggle-board --state examples/board.json render --output outputs/task-board.html
open outputs/task-board.html
```

[HTML の雛形](src/kaggle_template/task_board.html.j2) にカードと列の配置、CSS をまとめています。Worker も同じ雛形を使います。別の表示を作るには雛形をコピーし、`render --template <path>` で指定できます。

[Cloudflare Workers と D1 の起動手順](docs/cloudflare.md) に、ローカルでの動作確認、GitHub ログイン、Cloudflare への配置手順があります。

## 実験を始める

1. コンペ URL を Codex または Claude Code に渡し、Kaggle MCP でファイル構成を確認して [Issue フォーム](.github/ISSUE_TEMPLATE/experiment.yml) に仮説と比較条件をまとめる。
2. Codex では `$kaggle-experiment`、Claude Code では `/kaggle-experiment` に作成した Issue 番号を渡し、専用の worktree で実装する。
3. コミットを確定してレビューへ渡し、状態が変わったら `kaggle-board set` でカードを更新する。

[Kaggle の解法調査・提出コマンド](docs/competition-start.md)、[Codex と Claude Code の引き継ぎ](docs/agent-workflow.md)、[Vast.ai のコマンド](docs/vast-ai.md) を利用できます。Vast.ai の自動投入・復旧と、データキャッシュの自動準備は [実行設計](docs/design.md) に残しています。
