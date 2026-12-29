# PC-88VA の 40 MB SASI HDD で MINIX をビルドする

MINIX 1.7.5 の i86 版を 640 KiB のリアルモードで動かす。1 台の HDD にルート、`/usr`、コンパイラ、ライブラリ、ソースと作業領域が入る。動作確認には VAEG の VA、VA2 を使用した。PC-88VA 実機では未確認。

## 初回起動

Linux に Bash、GNU Make、C11 コンパイラ、Python 3、gzip、Git、patch、NASM、util-linux の `flock` と `fsck.minix` を用意する。配布物の [nakatamaho/minix](https://github.com/nakatamaho/minix/tree/33776be476aa613865b01cb518b6a24cabef762c/1.7.5/MINIX) を隣の `../../minix` に置く。別の場所に置いた場合は環境変数 `MINIX_DIR` にそのリポジトリのルートを指定する。

```sh
make verify
make check-sasi
export VAEG=/path/to/vaeg
export VAEG_ROMS=/path/to/roms
./run-pc88va.sh va2 sasi
```

`make sasi` は初期ディスクを生成する。`make check-sasi` は生成後にファイルシステム、IPL、カーネルの配置、コンパイラとソースを調べる。ここまでは ROM を使わない。

VAEG を直接操作する場合は、必ず HDI のコピーを使う。SASI 1 に接続し、HDD 起動を有効にして、フロッピーを抜いた状態でコールドブートする。メイン RAM は 640 KiB。起動スクリプトはディスクごとに専用の設定とバックアップメモリを使う。両機種の ROM とエミュレータは同梱していない。

| Linux での起動方法 | 原本 | 永続的な作業用ディスク |
|---|---|---|
| `./run-pc88va.sh va sasi` | `minix.hdi` | `work-va.hdi` |
| `./run-pc88va.sh va2 sasi` | `minix.hdi` | `work-va2.hdi` |
| `./run-pc88va.sh va self` | `self.hdi` | `self-va.hdi` |
| `./run-pc88va.sh va2 self` | `self.hdi` | `self-va2.hdi` |

すべて `build/va/sasi/` 以下に作る。各作業用ディスクは初回だけコピーされ、ビルドをやり直しても内容が残る。原本がなければ初回に自動生成する。`self` の初回はセルフビルドの時間がかかる。新しい原本からやり直すには、停止後に作業用 HDI を別の場所へ退避してから起動する。従来どおり引数が機種名だけなら [2HD 版](pc88va.md) が起動する。

## MINIX の中での操作

`pc88va login:` で `root` と入力する。初期パスワードは空。まずコンパイラの動作を確かめる。

```sh
uname -a
df
cd /
cc hello.c -o hello
./hello
```

`Minix pc88va 1.7 5 i86`、`/dev/hd0` の 40,590 ブロック、`HELLO VA I86` が確認できる。HDD は 1 ブロック 1,024 バイト。初期状態で約 22 MiB、ビルド後も約 15 MiB の空きがある。

![VA2 での df と C プログラムのコンパイル、実行結果](va-sasi-cc.png)

続けて本体をビルドする。VAEG 上で最初から実行すると数時間以上かかるため、ログを残す場合は下記の `make` 行を `make buildworld kernel >/build.log 2>&1` に置き換え、終了直後に `echo $?` が 0 であることを確認する。

```sh
cd /usr/src
make buildworld kernel
```

成功すると順に `LIBRARIES_OK`、`COMMANDS_OK`、`BUILDWORLD_OK`、`KERNEL_OK` が表示される。ビルド結果は `/usr/src` 以下に残る。

| ターゲット | 処理 |
|---|---|
| `make buildworld` | i86 ライブラリ 8 本、起動オブジェクト `ncrtso.o`、ブート用ツール、全コマンド群、キーマップ、`ps` を作る |
| `make kernel` | `kernel/kernel`、`mm/mm`、`fs/fs`、`tools/init` を作り、`tools/image` にまとめる |
| `make installkernel` | 変更を再ビルドし、ゲスト内で `tools/image` を検査・変換して次の起動に使う |
| `make restorekernel` | 次回から初期カーネルを使う。ソースとビルド結果は残す |
| `make clean` | ソースツリー内のビルド結果を削除する。起動中のディスクのカーネル選択は変わらない |

`buildworld` では使用中の `/bin`、`/usr/bin`、`/usr/lib` を更新しない。配布版の i86 ACK とライブラリでコンパイル・リンクする。`cc` のドライバ、`make`、シェルなど 226 本をビルドする。ACK のコンパイラ本体・アセンブラ・リンカは配布バイナリを使用する。ネットワークサーバーは VA 用の構成では無効。IBM PC 用ユーティリティやキーマップも配布版のビルド規則に従って生成するが、VA でのハードウェア制御には使わない。

## カーネルを切り替える

ビルドに成功したら MINIX の `/usr/src` で実行する。

```sh
make installkernel
halt
```

`Installed guest kernel`、続いて `PC-88VA halted.` を確認してから VAEG を閉じる。同じ作業用ディスクで再起動すると `SASI guest kernel` と表示される。元に戻すときも MINIX 内で操作する。

```sh
cd /usr/src
make restorekernel
halt
```

次の起動は `SASI base kernel` になる。VAEG のステート再開では起動ディスクを読み直さないため、切り替え時にはコールドブートする。

![ゲストでビルドしたカーネルで再起動し、VA で変更の有無を確認](va-sasi-kernel.png)

**起動ファイルの位置は固定。** `/boot.va` と `/boot.next` は移動、削除、手動コピーでの更新をしない。IBM PC 用の `make hdboot`、`fdisk`、`part`、`installboot` で VA の起動ディスクを書き換えない。IPL はゲスト側のヘッダやチェックサムが異常な場合、初期カーネルに戻る。カーネルを変更する前に停止済みの作業用 HDI をバックアップする。

カーネル内部の不具合で起動途中に停止する場合は自動で戻らない。ログインできない場合は VAEG を完全に終了し、Linux で [復旧ツール](../tools/va/restore_sasi.py) を使う。次の例では VA2 用の作業ディスクを読み、初期カーネルを選択した `recovered.hdi` を新規作成する。元の HDI と既存の出力ファイルは上書きしない。

```sh
python3 tools/va/restore_sasi.py build/va/sasi/work-va2.hdi recovered.hdi
```

新しいファイルを VAEG の SASI 1 に接続してコールドブートする。この操作は起動選択の変更だけを行う。ファイルシステムの損傷や初期カーネルの破損にはバックアップを使う。

## 実装

- [ビルドスクリプト](../tools/cross/build.sh) は作業用コピーだけに [VA パッチ](../pc88va/va.patch) と [SASI パッチ](../pc88va/sasi.patch) を適用する。初期カーネルと `ps` をクロスビルドし、[ディスク作成処理](../tools/va/sasi.py) が同じ VA 用ソースとヘッダを HDD に収録する。カーネル用のオブジェクトと `tools/image` は初期ソースツリーに入れない。
- HDI は 4,096 バイトのヘッダに、615 シリンダ × 8 ヘッド × 33 セクタ × 256 バイトを続けた 41,568,256 バイト。ヘッダを外したものが `minix.img`。ディスク全体を単一の MINIX V1 とし、`/dev/hd0` はデバイス番号 3,0。パーティション表は使わない。
- [IPL](../pc88va/boot.asm) は 3000:0000 にロードされた先頭 512 バイトから実行を始める。INT 81h で残り 512 バイトとカーネルを取得し、1400:0000 に制御を移す。起動後は [SASI ドライバ](../pc88va/sasi/wini.c) がポート 80h/82h、DMA チャネル 0、IRQ9 を使う。タイムアウトは 2 秒、最大 3 回試行する。対象は 40 MB のターゲット 0 のみ。
- [追加ターゲット](../pc88va/sasi/targets.mk) は常駐する `make` の数を減らすため各サブディレクトリを順番に処理する。通常の `make` は `chmem =35000` 相当とし、元の実行ファイルは `makefull` として保存する。`bc` の一時コンパイラを直接依存関係に加え、`commands/simple` では巨大なインストール規則を除いたビルド用 Makefile を作る。
- [vainstall](../pc88va/sasi/vainstall.c) は 4 本の i86 実行形式とサイズを検査する。予約済みの `/boot.next` を無効化してから実行時の配置に従って書き込み、同期後に最後にヘッダを有効にする。先頭 1 KiB がヘッダで、残りの 368 KiB がカーネルなどの格納領域。初期の `/boot.va` は保存する。
- RTC 読み出しは未実装。初回は 2000 年 1 月 1 日 UTC から始め、ビルド後に保存した `/etc/vatime` を次回起動時に読み込む。これは増分ビルド用の時刻で、実際の日付とは異なる。

## 検証を再現する

次の操作は Linux で行う。検証は原本のコピーで実行し、手元の作業用ディスクには触れない。

```sh
make test-sasi
python3 tools/va/check_sasi.py --built build/va/sasi/self.hdi
```

[バッチ試験機](../tools/va/machine.c) が IPL、VA 用カーネル、MM、FS、init、シェル、コンパイラを順に実行する。テストに必要なファームウェア呼び出し、割り込み、タイマー、キーボード、SASI と DMA を模擬する。MINIX のシステムコールはゲストのカーネルとサーバーが処理する。ROM は不要で、実機のタイミングや周辺機器全般は再現しない。

[通し試験](../tools/va/test_sasi.py) は初期 HDD でセルフビルド、インストール、再起動を実行し、[生成物](../tools/va/check_sasi.py) を照合する。続けて別のコピーで起動メッセージの変更、再インストール、元のカーネルへの復帰、破損検出、SASI 再試行、末尾のブロックの読み書き、クリーン処理を確認する。全部に成功したときだけ `self.hdi` と初回コンソール出力 `self.log` を更新する。

さらに、最初のビルドで作った `make`、`cc` ドライバ、ライブラリを別のコピーに入れ、`make clean` から全体を再生成して比較できる。次のコマンドでは元の `self.hdi` と作業用ディスクは変わらない。

```sh
python3 tools/va/test_sasi.py --built build/va/sasi/self.hdi --bootstrap
```

VAEG と ROM を指定した環境では次の試験も行える。

```sh
make test-sasi-vaeg
python3 tools/va/test_sasi_vaeg.py --built build/va/sasi/self.hdi
python3 tools/va/test_sasi_vaeg.py --model va2 --full
```

最初の 2 行は初期ディスクとビルド済みディスクを VA と VA2 で起動し、ログイン、コンパイル、HDD から 2HD へのコピー、停止を検証する。最後の行は VA2 で初期ディスクから全ビルドとインストールを行い、生成した HDI で再起動する長時間試験。`--model va` も選べる。Linux 側の試験用ディレクトリには画面とログが残る。[検証結果とハッシュ](sasi-check.txt)も参照。

## VAEG 上での全ビルド結果

VA と VA2 でも初期 HDD から全ビルドとインストールを実行し、それぞれの機種でゲストカーネルの起動を確認した。コマンド 226 本とカーネルイメージは両機種とバッチ試験機でバイト単位で一致した。

配布 ZIP の `va-built.hdi` は VA で作成した HDD で、`va-built.log` はその中の `/build.log`。VA ではエミュレータの保存状態と同時点の HDD を組み合わせて再開し、停止後のファイルシステム検査を修復なしで通過した。VA2 は強制停止後に複製を修復してビルドを再開し、完了後にも割り当て表の 1 ビットを修正した。この試験用 VA2 ディスクは配布 ZIP に含めていない。
