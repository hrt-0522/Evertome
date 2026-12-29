# 準備する

Evertome を手元の Mac で動かし、画面を開くまでの手順です。エージェントを呼ばずに試すだけなら、[試すだけのとき](#試すだけのとき) の 4 行で足ります。

## 動く環境

| 要るもの | 何に使うか |
|---|---|
| macOS | 画面のサーバーとワーカーを launchd で常駐させ、ループが動いているあいだは Mac を眠らせない |
| Python 3.12 以上と [uv](https://docs.astral.sh/uv/) | 道具を動かす |
| git | 道具を取ってくる。本ごとの履歴を残す |
| Claude のプラン（サブスクリプション） | エージェントを動かす。利用枠を使う（作り物で動かすときは要らない） |
| GitHub CLI（gh）とそのログイン | 本ごとの控えのリポジトリを作る（なくても本は作れる） |
| Node.js | 画面を作り直すときだけ。ふつうは要らない |
| インターネット | 画面のビルドを GitHub の Release から受け取る（サーバーが起動するときに自分でする。画面のソースが変わったときだけ） |

図とページの書き出しに使う Tailwind の CLI と Chromium は、初めて書き出すときに自動で入ります。

要件書に Python のバージョンを書いた本では、そのバージョンがこの Mac に入っていれば、掲載コードを実際に動かして確かめます。入っていなければ「動かしていない」と記録します。新しい Python を勝手に入れることはありません。

## 試すだけのとき

launchd もエージェントのログインも要りません。利用枠を使わずに、画面と流れを確かめられます。

```bash
git clone https://github.com/hrt-0522/evertome.git
cd evertome
uv sync
uv run evertome serve --with-worker
```

http://127.0.0.1:8765 を開き、[チュートリアル](tutorial.md) に進みます。`--with-worker` は、要件定義の返事などの仕事を動かすワーカーを、サーバーの中で一緒に動かす指定です。止めるときは、ターミナルで Control + C を押します。

## 入れる

### 1. 道具を取ってくる

```bash
git clone https://github.com/hrt-0522/evertome.git
cd evertome
uv sync
```

このフォルダが**道具のフォルダ**です。作った本は、この中の `books/` に 1 冊 1 フォルダで入ります（道具の git には入りません）。コマンドは、どれもこのフォルダで動かします。

### 2. 常駐させる

画面のサーバーと、仕事（要件定義やチャットの返事・公開・控えなど）を動かすワーカーを、launchd で常駐させます。Mac を再起動しても、ログインしたときに自動で起きます。

```bash
uv run evertome launchd --write
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.server.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.worker.plist
```

ループ（本を作るプロセス）は、画面のサーバーが本ごとに起こします。サーバーが落ちても、ループは別のプロセスで動き続けます。サーバーやワーカーを起こし直しても、ループは止まりません。

### 3. 画面を開く

```bash
open http://127.0.0.1:8765
```

ブックマークしておくと便利です。この Mac で開いた画面は、ログインなしで使えます。

### 4. エージェントのログインを入れる

エージェントは、ターミナルの claude とは別の、このアプリ専用のログインで動きます。

1. ターミナルで `claude setup-token` を実行し、ブラウザで許可します。ターミナルの claude のログインは変わりません
2. 出てきたトークン（`sk-ant-oat01-` で始まる 1 行。1 年ほど使えます）をコピーします
3. 画面の左のメニューの「Settings」を開き、「アプリのログイン」の「トークン」に貼って「保存」を押します
4. 「確かめる」を押すと、軽いモデルに短い問い合わせを 1 回して、トークンが使えるかを確かめます（利用枠を少し使います）

> [!IMPORTANT]
> プランのトークンを入れてよいのは、自分のプランで自分のために使うときだけです。ほかの人のトークンを入れたり預かったりはしません（Anthropic の決まり。[Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)）。ほかの人が使うなら各自の API キーが前提ですが、今の道具は API キー（`sk-ant-api` で始まるもの）では動きません。

ログインが入っていないあいだは、本の一覧と本の概要の「あなたの番」に案内が出ます。ログインがなくても本は作れ、ループは「ログイン待ち」で待ちます（[設定・ログイン・利用枠](../guides/settings.md)）。

### 5. 控えのリポジトリの準備（任意）

本を作ると、道具が GitHub に非公開の控えのリポジトリ `book-<英語の名前>` を作り、本の履歴を送ります。Mac が壊れても本が残ります。作るのは Mac の gh なので、先にログインしておきます。

```bash
brew install gh
gh auth login
```

gh がなくても本は作れます。あとで本の「Settings」の「控え」の「控えのリポジトリを作る」で作れます（[バージョンの記録と変更の記録](../guides/versions.md)）。

## ほかの端末から開く

iPhone など、この Mac の外から開くこともできます（Tailscale の中から）。

1. サーバーを、受け付ける名前を足して起こします：`uv run evertome serve --allow-host <Tailscale の名前>`。常駐させているときは、`~/Library/LaunchAgents/local.evertome.server.plist` の起動の引数（ProgramArguments）に `--allow-host` と名前の 2 行を足し、`launchctl bootout gui/$(id -u)/local.evertome.server` のあと `launchctl bootstrap` で読み込み直します（`launchd --write` で書き直すと消えるので、そのときは足し直します）
2. ほかの端末で開くと「ログインが要ります」と出るので、「ログイン」を押し、Google のアカウントでログインします。ログインは外の ID 提供元（Auth0）に任せていて、使えるのは許したアカウントだけです
3. 終えるときは、左のメニューのいちばん下の「Sign out」を押します

外からのログインは、使わないと 15 日、長くても 30 日で切れます。サーバーを起こし直したときも、もう一度ログインします。ID 提供元の設定は、開発の文書の運用の手順にあります。

## 確かめる

- 本の一覧（「Books」）が開く
- 全体の「Settings」の「サーバーの状態」で、「コード」が「最新」になっている
- どのページの上にも、ワーカーが動いていない・サーバーが古い、という黄色の知らせが出ていない

知らせが出たときは [トラブルシューティング](../troubleshooting.md) を見ます。

## 次に読むもの

- [チュートリアル：作り物の本で一周する](tutorial.md)
