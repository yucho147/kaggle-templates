# Cloudflare Workers と D1

Worker が自作の HTML とカード API を提供する。D1 が共有ボードの保存先で、GitHub Issue が実験の判断や履歴の保存先になる。Python の CLI と MCP は uv で動かす。Worker の Wrangler は `package-lock.json` で管理する。

## ローカルで起動する

リポジトリのルートで `uv` と Node.js 22 以降を使う。

```bash
uv sync --locked --no-default-groups
npm ci
npm exec -- wrangler d1 migrations apply DB --local
npm run dev -- --ip 127.0.0.1 --var BOARD_WRITE_TOKEN:local-board-only
```

別のターミナルからテストカードを登録し、`http://127.0.0.1:8787` を開く。`[access.dev]` はローカル用の Access 認証を模擬する。例の書き込みトークンはローカルプロセスでのみ使う。[Cloudflare Access のローカルテスト](https://developers.cloudflare.com/workers/configuration/cloudflare-access/#test-ctxaccess-locally)

```bash
export KAGGLE_BOARD_URL=http://127.0.0.1:8787
export KAGGLE_BOARD_WRITE_TOKEN=local-board-only
uv run --locked kaggle-board --remote set 'owner/repo#36' \
  --title '集約方法を比較する' --stage waiting_human \
  --next-action '評価差と推論時間を確認する' --run-id issue36-b
```

## Cloudflare に配置する

1. Wrangler で Cloudflare にログインし、`npm exec -- wrangler d1 create kaggle-board` で D1 を作る。発行された ID を `wrangler.toml` の `database_id` に設定し、`npm exec -- wrangler d1 migrations apply DB --remote` でテーブルを作る。[D1 マイグレーション](https://developers.cloudflare.com/d1/reference/migrations/)
2. `npm exec -- wrangler deploy` で Worker を配置する。初期設定では `workers.dev` とプレビュー URL が無効で、公開ルートは空。`npm exec -- wrangler secret put BOARD_WRITE_TOKEN` で長いランダム値を設定する。
3. Cloudflare Access で Worker 全体を保護し、GitHub をログイン手段として登録する。Allow ポリシーでブラウザーの利用者を指定し、Service Auth ポリシーで CLI と MCP 用のサービス認証情報を設定する。設定後に使うカスタムドメインまたは `workers.dev` を有効にする。Worker は Access が認証した `ctx.access` を必須にしている。[Worker の Access](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) · [GitHub ログイン](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/github/) · [サービス認証](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)
4. CLI と MCP を起動する環境に `KAGGLE_BOARD_URL`、`CF_ACCESS_CLIENT_ID`、`CF_ACCESS_CLIENT_SECRET` を設定する。書き込み担当の CLI 環境には `KAGGLE_BOARD_WRITE_TOKEN` も設定する。Worker の `BOARD_WRITE_TOKEN` と同じ値を使う。ブラウザーの閲覧には GitHub ログインを使う。

## API と HTML

| 入り口 | 役割 |
| --- | --- |
| `GET /` | HTML の雛形を返す。ブラウザーが同一オリジンのボード API を読み込む。 |
| `GET /api/v1/board` | タイトル、スキーマの版、全カード。HTML とスナップショット出力が使用する。 |
| `GET /api/v1/summary?limit=5` | 状態別件数と対応待ちカードを最大指定件数で返す。上限は10件。 |
| `GET /api/v1/card?issue=<URL encoded ref>` | 1 Issue のカード。未登録は `404`。 |
| `PUT /api/v1/card` | 同じ Issue のカードを作成または全項目更新する。Access 認証に加え、Bearer 書き込みトークンが必要。 |

`src/kaggle_template/task_board.html.j2` を変更すると、スナップショットと Worker の次回ビルドに反映される。Worker は `web-shell` で生成した HTML をテキストモジュールとして読み込む。HTML を別に管理したい場合は、Wrangler のビルドコマンドで `web-shell --template <path>` を指定する。[Wrangler のテキストモジュール](https://developers.cloudflare.com/workers/wrangler/configuration/#bundling)
