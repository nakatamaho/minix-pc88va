# MINIX 2.0.4 for PC-88VA / VA2

MINIX 2.0.4 の i86 リアルモード版を VAEG の VA と VA2 で動かす実験。実機では未確認。起動時に主 RAM 上部や GVRAM の書き込み検査を行うので、VAEG と複製したディスクを使用する。

| 形式 | ファイル | メモリ合計 | MM 起動時の空き |
|---|---|---:|---:|
| 40 MB SASI | `build/sasi/minix.hdi` | 896 KiB | 643 KiB |
| 40 MB SASI メニュー版 | `build/memopt/minix.hdi` | 640 / 896 KiB | 386 / 642 KiB |
| 2HD | `build/fd/minix.d88` | 512 KiB | 263 KiB |

## ビルドと起動

このリポジトリ全体を使う。共通の i86 インタプリタ、ディスク作成処理、TSP コンソール、GVRAM の検査コードは隣の `1.7.5/` から読み込む。OS 本体、ヘッダ、コマンド、ACK は [MINIX 2.0.4 配布物](https://download.minix3.org/previous-versions/Intel-2.0.4/) のもの。原本の [LICENSE](LICENSE) と各ファイルの著作権表示を参照。

Linux で Bash、curl、GNU Make、C11 コンパイラ、Python 3、NASM、gzip、tar、patch、sha256sum、flock、fsck.minix を用意する。リポジトリ直下から実行する。

```sh
cd 2.0.4
make fetch
make check-sasi
make check-va
make memopt
export VAEG=/path/to/vaeg
export VAEG_ROMS=/path/to/roms
./run-pc88va.sh va2 memopt
```

配布物の保存先は `build/dist/`。別の場所を使う場合は `MINIX204_DIR` に絶対パスを指定する。`media.sha256` は初回取得時に記録した照合値。ビルド時に5ファイルを検査する。ROM とエミュレータは同梱しない。

起動スクリプトの第1引数は `va` または `va2`、第2引数は `sasi`、`memopt`、`2hd`、`self`。機種別の作業コピーに書き込む。再ビルド後も既存の作業コピーを使うので、新しい原本で試す場合は停止後に作業コピーを別名で保存する。

![起動メニュー](docs/menu.png)

メニュー版は表示から5秒以内に上段キーで `256` と入力して Enter を押すと 896 KiB になる。Enter だけ、時間切れ、誤入力は 640 KiB。固定版は自動的に 896 KiB を検査する。拡張検査の失敗時は停止する。

ログイン名は `root`、初期パスワードは空。HDD 版では次を試せる。終了は `sync` と `halt` で行う。

```sh
uname -a
cc hello.c -o hello && ./hello
sync
halt
```

![VA2 のメニュー版でコンパイルし実行](docs/compile.png)

## MINIX 上でカーネルを更新する

固定版とメニュー版の両方に対応。メニュー版は `256` と Enter で拡張してから、ゲストシェルで次を実行する。2HD にはコンパイラとソースを収録しない。

```sh
cd /usr/src
make installkernel
sync
halt
```

同じディスクから再起動すると IPL に `SASI guest kernel` と表示される。元に戻すには `/usr/src` で `make restorekernel` を実行し、停止・再起動する。初期カーネルは `/boot.va`、更新領域は `/boot.next`。この2ファイルの物理配置を維持するため削除や再作成をしない。

固定版の896 KiBで全体ビルドとカーネル再起動を確認した。ライブラリとコマンドを再コンパイルする追加ターゲットは `cd /usr/src && make buildworld kernel`。生成物はソースツリー内に残り、実行中のユーザーランドは置き換えない。TCP/IP サーバー `inet` は MINIX 上でコンパイル確認済み。ネットワークドライバは無効で、通信は未検証。

[移植の要点と試験手順](docs/validation.md)
