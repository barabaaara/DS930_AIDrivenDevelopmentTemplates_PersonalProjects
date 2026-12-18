# 任意の品質コマンド設定
Pythonランナーを使う場合のみ変更する。初期 mode=template はアプリ未実装の構造確認用。承認後に mode=active と approval_reference を設定し、チェック単位でコマンドを配列（実行ファイル・引数の順）として記載する。
例（技術選定後、実際の環境に合わせて変更）：
- .NET: ["dotnet", "build", "06_ソースコード/Example.sln"]、["dotnet", "test", "07_テストコード/Example.Tests.csproj"]
- Node: ["npm", "--prefix", "06_ソースコード", "run", "build"]、["npm", "--prefix", "06_ソースコード", "test"]
上は架空のファイル/プロジェクト名を使う設定例であり実行未確認。Windowsでnpmが.cmdの場合は環境に適した実行方法を選び、CLIの版/可用性と引数を確認する。

軽量・試作を含む全プロファイルで、実装後は `test`、`secret_scan`、`sast` の実コマンドが必須。P4の `--release-precheck` はさらに `dependency_scan` を必須とする。P3の通常実行やCIの結果だけでP4へ進まない。これ以外の検査は適用外の場合に限り、人間の判断に基づき `not_applicable=true`、`reason` と `approval_reference` を指定し、`commands` を空にする。従来の設定で必須検査を適用外にした場合は、承認後に実コマンドを入れ、`not_applicable=false` に戻す。

検査は対象に対して意味のある内容を実行し、失敗時に非ゼロで終了すること。単なるechoや常に成功するコマンドで合格扱いしない。[代替CIへの移行](../.github/github-setup.md)でも同じ最低条件を守る。

このランナーはコマンド終了値を検証するだけで、承認参照が真正か、各検査が充分かを保証しない。利用者はチェック内容と実結果を確認する。構成変更で必要なチェックを外さない。ランナーを使用しない場合でもquality-report.mdに実コマンド/手順・結果を記録し、必須項目の省略はしない。
