# 任意の品質コマンド設定
Pythonランナーを使う場合のみ変更する。初期 mode=template はアプリ未実装の構造確認用。承認後に mode=active と approval_reference を設定し、チェック単位でコマンドを配列（実行ファイル・引数の順）として記載する。
例（技術選定後、実際の環境に合わせて変更）：
- .NET: ["dotnet", "build", "06_ソースコード/Example.sln"]、["dotnet", "test", "07_テストコード/Example.Tests.csproj"]
- Node: ["npm", "--prefix", "06_ソースコード", "run", "build"]、["npm", "--prefix", "06_ソースコード", "test"]
上は架空のファイル/プロジェクト名を使う設定例であり実行未確認。Windowsでnpmが.cmdの場合は環境に適した実行方法を選び、CLIの版/可用性と引数を確認する。

不要なチェックは not_applicable=true、reason と approval_reference を人間の判断に基づいて指定（commandsは空）。testはactive時必須。公開用の --release-precheck は test/secret_scan/dependency_scan/sast の実コマンド必須。その他は適用外理由と承認。契約・ライセンス・脆弱性の確認、静的解析、依存検査のコマンドには意味ある検査と失敗時の非ゼロ終了が必要。単なるechoや常に成功するコマンドで合格扱いしない。

このランナーはコマンド終了値を検証するだけで、承認参照が真正か、各検査が充分かを保証しない。利用者はチェック内容と実結果を確認する。構成変更で必要なチェックを外さない。ランナーを使用しない場合でもquality-report.mdに実コマンド/手順・結果を記録し、必須項目の省略はしない。
