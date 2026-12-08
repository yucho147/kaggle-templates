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

### 初回の配置

1. リポジトリのルートで `npm ci` を実行する。`npm exec -- wrangler login` と `npm exec -- wrangler whoami` で、本番に使う Cloudflare アカウントを確認する。`npm exec -- wrangler d1 create kaggle-board` で D1 を作り、Account ID とデータベース UUID を控える。[D1 マイグレーション](https://developers.cloudflare.com/d1/reference/migrations/)
2. 下のコマンドで本番用設定を作り、URL を無効にした状態で Worker を配置する。ビルドに成功すると、D1 の未適用マイグレーションに続けて Worker が配置される。`wrangler.toml` はローカル開発用として使う。

```bash
uv run --locked --no-default-groups kaggle-board-deploy configure \
  --account-id "$BOARD_ACCOUNT_ID" --database-id "$BOARD_D1_ID"
uv run --locked --no-default-groups kaggle-board-deploy plan
uv run --locked --no-default-groups kaggle-board-deploy apply
npm exec -- wrangler secret put BOARD_WRITE_TOKEN --config .wrangler.board-production.json
```

3. アカウントで Zero Trust を初めて使う場合は、オンボーディングを完了する。Cloudflare の案内では Free プランも支払い情報の登録が必要。Workers & Pages で対象 Worker の Access を開き、All traffic を保護する。Allow ポリシーは閲覧を許可するメールアドレスに限定する。CLI と MCP には別の Service Auth ポリシーとサービス用トークンを作る。Cloudflare のアカウントに GitHub でサインインする設定、ボードへの GitHub ログイン、Cloudflare と GitHub リポジトリのデプロイ連携はそれぞれ設定箇所が異なる。この手順では Wrangler からデプロイする。[Zero Trust の初期設定](https://developers.cloudflare.com/cloudflare-one/setup/) · [Worker の Access](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) · [GitHub ログイン](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/github/) · [サービス認証](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)
4. Cloudflare ダッシュボードでアカウントの `workers.dev` サブドメインを確認し、Access アプリケーションの AUD タグを控える。AUD を渡して本番設定を更新してから再配置する。以後の再デプロイにも同じ設定を使う。[workers.dev の設定](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/#disabling-workersdev-in-the-wrangler-configuration-file)

```bash
uv run --locked --no-default-groups kaggle-board-deploy configure \
  --account-id "$BOARD_ACCOUNT_ID" --database-id "$BOARD_D1_ID" --access-aud "$BOARD_ACCESS_AUD"
uv run --locked --no-default-groups kaggle-board-deploy apply
uv run --locked --no-default-groups kaggle-board-deploy verify
```

`verify` には `KAGGLE_BOARD_URL`、`CF_ACCESS_CLIENT_ID`、`CF_ACCESS_CLIENT_SECRET` を設定する。CLI で書き込むにはさらに Worker に登録した値を `KAGGLE_BOARD_WRITE_TOKEN` に設定する。ブラウザーではログアウト状態で Access に誘導されることと、GitHub ログイン後にページとカードが読めることを確認する。CLI の `403` が続く場合は、Service Auth ポリシーと Access アプリケーションの AUD を照合する。

### 再デプロイ

初回に生成した `.wrangler.board-production.json` を使い、`kaggle-board-deploy plan` と `kaggle-board-deploy apply` を実行する。設定ファイルは Git の管理対象外。別マシンでは同じ Account ID、D1 UUID、Access AUD から再生成する。マイグレーションは既存カードを読み取れるように設計する。Worker のロールバックは D1 のロールバックを伴わないため、データを変更するマイグレーションでは D1 の復旧手順を別途確認する。[D1 Time Travel](https://developers.cloudflare.com/d1/reference/time-travel/)

## GitHub Actions で再デプロイする

初回の限定公開とログイン確認を済ませてから、ボードをホストするリポジトリの Settings → Secrets and variables → Actions を開く。

1. **Secrets** に `CLOUDFLARE_API_TOKEN` を登録する。Cloudflare で CD 専用の API トークンを作り、対象アカウントの **Workers Scripts: Edit** と **D1: Edit** を付与する。この `workers.dev` 構成では、カスタムドメインのゾーン権限は不要。トークンは GitHub に直接登録する。[Cloudflare の GitHub Actions 設定](https://developers.cloudflare.com/workers/ci-cd/external-cicd/github-actions/) · [Cloudflare の権限一覧](https://developers.cloudflare.com/fundamentals/api/reference/permissions/)
2. **Variables** に `CLOUDFLARE_BOARD_DEPLOYMENT` を登録する。値は以下の形式で、実際の値に置き換える。この変数を登録したリポジトリだけでデプロイが有効になる。

```json
{
  "account_id": "<Cloudflare Account ID>",
  "database_id": "<D1 database UUID>",
  "access_aud": "<Worker Access application AUD>",
  "url": "https://kaggle-board.<account-subdomain>.workers.dev"
}
```

3. **Actions → Deploy Cloudflare task board → Run workflow** を開き、`main` を選んで初回の CD を確認する。その後は、Worker、HTML、D1 マイグレーション、ビルド設定の変更が `main` に入ったときに動く。

CD は未ログインのボードと API が指定した Access アプリに転送されることを確認し、ビルド、マイグレーション、配置を実行する。配置後にも同じ確認を行う。ローカルから確認する場合は、生成済みの本番設定がある状態で `uv run --locked --no-default-groups kaggle-board-deploy check-access --url "$KAGGLE_BOARD_URL"` を使う。ボード上の Issue やコンペ情報の更新は、Worker の再デプロイを必要としない。

## API と HTML

| 入り口 | 役割 |
| --- | --- |
| `GET /` | HTML の雛形を返す。ブラウザーが同一オリジンのボード API を読み込む。 |
| `GET /api/v1/board` | タイトル、スキーマの版、全カード、公開済みのコンペ情報。HTML とスナップショット出力が使用する。 |
| `GET /api/v1/summary?limit=5` | 状態別件数と対応待ちカードを最大指定件数で返す。上限は10件。 |
| `GET /api/v1/card?issue=<URL encoded ref>` | 1 Issue のカードと更新番号 `revision`。未登録は `404`。 |
| `PUT /api/v1/card` | カードを作成または更新する。作成時は `If-None-Match: *`、更新時は `If-Match: "<revision>"` を付ける。値が競合した場合は `412`。Access 認証と Bearer 書き込みトークンが必要。 |
| `PUT /api/v1/brief` | `kaggle-project publish` がコンペ情報を登録する。同じ slug を再公開すると置き換わる。Access 認証と Bearer 書き込みトークンが必要。 |

`src/kaggle_template/task_board.html.j2` を変更すると、スナップショットと Worker の次回ビルドに反映される。Worker は `web-shell` で生成した HTML をテキストモジュールとして読み込む。HTML を別に管理したい場合は、Wrangler のビルドコマンドで `web-shell --template <path>` を指定する。[Wrangler のテキストモジュール](https://developers.cloudflare.com/workers/wrangler/configuration/#bundling)
