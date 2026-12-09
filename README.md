# Kaggle 実験テンプレート

GitHub Issue で実験の比較条件を定義するテンプレートです。Claude Code が実装・テスト・学習実行を担当し、Codex が起票の整理と必要に応じた独立レビューを担当します。タスクボードは Cloudflare Workers で表示し、カードを D1 に保存します。サンプルと実験結果のスナップショットは単一 HTML にも出力できます。

## 最初のローカル実行

```bash
uv sync --locked --extra mcp --extra kaggle
uv run --locked kaggle-smoke --output-dir ".local/smoke-$(date +%s)"
```

`uv sync` は NumPy、pandas、Polars、LightGBM、CatBoost、PyTorch、Pillow、Hugging Face Hub・Transformers・Datasets、scikit-learn を揃えます。上のコマンドは合成データで学習、交差検証、予測ファイルの生成を通します。実データでの設定と操作コマンドは [新しいコンペの始め方](docs/competition-start.md) を参照してください。

## サンプルのタスクボードを開く

```bash
uv run --locked --no-default-groups kaggle-board --state examples/board.json render \
  --brief examples/titanic.json --output outputs/task-board.html
open outputs/task-board.html
```

[HTML の雛形](src/kaggle_template/task_board.html.j2) にカードと列の配置、CSS をまとめています。Worker も同じ雛形を使います。別の表示を作るには雛形をコピーし、`render --template <path>` で指定できます。

## Cloudflare にボードを限定公開する

最初にボードをホストするリポジトリで1回だけ設定します。複数コンペのリポジトリから同じボードを使えます。

1. Node.js 22 以降と uv を用意し、`npm ci` を実行します。`npm exec -- wrangler login` で Cloudflare に認証し、`npm exec -- wrangler d1 create kaggle-board` で D1 を作ります。Cloudflare の Account ID と D1 の UUID を控えます。
2. `uv run --locked --no-default-groups kaggle-board-deploy configure --account-id "$BOARD_ACCOUNT_ID" --database-id "$BOARD_D1_ID"` で本番設定を生成し、同じコマンドのサブコマンド `apply` を実行して外部 URL が無効な状態で配置します。
3. Cloudflare の **Zero Trust** を初期設定します。Workers & Pages → 対象 Worker → **Access** で **All traffic** を選び、指定したメールアドレスだけを許可します。表示された Access の AUD を控えます。
4. 手順2の `configure` に `--access-aud "$BOARD_ACCESS_AUD"` を追加し、もう一度 `apply` を実行します。ログイン後のボードと、未ログイン時にボードと API が認証画面へ移動することを確認します。

[初回設定の詳細とトラブルシューティング](docs/cloudflare.md)

### GitHub Actions で再デプロイする

ボードをホストするリポジトリの **Settings → Secrets and variables → Actions** に、対象アカウントの Worker と D1 を更新できるトークンを `CLOUDFLARE_API_TOKEN` として登録します。変数 `CLOUDFLARE_BOARD_DEPLOYMENT` に Account ID・D1 UUID・Access AUD・ボードの URL を登録すると CD が有効になります。

`main` に Worker・HTML・マイグレーション・ビルド依存関係の変更が入ると、同時に1件ずつデプロイします。Actions タブの **Deploy Cloudflare task board** から手動実行もできます。Access の認証を配置前後に確認します。 [変数の JSON 形式とトークンの権限](docs/cloudflare.md#github-actions-で再デプロイする)

## 実験を始める

1. 新しいコンペのリポジトリで `uv run --locked kaggle-project init <コンペURL> --repo <owner/repo>` を実行する。生成される `competition.json` に公式資料を読んで確認した内容を記録する。コンペ固有・独自の用語もここに登録する。
2. `uv run --locked kaggle-project check --require-ready` で確認し、[Issue フォーム](.github/ISSUE_TEMPLATE/experiment.yml) に仮説と比較条件をまとめる。共有ボードを利用する場合は `uv run --locked kaggle-project publish` で、概要・ドメイン知識・用語集・出典をボードに反映する。
3. Claude Code をコンペのリポジトリで開き、`/kaggle-experiment owner/repo#36` のように Issue を指定する。Claude Code が専用の worktree で実装・テストし、Issue に定めた条件で学習を実行する。
4. 分割や評価指標を変更したときなどは、Claude Code の `kaggle-handoff` 出力を Codex に渡してコミットをレビューする。Claude Code が指摘対応や再実行を担当し、進捗は設定済みのボードに反映する。

[Kaggle の解法調査・提出コマンド](docs/competition-start.md)、[Codex と Claude Code の引き継ぎ](docs/agent-workflow.md)、[Vast.ai のコマンド](docs/vast-ai.md) を利用できます。Vast.ai の自動投入・復旧と、データキャッシュの自動準備は [実行設計](docs/design.md) に残しています。
