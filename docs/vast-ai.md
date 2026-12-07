# Vast.ai の実行コマンド

1台の Linux x86-64 GPU インスタンスで、ソース固定と成果物回収を手動で通す手順。Vast CLI の `search offers`、`ssh-url`、`create instance`、`stop instance` を使う。SSH 鍵と API キーは Vast.ai の手順で設定する。[SSH 接続](https://docs.vast.ai/guides/instances/connect/ssh)

```bash
bash scripts/vast.sh offers 60 16
# OFFER_ID は選んだオファー、IMAGE_REF は digest で固定した CUDA 対応イメージ
vastai create instance "$OFFER_ID" --image "$IMAGE_REF" --disk 60 --ssh --direct
bash scripts/vast.sh instances
bash scripts/vast.sh ssh-url "$INSTANCE_ID"
```

返されたユーザー、ホスト、ポートに対応する SSH 設定を `vast-01` などの名前で登録する。ホスト鍵を確認してから接続する。標準ロックの Linux x86-64 向け PyTorch は CUDA 12.8 版。使用する GPU・ドライバーと、イメージ内の `uv` を事前に確認する。[uv の PyTorch 設定](https://docs.astral.sh/uv/guides/integration/pytorch/)

```bash
bash scripts/vast.sh check vast-01
bash scripts/vast.sh stage vast-01 issue36-a HEAD
ssh -t vast-01 'tmux new -s issue36-a'
```

`stage` は選んだコミットの `pyproject.toml`、`uv.lock`、`.python-version`、`configs/`、`src/` をアーカイブ化し、転送後に SHA-256 を照合して展開する。キャッシュや認証情報は別に配置する。インスタンス切り替え時は SSH の別名と配送先の対応を見直す。

以下は tmux 内での動作確認。`kaggle-train` の標準モデルは CPU 用なので、CUDA の動作は先に別コマンドで検証する。`KAGGLE_DATA_DIR` は許可されたコンペデータの絶対パスに設定する。

```bash
cd ~/kaggle-runs/issue36-a/source
uv sync --locked --no-default-groups --group ml
uv run --locked --no-default-groups --group ml python -c \
  'import torch; assert torch.cuda.is_available(); print(torch.version.cuda, torch.cuda.get_device_name(0))'
uv run --locked --no-default-groups --group ml kaggle-train \
  --config configs/tabular-baseline.toml --data-dir "$KAGGLE_DATA_DIR" --output-dir ../output \
  --code-sha "$(cat ../commit.txt)"
```

学習とログ出力が終わったら、インスタンス側でアーカイブの作成とダイジェストの公開を順番に行う。

```bash
cd ~/kaggle-runs/issue36-a
test -s output/metrics.json && \
  tar -cf artifacts.tar.tmp commit.txt output && \
  mv artifacts.tar.tmp artifacts.tar && \
  sha256sum artifacts.tar | cut -d ' ' -f 1 > artifacts.sha256.tmp && \
  mv artifacts.sha256.tmp artifacts.sha256
```

Mac に回収し、`Verified` が出てからアーカイブを確認する。失敗した場合は、新しいローカル出力先を指定して同じ run を再回収できる。

```bash
bash scripts/vast.sh fetch vast-01 issue36-a .local/collected/issue36-a
tar -tf .local/collected/issue36-a/artifacts.tar
vastai stop instance "$INSTANCE_ID"
```

Stop 後もストレージの課金は続く。データと成果物を回収済みで、インスタンスが不要になった場合は `vastai destroy instance "$INSTANCE_ID"` を使う。テンプレートは運用者が各コマンドを実行する方式。自動投入、再試行、停止の競合処理は [実行設計](design.md) を参照する。[Vast.ai の停止と破棄](https://docs.vast.ai/guides/instances/manage-instances#starting-stopping-and-destroying)
