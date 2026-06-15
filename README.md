# 夜ごはんサイコロ 🍳🎲

「気分」と「かける時間」から、AI(Gemini)が今夜の晩ごはんを **3つ提案** してくれるスマホ向けWebアプリ。
迷ったら「1つに決めて！」ボタンで、サイコロのように1つに絞れる。

デジタル原っぱ大学のBot「HoppyOne」の仲間として作成。

## つかい方
1. スマホで開く
2. いまの「気分」を選ぶ（自由入力もOK）
3. かけられる「時間」(5/15/30/60分)を選ぶ
4. 「メニューを考えて！」を押す → AIが3つ提案
5. 迷ったら「1つに決めて！」でズバッと決定 🎯

## 構成（ファイル3+1つ）
- `app.py` … Flask製の本体。Gemini APIを呼ぶ。
- `templates/index.html` … スマホ向け画面（見た目と操作）。
- `requirements.txt` … 必要なライブラリ。
- `Procfile` … Railwayの起動方法。

## 動かすのに必要なもの
環境変数 `GEMINI_API_KEY` に、Google AI Studio で取った無料APIキーを入れる。
（コードには鍵を書かない。Railwayの「Variables」に設定する）

任意: `GEMINI_MODEL` でモデルを指定できる。未指定なら使えるFlash系を自動で選ぶ。

## デプロイ（Railway）
1. このリポジトリをGitHubに上げる
2. Railwayで「New Project」→「Deploy from GitHub repo」→このリポジトリを選ぶ
3. Variables に `GEMINI_API_KEY` を追加
4. 自動でデプロイ → 発行されたURLをスマホで開く

## 動作確認用のおまけURL
- `/api/health` … 鍵が入っているか・使うモデルを表示
- `/api/models` … このキーで使えるモデル一覧
