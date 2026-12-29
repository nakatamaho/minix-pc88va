# MINIX 1.7.5 i86 の HDD リファレンス

IBM PC 互換機の DOSBox 0.74-3 で、MINIX 自身のコンパイラを使ってカーネルを作る。PC-88VA への移植前に、機種依存部を変更していないシステムと比較するための環境。

## 起動

Linux ホストで Bash、Python 3、gzip、flock、DOSBox を使う。作業ディレクトリで以下を実行する。

```sh
./run-i86-hdd.sh
```

初回のみ、隣の `../../minix/1.7.5/MINIX` から永続ディスク `build/ref.img`（63 MiB）を作る。配布物の場所を変える場合は `MINIX_DIR=/path/to/minix ./run-i86-hdd.sh` とする。イメージ作成だけなら `./run-i86-hdd.sh create` を使える。既存ディスクは上書きしない。以前の `run-i86.sh` は毎回初期状態に戻るフロッピー起動用。

`i86ref login:` に `root` と入力する。配布版初期状態ではパスワードは不要。外部ネットワークから隔離したローカル検証用とする。

```sh
uname -p
df
ls -l /minix
```

`uname -p` は `i86`。DOSBox の CPU 判定に基づく `uname -m` は `i486`。ブートモニタに `processor=86` を渡し、16 ビットカーネルの実モード経路を使う。DOSBox は 8086 以降の命令も受け付けるため、8086 命令限定の検証には別途 CPU の制約が必要。

## MINIX 内でのビルドとインストール

初回は `/rebuild` を実行。これは `/usr/src/tools` で配布版の `make hdboot` を実行し、成功時に `sync` して `BUILD_OK` と表示する。ソース変更後も同じコマンドで差分ビルドできる。全コンパイルをやり直す場合は以下を実行する。

```sh
cd /usr/src/tools
make clean
/rebuild
ls -l /minix
sync
halt
```

`System Halted` が出たら DOSBox を Ctrl+F9 で終了する。起動中に HDD ファイルを差し替えたり、ホスト側で書き換えたりしない。終了後にホストで以下を実行する。

```sh
./run-i86-hdd.sh check
./run-i86-hdd.sh
```

検査では各イメージの kernel、mm、fs、init の実行形式が A_I8086 であることと、最新のインストール済みイメージが `/usr/src/tools/image` とバイト単位で一致することを確認する。初回ビルド前は再ビルド済みイメージがないため検査は失敗する。

配布版は `/minix/1.7.5`。初回の再ビルドで `/minix/1.7.5r0` が追加される。ブートモニタは `/minix` の中で更新日時が最も新しいファイルを選ぶ。次のビルドで前回のリビジョンが削除される場合があるため、比較用に残す場合は終了後に HDD 全体をバックアップする。

## ディスクの構成

DOSBox から BIOS ドライブ 0x80 を直接起動する。CHS は 128 シリンダ、16 ヘッド、63 セクタ、512 バイト/セクタ。フロッピー交換式の setup に相当するファイル展開とブートセクタの設定をホストで行う。コンパイル、リンク、カーネルのインストールはゲストで行う。

| デバイス | 開始 LBA | 容量 | 内容 |
|---|---:|---:|---|
| /dev/hd1 | 63 | 2,500 KiB | I86/ROOT.gz、起動設定、/rebuild |
| /dev/hd2 | 5103 | 60,000 KiB | I86/USR.gz、I86/USR.TAZ、SYS.TAZ、CMD.TAZ |

両方とも MINIX V1 ファイルシステム。配布版の masterboot と bootblock を使い、BIOS ディスクドライバを選択する。DOSBox に合わせてプライマリパーティションを二つ使う。実ディスクへの書き込みは行わない。

## 初回の検証結果

[コンパイル](i86-compile.png)から [hdboot の完了](i86-hdboot.png)までを MINIX 内で確認した。[ブート画面](i86-loader.png)の revision 0 から再ログインし、`uname -p` と `df` を確認した。DOSBox 0.74-3 はゲストの `reboot` で終了するため、ホストから同じ起動スクリプトをもう一度実行した。

[検査結果](i86-check.txt)のとおり、初回の出力は 110,080 バイトで、元の I86/ROOT.gz 内の /minix/1.7.5 と完全一致した。比較用に `build/1.7.5r0` へ取り出した。これは kernel、mm、fs、init を含む MINIX ブートモニタ用のイメージである。
