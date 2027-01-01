# MINIX 2.0.4 for PC-88VA / VA2

MINIX 2.0.4 の i86 リアルモード版を VAEG の VA と VA2 で動かす実験。実機では未確認。起動時に主 RAM 上部や GVRAM の書き込み検査を行うので、VAEG と複製したディスクを使用する。

| 形式 | ファイル | メモリ合計 | MM 起動時の空き |
|---|---|---:|---:|
| 40 MB SASI | `build/sasi/minix.hdi` | 896 KiB | 643 KiB |
| 40 MB SASI メニュー版 | `build/memopt/minix.hdi` | 640 / 896 KiB | 386 / 642 KiB |
| 2HD | `build/fd/minix.d88` | 512 KiB | 263 KiB |

## VAEG のホストフォルダー共有

HOSTDRV 版は 80 桁 × 25 行、8 × 16 ドットのブロックカーソルを使用する。起動時に Enter または 5 秒間の無入力で 640 KiB、上段の数字キーで `256` を入力して Enter で 896 KiB になる。

同梱の拡張版VAEGと更新済みHDIで `--hostdrv-minix` を指定すると、`Makefile` や `.profile` などの名前を大文字・小文字を区別して最大14バイトまで扱える。省略時は従来のDOS 8.3形式。旧版の作業用HDIは退避してから起動する。

[HOSTDRV 専用版の手順](docs/host.md) を参照。Linux では `make host` の後に `./run-pc88va.sh va2 host "$HOME/va-share" --hostdrv-minix`、Windows では `run-host.cmd "C:\VAshare" --hostdrv-minix` で既存フォルダーを指定する。MINIX に root でログインして `mount -r /dev/host /host` を実行する。書き込みには起動時の `--write` と `mount /dev/host /host` の両方が必要。Windows は実行未確認。

VAEG 拡張版は `make vaeg-host` でビルドする。起動前に `export VAEG="$PWD/build/vaeg-host/build/linux-ci-gcc/sdl2/vaeg" VAEG_REMOUNT=1` を設定すると、正常なアンマウント後に同じフォルダーを再マウントできる。Windows 用キットは `make host-win` で作成する。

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

起動スクリプトの第1引数は `va` または `va2`、第2引数は `sasi`、`memopt`、`2hd`、`self`、`host`。省略時はメニュー版の `memopt` を使う。機種別の作業コピーに書き込む。再ビルド後も既存の作業コピーを使うので、新しい原本で試す場合は停止後に作業コピーを別名で保存する。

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

固定版の896 KiBで全体ビルドとカーネル再起動を確認した。ライブラリとコマンドを再コンパイルする追加ターゲットは `cd /usr/src && make buildworld kernel`。生成物はソースツリー内に残り、実行中のユーザーランドは置き換えない。TCP/IP サーバー `inet` は MINIX 上でコンパイル確認済み。TCP/IP 通信には下記のネットワーク版を使用する。

[移植の要点と試験手順](docs/validation.md)

## TCP/IP 通信

ネットワーク版では VAEG の VA と VA2 を RS-232C の SLIP で接続する。
各ゲストで MINIX 2.0.4 標準の `inet` と `slip` を実行する。固定 896 KiB の
40 MB SASI ディスクを2枚使用する。通常の HDD 版やメニュー版は従来どおり。
実機、外部 LAN、インターネットへの接続は未検証。

Linux で上記のビルド環境と、VAEG をビルドできる環境を用意する。
`VAEG_SRC` は VAEG のローカル Git リポジトリを指定する。
通常の VAEG のシリアル入力は固定長なので、通信専用の実行ファイルを別途作成する。
元の VAEG の作業ツリーは変更しない。

```sh
cd 2.0.4
export VAEG_SRC="$HOME/vaeg"
export VAEG_ROMS=/path/to/roms
make fetch
make net vaeg-net
./run-net.sh
```

起動ごとに `build/link-*/` に専用のディスクコピーと通信記録を作る。
VA 側は `build/net/minix.hdi`、VA2 側は `build/net/peer.hdi` を原本とする。
両方の画面で `root` としてログインし、`ifconfig` でアドレスを確認する。

先に VA（10.0.0.1）で待ち受ける。

```sh
vatcp listen 5678 fromVA
```

`TCP listening` を確認後、VA2（10.0.0.2）から接続する。

```sh
vatcp 10.0.0.1 5678 fromVA2
```

VA には `TCP received: fromVA2`、VA2 には `TCP received: fromVA` が表示される。
`vatcp` は双方が1行ずつ送信して終了する。再度試す場合は別のポート番号を使える。
終了時は各ゲストで `sync` と `halt` を実行する。通信記録には平文が残るので、
機密情報を送信しない。詳しくは[通信試験](docs/network.md)を参照。
