# PC-88VA 版の使い方（2HD）

MINIX 1.7.5 の i86 版を 512 KiB のリアルモード環境で動かす。2HD 1 枚に IPL、kernel、mm、fs、init、ルートファイルシステムとシェルを収めた。VA と VA2 のいずれでも同じディスクから起動できる。動作を確認した環境は VAEG の SDL2 版。

## ディスクを作る

Linux で Bash、GNU Make、C11 コンパイラ、Python 3、gzip、Git、patch、NASM、util-linux の flock と fsck.minix を用意する。配布物は [nakatamaho/minix](https://github.com/nakatamaho/minix/tree/33776be476aa613865b01cb518b6a24cabef762c/1.7.5/MINIX) のものを使う。下記は両リポジトリを隣り合わせに置いた場合の例。

```sh
cd minix-pc88va/1.7.5
make verify
make check-va
```

別の場所に配布物があれば `export MINIX_DIR=/path/to/minix` を先に実行する。`make va` でビルドだけ、`make check-va` でビルドと媒体の検査を実行する。ROM とエミュレータはこの段階では不要。

| `build/va/` 以下の出力 | 用途 |
|---|---|
| `minix.d88` | VAEG で使用する起動ディスクの原本 |
| `minix.img` | 同じ 2HD のセクタデータ 1,261,568 バイト。先頭 1 KiB は IPL |
| `minix.ipl`、`minix.lst` | IPL バイナリと NASM のリスト |
| `minix.json` | 配置、チェックサム、各プロセスのセグメントとサイズ |
| `cross/image` | 4 プロセスをまとめた VA 用の MINIX ブートイメージ |

## ログインと停止

```sh
export VAEG=/path/to/vaeg
export VAEG_ROMS=/path/to/roms
./run-pc88va.sh va
```

VA2 は最後の引数を `va2` にする。各モデルに必要な ROM は手元のものを使用する。VAEG が PATH にあれば `VAEG` は省略できる。

初回は `minix.d88` から書き込み可能な `work-va.d88` または `work-va2.d88` を作成する。2 回目以降は同じ作業用ディスクで起動する。再ビルドした版に切り替えるには、ゲストを停止してから既存の作業用ディスクを別名で保管し、スクリプトを再実行する。同じディスクを他のエミュレータと同時に開かない。

ログイン名は `root`。配布版から引き継いだ空パスワードのローカル検証環境。次の例ではドライブ 1 にファイルを保存する。

```text
pc88va login: root
MINIX 1.7.5 for PC-88VA / i86
# uname -a
Minix pc88va 1.7 5 i86
# echo VA-175 > /proof
# sync
# halt
```

`PC-88VA halted.` と表示されてから VAEG を閉じる。次回起動時に `cat /proof` で内容を確認できる。ドライブ 1 は稼働中に取り出さない。`/boot.va` の位置は IPL に記録しているので、移動や上書きは避ける。

## ドライブ 2 を使う

Linux で次のコマンドを実行すると空の MINIX V1 ディスクができる。指定したファイルが存在する場合はエラーで終了する。

```sh
python3 tools/va/data_disk.py build/va/data.d88
```

VAEG のドライブ 2 に `data.d88` を入れた後、MINIX 側で次のように使う。取り出す前に `umount` が成功したことを確認する。書き込み禁止の媒体は `mount /dev/fd1 /mnt -r` で開く。

```sh
mount /dev/fd1 /mnt
cp /bin/sh /mnt/test
cmp /bin/sh /mnt/test
sync
umount /dev/fd1
```

## 移植した部分

[Linux 上の ACK ビルド](cross.md)で `build/va/cross/root/usr` にソースをコピーし、[va.patch](../pc88va/va.patch) と [kernel ディレクトリ](../pc88va/kernel) の変更を適用する。比較用の `include/`、`src/`、`man/` はそのまま残る。機種に依存する `ps` も VA 用にビルドする。

| 機能 | 実装 |
|---|---|
| [IPL](boot.md) | ROM の INT 80h で 2HD からロード。チェックサムを確認して 1400:0000 に制御を移す |
| 割り込み | 8259 のマスター 0188h/018Ah、スレーブ 0184h/0186h。ベクタは 08h と 10h から、カスケードは IRQ7 |
| タイマー | TCKS は FFF0h、PIT は 01A0h/01A6h。1,996,800 Hz を 33,280 分周して IRQ0 を毎秒 60 回発生させる |
| コンソール | ROM の INT 83h で 80 桁 20 行に出力。TTY と termcap に同じ画面サイズを設定 |
| キーボード | IRQ1 で 01C1h の押下・解放コードを取り込み、TTY で英数、記号、Shift、Ctrl、矢印などに変換 |
| フロッピー | ドライブ 1 と 2 を `/dev/fd0` と `/dev/fd1` に割り当てる。カーネルは 01B0h～01BAh の FDC を直接制御し、DMA チャネル 2 と IRQ11 を使用 |

FDC は両面 77 シリンダ、1 トラック 8 セクタ、1 セクタ 1,024 バイトに固定した。同一トラックの連続要求は最大 8 KiB ずつ転送する。起動後にドライブを開くときは装填と書き込み禁止を確認する。コマンドの割り込み待ちは 2 秒、転送試行は最大 3 回。

## 検証と制限

| Linux 側で実行するコマンド | 確認する内容 |
|---|---|
| `make check-va` | D88 の全セクタと IMG の一致、V1 の整合性、IPL と 4 プロセスの配置、デバイス番号、全実行ファイルの形式。壊れたヘッダや異なる CPU の検出 |
| `make test-loader` | 比較用の IBM PC 版を読み込み、転送レジスタ、チェックサムエラー、最初の命令の直前の状態を照合 |
| `make test-va` | VA でログインし、タイマー、両ドライブへの保存と停止を確認。VA2 のコールドブートで同じ 2 枚を読み戻して比較 |
| `make test-va-errors` | VA2 で Ctrl+C、書き込み禁止、読み取り専用でのマウント、取り出し後のエラー、停止を確認 |
| `make test-va-boundary` | VA でテスト用ディスクの末尾 512 バイトを `dd` で書き換えて読み戻し、ホスト側でも全セクタを照合 |

エミュレータ試験は VAEG の `--debug-script` と両機種の ROM を使う。個別に実行する場合は、ビルド後に `python3 tools/va/test_system.py --model va` または `--model va2` で同一機種を 2 回起動できる。試験ごとにディスクを複製し、`build/va/` 以下の専用ディレクトリに画面・割り込み回数・ディスクを残す。作業用ディスクには触れない。

![VA2 でドライブ 2 のファイルを照合して停止した画面](va2-halt.png)

[検証記録](va-check.txt)に実行環境とハッシュを記載した。実機での試験は未実施。他のフロッピー形式、漢字入力、シリアル、プリンタ、ネットワーク、RTC の読み込みには対応していない。2HD 版は起動ごとに時計を初期化する。2HD には `/usr` の一部を収録し、コンパイラと全ソースは含めていない。MINIX 自身でのビルドには [PC-88VA 用 40 MB SASI HDD](sasi.md) を使う。移植前の環境は [IBM PC 版の参照 HDD](i86-hdd.md)で確認できる。
